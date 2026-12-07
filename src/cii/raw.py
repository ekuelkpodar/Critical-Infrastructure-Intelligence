"""Immutable, content-addressed raw artifact store with a replayable manifest.

Bytes are written once under their SHA-256 and never changed. Every request,
successful or not, appends one line to manifest.jsonl.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


class RawStoreError(Exception):
    pass


class RawStore:
    def __init__(self, root):
        self.root = Path(root)
        self.objects = self.root / "objects"
        self.manifest = self.root / "manifest.jsonl"
        self.objects.mkdir(parents=True, exist_ok=True)

    def _path(self, sha: str) -> Path:
        if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise RawStoreError(f"not a sha256: {sha!r}")
        return self.objects / sha[:2] / sha

    def put(self, data: bytes) -> str:
        sha = hashlib.sha256(data).hexdigest()
        path = self._path(sha)
        if path.exists():
            return sha  # same bytes, same name: nothing to do
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_suffix(f".tmp{os.getpid()}")
        tmp.write_bytes(data)
        os.chmod(tmp, 0o444)
        os.replace(tmp, path)
        return sha

    def get(self, sha: str) -> bytes:
        data = self._path(sha).read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise RawStoreError(f"artifact {sha} does not match its hash")
        return data

    def derived(self, key: str, make):
        """A rebuildable cache of something computed from artifacts. Never evidence: delete it freely."""
        path = self.root / "derived" / (hashlib.sha256(key.encode()).hexdigest() + ".json")
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                pass  # a damaged cache file is rebuilt, not trusted
        value = make()
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_suffix(f".tmp{os.getpid()}")
        tmp.write_text(json.dumps(value), encoding="utf-8")
        os.replace(tmp, path)
        return value

    def record(self, entry: dict) -> None:
        with open(self.manifest, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")

    def records(self) -> list[dict]:
        if not self.manifest.exists():
            return []
        return [json.loads(line) for line in self.manifest.read_text(encoding="utf-8").splitlines() if line]

    def verify(self) -> list[str]:
        """Re-hash every artifact the manifest names; return problems found."""
        problems = []
        for sha in sorted({r["sha256"] for r in self.records() if r.get("sha256")}):
            try:
                self.get(sha)
            except FileNotFoundError:
                problems.append(f"{sha}: missing")
            except RawStoreError as e:
                problems.append(str(e))
        return problems
