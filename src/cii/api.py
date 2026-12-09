"""Local read-only API (/v2). GET only, loopback only, no authentication.

Authentication and tenancy are not designed yet, so this server refuses to
bind to anything but a loopback address. It never writes. Graph and entity
answers contain reviewed or approved assertions only; candidates do not
leave the store through the API.
"""
from __future__ import annotations

import ipaddress
import json
import uuid
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from . import graph, regkg
from .coverage import sector_coverage
from .planner import build_plan

PUBLIC_STATUSES = ("reviewed", "approved")
MAX_LIMIT = 100


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


class Context:
    def __init__(self, catalog, store=None, checkout=None, raw=None, only=None, fixture_sources=None):
        self.catalog, self.store, self.checkout, self.raw = catalog, store, checkout, raw
        self.fixture_sources = fixture_sources       # which adapters a gold set runs; None means not measured
        # A sector application serves only its own sectors; None serves all 16.
        self.only = None if only is None else frozenset(only)
        unknown = (self.only or frozenset()) - set(catalog.sectors)
        if unknown:
            raise ValueError(f"unknown sector {sorted(unknown)}")

    def sector_ids(self) -> list[str]:
        return sorted(s for s in self.catalog.sectors if self.only is None or s in self.only)

    def source_ids(self) -> list[str] | None:
        """The sources a sector application may answer from; None when all 16 sectors are served."""
        if self.only is None:
            return None
        cat = self.catalog
        return sorted({l.source_id for sid in self.only for l in cat.profiles[sid].sources} | {
            cat.targets[l.target_id].source_id for sid in self.only for l in cat.profiles[sid].targets})

    def target_states(self) -> dict:
        states = regkg.target_states(self.catalog, self.checkout) if self.checkout else {}
        if self.store:
            states.update(self.store.target_states())
        return states


def _int(q, name, default, lo, hi):
    raw = q.get(name, [str(default)])[0]
    if not raw.isdigit() or not lo <= int(raw) <= hi:
        raise ApiError(400, "bad_parameter", f"{name} must be an integer {lo}..{hi}")
    return int(raw)


def _page(items: list[dict], key: str, q) -> dict:
    """Cursor pagination over items sorted by a stable id."""
    limit = _int(q, "limit", 50, 1, MAX_LIMIT)
    cursor = q.get("cursor", [""])[0]
    items = sorted(items, key=lambda i: i[key])
    rest = [i for i in items if i[key] > cursor]
    page = rest[:limit]
    return {"items": page, "next_cursor": page[-1][key] if len(rest) > limit else None, "total": len(items)}


def _sector(ctx, sid):
    if sid not in ctx.catalog.sectors or (ctx.only is not None and sid not in ctx.only):
        raise ApiError(404, "not_found", f"no sector {sid!r}")   # out of scope looks the same as unknown
    return sid


def route(ctx: Context, path: str, q: dict) -> dict:
    cat = ctx.catalog
    parts = [p for p in path.split("/") if p]
    if parts[:1] != ["v2"]:
        raise ApiError(404, "not_found", "unknown path; this API serves /v2")
    parts = parts[1:]

    if parts == ["sectors"]:
        return {"taxonomy_version": cat.taxonomy.version, **_page(
            [{**s.model_dump(), "profile_status": cat.profiles[s.sector_id].status} for s in cat.taxonomy.sectors
             if s.sector_id in ctx.sector_ids()],
            "sector_id", q)}
    if len(parts) == 2 and parts[0] == "sectors":
        sid = _sector(ctx, parts[1])
        return {"sector": cat.sectors[sid].model_dump(), "profile": cat.profiles[sid].model_dump(),
                "note": "A profile is a discovery scope, not a statement that any rule applies."}
    if len(parts) == 3 and parts[0] == "sectors" and parts[2] == "coverage":
        as_of = q.get("as_of", [date.today().isoformat()])[0]
        try:
            date.fromisoformat(as_of)
        except ValueError:
            raise ApiError(400, "bad_parameter", "as_of must be YYYY-MM-DD")
        return {**sector_coverage(cat, _sector(ctx, parts[1]), as_of, ctx.target_states()),
                "regkg_consulted": ctx.checkout is not None}
    if len(parts) in (3, 4) and parts[0] == "sectors" and parts[2] == "analytics":
        from . import modules, query
        sid = _sector(ctx, parts[1])
        mod = modules.for_sector(sid)
        listed = [a.describe() for a in mod.analytics] if mod else []
        if len(parts) == 3:
            return {"sector_id": sid, "module": mod.module_id if mod else None, "items": listed,
                    "note": "Each analytic is a stored question the shared query layer answers from reviewed "
                            "evidence, with citations. A sector with no module has none."}
        one = next((a for a in (mod.analytics if mod else ()) if a.analytic_id == parts[3]), None)
        if one is None:
            raise ApiError(404, "not_found", f"no analytic {parts[3]!r} in sector {sid!r}")
        if not ctx.store:
            raise ApiError(503, "store_not_configured", "the server was started without an evidence store")
        return {"analytic": one.describe(), "caveat": one.caveat,
                "answer": query.find(ctx.store, one.kind, one.where, one.follow, PUBLIC_STATUSES,
                                     _int(q, "limit", 50, 1, MAX_LIMIT), one.count_by, sources=one.sources)}
    if parts == ["capabilities"]:
        from . import status
        from .adapters import ADAPTERS
        return status.report(cat, ADAPTERS, ctx.sector_ids(), fixture_sources=ctx.fixture_sources,
                             raw=ctx.raw, store=ctx.store)
    if parts == ["health"]:
        from . import __version__, modules
        return {"status": "ok", "version": __version__, "taxonomy_version": cat.taxonomy.version,
                "interface": modules.INTERFACE_VERSION, "sectors_served": len(ctx.sector_ids()),
                "evidence_store": ctx.store is not None, "raw_store": ctx.raw is not None,
                "regkg": ctx.checkout is not None, "read_only": True, "authentication": "none; loopback only"}
    if parts == ["sources"]:
        # Registry facts only. There are no credentials in the registry to leak.
        used = {l.source_id for sid in ctx.sector_ids() for l in cat.profiles[sid].sources} | {
            cat.targets[l.target_id].source_id for sid in ctx.sector_ids() for l in cat.profiles[sid].targets}
        return _page([s.model_dump(mode="json") for s in cat.sources.values()
                      if ctx.only is None or s.source_id in used],
                     "source_id", q)
    if parts == ["modules"]:
        from . import modules
        mine = [m.describe() for m in modules.load_all().values()
                if m.kind == "engine" or set(m.sector_ids) & set(ctx.sector_ids())]
        return {"interface": modules.INTERFACE_VERSION, **_page(mine, "module_id", q)}
    if parts == ["ontology"]:
        from . import modules, ontology
        modules.load_all()
        return {**ontology.ACTIVE.describe(),
                "note": "No term states that a rule applies to an entity. Extension terms name their owning module."}
    if parts == ["plan"]:
        wanted = [s for v in q.get("sector", []) for s in v.split(",") if s] or ctx.sector_ids()
        for s in wanted:
            _sector(ctx, s)
        return build_plan(cat, wanted, regkg.target_states(cat, ctx.checkout) if ctx.checkout else None)
    if parts == ["changes"]:
        if not ctx.checkout:
            raise ApiError(503, "regkg_not_configured", "the server was started without a RegKG checkout")
        from . import changes
        wanted = [s for v in q.get("sector", []) for s in v.split(",") if s] or ctx.sector_ids()
        for s in wanted:
            _sector(ctx, s)
        since = q.get("since", [""])[0]
        try:
            return changes.report(cat, ctx.checkout, since, q.get("until", [None])[0], wanted, ctx.store, ctx.raw)
        except ValueError:
            raise ApiError(400, "bad_parameter", "since (required) and until must be YYYY-MM-DD")
    if parts == ["regkg"]:
        if not ctx.checkout:
            raise ApiError(503, "regkg_not_configured", "the server was started without a RegKG checkout")
        return regkg.status_report(cat, ctx.checkout)

    if len(parts) == 2 and parts[0] == "find":
        if not ctx.store:
            raise ApiError(503, "store_not_configured", "the server was started without an evidence store")
        from . import query
        try:
            # Reviewed evidence only, like every other answer here. Candidates are not served.
            return query.find(ctx.store, parts[1], q.get("where", []),
                              [s for f in q.get("follow", []) for s in f.split(",") if s], PUBLIC_STATUSES,
                              _int(q, "limit", 50, 1, MAX_LIMIT), q.get("count_by", [None])[0],
                              sources=ctx.source_ids())   # a sector application answers from its own sources only
        except query.QueryError as e:
            raise ApiError(400, "bad_parameter", str(e))

    if parts and parts[0] in ("entities", "graph"):
        if not ctx.store:
            raise ApiError(503, "store_not_configured", "the server was started without an evidence store")
        if len(parts) == 2 and parts[0] == "entities":
            ent = ctx.store.entity(parts[1])
            if ent is None:
                raise ApiError(404, "not_found", f"no entity {parts[1]!r}")
            facts = [f.model_dump() for f in graph.facts_for(ctx.store, parts[1], PUBLIC_STATUSES)]
            return {"entity": ent, "facts": facts, "statuses": list(PUBLIC_STATUSES),
                    "note": "The label is as first seen in a source; it is not proof of identity."}
        if parts == ["graph", "neighborhood"]:
            start = q.get("start", [""])[0]
            if not start:
                raise ApiError(400, "bad_parameter", "start is required")
            depth = _int(q, "depth", 1, 1, graph.MAX_DEPTH)
            limit = _int(q, "limit", 50, 1, MAX_LIMIT)
            return graph.neighborhood(ctx.store, start, depth, PUBLIC_STATUSES, limit)
    raise ApiError(404, "not_found", f"unknown path /{'/'.join(['v2'] + parts)}")


def notices_for(catalog) -> list[str]:
    return sorted({s.notice for s in catalog.sources.values() if s.notice and s.status.value != "candidate"})


def handle(ctx: Context, method: str, target: str) -> tuple[int, dict]:
    """Pure request handler: returns (status, body). Used by the server and by tests."""
    request_id = uuid.uuid4().hex
    try:
        if method != "GET":
            raise ApiError(405, "method_not_allowed", "this API is read-only")
        u = urlsplit(target)
        body = {"request_id": request_id, "data": route(ctx, u.path, parse_qs(u.query))}
        notices = notices_for(ctx.catalog)
        if notices:
            body["notices"] = notices      # words a source asks to be displayed wherever its data is used
        return 200, body
    except ApiError as e:
        return e.status, {"request_id": request_id, "error": {"code": e.code, "message": e.message}}
    except Exception:  # never leak internals
        return 500, {"request_id": request_id, "error": {"code": "internal", "message": "internal error"}}


def check_bind(host: str) -> None:
    try:
        ok = host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        ok = False
    if not ok:
        raise ValueError(f"refusing to bind to {host!r}: without authentication this API is loopback-only")


def make_server(ctx: Context, host: str = "127.0.0.1", port: int = 8765) -> HTTPServer:
    check_bind(host)

    class Handler(BaseHTTPRequestHandler):
        def _respond(self):
            status, body = handle(ctx, self.command, self.path)
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Request-Id", body["request_id"])
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _respond

        def log_message(self, fmt, *args):  # access log line with the request id comes from the caller
            pass

    # Single-threaded on purpose: requests share one SQLite connection.
    return HTTPServer((host, port), Handler)
