"""Bounded collection of public datasets.

Law is never fetched here (RegKG does that). A dataset is fetched only when
its source has been verified and its rights approved by a person, the caller
passes live=True, and the URL is https on the source's allowlisted hosts.
Retrieved bytes are untrusted input: they are stored, hashed and handed to
the adapter, never executed or followed.

Some sources answer a read-only question only when it is sent as a JSON
body. An adapter may ask that way with `Post`. Every gate above applies
unchanged; a body is small, carries no key, is recorded with the response,
and a redirect of such a request is never followed.
"""
from __future__ import annotations

import hashlib
import http.client
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
import time
from datetime import datetime, timezone
from typing import Protocol

from .catalog import Catalog
from .models import SourceStatus
from .planner import canonical_json
from .raw import RawStore

REDIRECTS = (301, 302, 303, 307, 308)
MAX_BODY_BYTES = 4096                     # a question, not an upload


class CollectError(Exception):
    """The source or network failed."""


class Refused(CollectError):
    """Our own policy refused the request. Never recorded as a source failure."""


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes
    url: str


class Post(str):
    """A request that carries a JSON body: for asking a source a question, never for changing anything there.

    As a string it is the URL followed by a fragment naming the body's hash, so two bodies sent to
    one URL are two requests wherever a request is recorded or matched. The fragment is never sent.
    """
    endpoint: str
    body: str

    def __new__(cls, url: str, doc: dict):
        if "#" in url or not isinstance(doc, dict):
            raise ValueError("a body request needs a URL without a fragment and a JSON object")
        body = canonical_json(doc)
        self = super().__new__(cls, f"{url}#body-sha256={hashlib.sha256(body.encode()).hexdigest()}")
        self.endpoint, self.body = url, body
        return self


def check_url(url: str, hosts) -> None:
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https":
        raise Refused(f"only https is allowed: {url}")
    if u.username or u.password or "@" in u.netloc:
        raise Refused("credentials in a URL are not allowed")
    if u.port not in (None, 443):
        raise Refused(f"non-standard port refused: {url}")
    if (u.hostname or "").lower() not in set(hosts):
        raise Refused(f"host {u.hostname!r} is not on the source's allowlist")


class Transport(Protocol):
    def get(self, url: str, hosts, max_bytes: int, headers: dict | None = None) -> Response: ...
    def post(self, url: str, hosts, max_bytes: int, body: bytes, headers: dict | None = None) -> Response: ...


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # redirects are followed by hand so each hop is checked


class HttpTransport:
    """urllib GET, or POST of a JSON body, with an allowlist check on every hop, a size cap and a timeout."""

    def __init__(self, timeout: float = 30, max_redirects: int = 3, user_agent: str = "cii-collector/0.1"):
        self.timeout, self.max_redirects, self.user_agent = timeout, max_redirects, user_agent
        self._opener = urllib.request.build_opener(_NoRedirect)

    def get(self, url: str, hosts, max_bytes: int, headers: dict | None = None) -> Response:
        return self._send(url, hosts, max_bytes, headers, None)

    def post(self, url: str, hosts, max_bytes: int, body: bytes, headers: dict | None = None) -> Response:
        return self._send(url, hosts, max_bytes, {**(headers or {}), "Content-Type": "application/json"}, body)

    def _send(self, url: str, hosts, max_bytes: int, headers: dict | None, body: bytes | None) -> Response:
        for _ in range(self.max_redirects + 1):
            check_url(url, hosts)  # every hop is on the source's own allowlist, so a key header goes nowhere else
            req = urllib.request.Request(url, data=body, method="GET" if body is None else "POST",
                                         headers={"User-Agent": self.user_agent, "Accept": "application/json",
                                                  **(headers or {})})
            try:
                with self._opener.open(req, timeout=self.timeout) as r:
                    body = r.read(max_bytes + 1)
                    if len(body) > max_bytes:
                        raise CollectError(f"response larger than the {max_bytes}-byte cap")
                    return Response(r.status, body, url)
            except urllib.error.HTTPError as e:
                if body is None and e.code in REDIRECTS and e.headers.get("Location"):   # a body is never re-sent elsewhere
                    url = urllib.parse.urljoin(url, e.headers["Location"])
                    continue
                return Response(e.code, b"", url)
            # OSError covers a refused, reset or dropped connection; HTTPException a malformed answer.
            except (OSError, http.client.HTTPException) as e:
                raise CollectError(f"network error: {e}") from e
        raise CollectError("too many redirects")


class Adapter(Protocol):
    """One source's knowledge: which URLs make up a target, and how to read them."""
    source_id: str
    name: str
    version: str

    def requests(self, target) -> list[str]: ...          # URLs to GET; a `Post` where the source needs a body
    def normalize(self, target, bodies: list[bytes]) -> list[dict]: ...


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalized(adapter, target, raw: RawStore, shas) -> list[dict]:
    """The adapter's records for held artifacts. An adapter for a very large file may ask for the
    result to be kept beside the raw store, keyed by adapter version and artifact hashes."""
    def make():
        return adapter.normalize(target, [raw.get(s) for s in shas])
    if not getattr(adapter, "cache_normalized", False):
        return make()
    return raw.derived(canonical_json({"adapter": adapter.name, "version": adapter.version,
                                       "locator": target.locator, "artifacts": list(shas)}), make)


class Collector:
    def __init__(self, catalog: Catalog, raw: RawStore, transport: Transport, adapters: dict[str, Adapter], *,
                 live: bool = False, max_requests_per_source: int = 20, max_bytes: int = 5_000_000,
                 retries: int = 2, clock=_now, env=None, min_refresh_seconds: int = 3600, sleep=time.sleep):
        self.catalog, self.raw, self.transport, self.adapters = catalog, raw, transport, adapters
        self.live, self.cap, self.max_bytes, self.retries, self.clock = (
            live, max_requests_per_source, max_bytes, retries, clock)
        self.requests_made: dict[str, int] = {}
        self.env = os.environ if env is None else env
        self.min_refresh_seconds = min_refresh_seconds
        self.sleep = sleep

    def gate(self, target_id: str) -> str | None:
        """Why this target may not be fetched, or None when it may."""
        target = self.catalog.targets.get(target_id)
        if target is None:
            return "unknown target"
        if target.kind in ("cfr_part", "cfr_section"):
            return "law is ingested by RegKG, not here"
        source = self.catalog.sources[target.source_id]
        if source.status not in (SourceStatus.verified, SourceStatus.active):
            return f"source {source.source_id} is {source.status.value}; a person must verify it first"
        if source.rights_status != "approved":
            return f"source rights are {source.rights_status}; storing content needs 'approved'"
        if not source.hosts:
            return "source has no allowlisted hosts"
        adapter = self.adapters.get(source.source_id)
        if adapter is None or adapter.source_id != source.source_id:
            return f"no adapter for source {source.source_id}"
        if getattr(adapter, "key_required", False) and not self._key(adapter):
            return f"source {source.source_id} needs an API key in the environment variable {adapter.key_env}"
        if not self.live:
            return "live collection was not requested"
        return None

    def _key(self, adapter) -> str | None:
        name = getattr(adapter, "key_env", None)
        return (self.env.get(name) or None) if name else None

    def _clean(self, text: str, key: str | None) -> str:
        """A key goes into the request only: never into a record, a report or an error."""
        if not key:
            return text
        return text.replace(key, "[key]").replace(urllib.parse.quote(key, safe=""), "[key]")

    def job_key(self, target, adapter) -> str:
        payload = canonical_json({"source": target.source_id, "locator": target.locator,
                                  "adapter": adapter.name, "adapter_version": adapter.version})
        return "job_" + hashlib.sha256(payload.encode()).hexdigest()[:20]

    def collect(self, target_id: str, store=None) -> dict:
        reason = self.gate(target_id)
        if reason:
            return {"target_id": target_id, "state": "blocked", "reason": reason, "requests_made": 0, "artifacts": []}
        target = self.catalog.targets[target_id]
        source = self.catalog.sources[target.source_id]
        adapter = self.adapters[source.source_id]
        key = self.job_key(target, adapter)
        urls = adapter.requests(target)
        # A job is fetched in runs. An unfinished run is resumed; once a run holds every
        # response, the next call starts a new run, so the source is read again (a refresh).
        mine = [r for r in self.raw.records() if r.get("job_key") == key and r.get("ok")]
        run = max((r.get("run", 0) for r in mine), default=0)
        latest = {r["url"]: r for r in mine if r.get("run", 0) == run}
        previous = None
        if mine and all(u in latest for u in urls):
            previous = self._content_hash([latest[u]["sha256"] for u in urls])
            age = self._age(max(latest[u]["retrieved_at"] for u in urls))
            # An adapter for a very large file may ask for a longer wait; 0 from the caller still means "ask now".
            wait = (max(self.min_refresh_seconds, getattr(adapter, "min_refresh_seconds", 0))
                    if self.min_refresh_seconds else 0)
            if age is not None and age < wait:
                # Our own courtesy limit: answer from what is held rather than ask the source again so soon.
                shas = [latest[u]["sha256"] for u in urls]
                result = {"target_id": target_id, "job_key": key, "run": run, "state": "complete",
                          "reason": f"held copy is {int(age)} seconds old; not asked again", "requests_made": 0,
                          "artifacts": shas, "content_hash": previous, "previous_content_hash": None,
                          "changed": None}
                result["records"] = normalized(adapter, target, self.raw, shas)
                return result
            run, latest = run + 1, {}
        done = {u: r["sha256"] for u, r in latest.items()}
        wait = (max(self.min_refresh_seconds, getattr(adapter, "min_refresh_seconds", 0))
                if self.min_refresh_seconds else 0)
        # Bytes do not depend on who reads them. When this job has nothing yet (a new adapter version,
        # say) but the same URL was fetched for this target recently, reuse that artifact instead of
        # asking the source again.
        recent = {}
        if not mine and wait:
            for r in self.raw.records():
                age = self._age(r.get("retrieved_at")) if r.get("ok") and r.get("target_id") == target_id else None
                if age is not None and 0 <= age < wait and r["url"] in urls:
                    recent[r["url"]] = r
        result = {"target_id": target_id, "job_key": key, "run": run, "state": "complete", "reason": None,
                  "requests_made": 0, "artifacts": []}
        api_key = self._key(adapter)

        for url in urls:
            if url in done:  # resume: this request already succeeded in this run
                result["artifacts"].append(done[url])
                continue
            if url in recent:
                held = recent[url]
                self.raw.record({"job_key": key, "run": run, "source_id": source.source_id, "target_id": target_id,
                                 "url": url, "adapter": adapter.name, "adapter_version": adapter.version,
                                 "rights_status": source.rights_status, "ok": True, "sha256": held["sha256"],
                                 "bytes": held["bytes"], "status": held["status"], "error": None,
                                 "retrieved_at": held["retrieved_at"], "reused_from_job": held["job_key"],
                                 **({"method": "POST", "request_body": url.body} if isinstance(url, Post) else {})})
                result["artifacts"].append(held["sha256"])
                result["reason"] = "held bytes fetched earlier for this target were reused; the source was not asked"
                continue
            post = url if isinstance(url, Post) else None
            entry = {"job_key": key, "run": run, "source_id": source.source_id, "target_id": target_id, "url": url,
                     "adapter": adapter.name, "adapter_version": adapter.version,
                     "rights_status": source.rights_status, "ok": False, "sha256": None, "bytes": None,
                     "status": None, "error": None}
            if post:
                entry.update(method="POST", request_body=post.body)      # what was asked is kept beside the answer
            try:
                check_url(url, source.hosts)
                if post and len(post.body.encode()) > MAX_BODY_BYTES:
                    raise Refused(f"a request body may not exceed {MAX_BODY_BYTES} bytes")
                if post and api_key:
                    raise Refused("a request body is not sent together with an API key")
                # The recorded URL never carries the key; only the request does.
                signed = getattr(adapter, "signed", None)
                headers = adapter.headers(api_key) if api_key and hasattr(adapter, "headers") else None
                if getattr(adapter, "user_agent", None):
                    # A source may need the client named differently. It must still name this collector.
                    if "cii-collector" not in adapter.user_agent:
                        raise Refused("an adapter's client name must still name cii-collector")
                    headers = {**(headers or {}), "User-Agent": adapter.user_agent}
                resp = self._fetch(source, post.endpoint if post else signed(url, api_key) if api_key and signed else url,
                                   result, headers, getattr(adapter, "max_bytes", self.max_bytes),
                                   getattr(adapter, "min_interval_seconds", 0), post.body.encode() if post else None)
            except Refused as e:
                # Our limit or policy: stop without blaming the source.
                result.update(state="partial", reason=self._clean(f"refused by policy: {e}", api_key))
                break
            except CollectError as e:
                entry.update(error=self._clean(str(e), api_key), retrieved_at=self.clock())
                self.raw.record(entry)
                result.update(state="partial", reason=entry["error"])
                break
            entry.update(status=resp.status, retrieved_at=self.clock())
            if resp.status != 200:
                entry["error"] = f"HTTP {resp.status}"
                self.raw.record(entry)
                result.update(state="partial", reason=entry["error"])
                break
            sha = self.raw.put(resp.body)
            entry.update(ok=True, sha256=sha, bytes=len(resp.body))
            self.raw.record(entry)
            result["artifacts"].append(sha)

        if result["state"] == "complete":
            result["content_hash"] = self._content_hash(result["artifacts"])
            result["previous_content_hash"] = previous
            result["changed"] = None if previous is None else previous != result["content_hash"]
            result["records"] = normalized(adapter, target, self.raw, result["artifacts"])
        if store is not None:
            store.record_target(target_id, result["state"], 2 if result["state"] == "complete" else 1,
                                content_hash=result.get("content_hash"), note=result["reason"] or "")
        return result

    @staticmethod
    def _content_hash(shas) -> str:
        return "sha256:" + hashlib.sha256("".join(shas).encode()).hexdigest()

    def _age(self, retrieved_at: str) -> float | None:
        try:
            return (datetime.fromisoformat(self.clock()) - datetime.fromisoformat(retrieved_at)).total_seconds()
        except (TypeError, ValueError):
            return None  # a clock we cannot compare never blocks a refresh

    def _fetch(self, source, url: str, result: dict, headers: dict | None = None,
               max_bytes: int | None = None, interval: float = 0, body: bytes | None = None) -> Response:
        max_bytes = self.max_bytes if max_bytes is None else max_bytes
        last: CollectError | None = None
        for _ in range(self.retries + 1):
            used = self.requests_made.get(source.source_id, 0)
            if used >= self.cap:
                raise Refused(f"request cap of {self.cap} reached for {source.source_id}")
            if interval and used:
                self.sleep(interval)      # the pause the source asks for between requests
            self.requests_made[source.source_id] = used + 1
            result["requests_made"] += 1
            try:
                if body is not None:
                    resp = self.transport.post(url, source.hosts, max_bytes, body, headers)
                else:
                    resp = (self.transport.get(url, source.hosts, max_bytes, headers) if headers
                            else self.transport.get(url, source.hosts, max_bytes))
            except Refused:
                raise
            except CollectError as e:
                last = e
                continue
            if resp.status >= 500:  # 4xx, including 403, is never retried
                last = CollectError(f"HTTP {resp.status}")
                continue
            return resp
        raise last
