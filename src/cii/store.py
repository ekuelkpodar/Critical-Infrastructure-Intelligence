"""Append-only evidence store (SQLite).

Assertions are immutable once written. Their review status is derived from an
append-only event log: candidate -> reviewed -> approved (or rejected). Nothing
is ever approved automatically, and the proposer, reviewer and approver must be
three different actors.
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone

from .coverage import MATURITY, TARGET_STATES
from .planner import canonical_json

SCHEMA_VERSION = 1
DECISIONS = ("reviewed", "approved", "rejected")

_DDL = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS assertion (
    assertion_id   TEXT PRIMARY KEY,
    kind           TEXT NOT NULL,      -- e.g. relevance, fact, dependency, finding, allegation
    subject        TEXT NOT NULL,
    predicate      TEXT NOT NULL,
    object         TEXT NOT NULL,
    source_id      TEXT NOT NULL,
    artifact_id    TEXT NOT NULL,      -- raw artifact / version the evidence comes from
    evidence       TEXT NOT NULL,      -- quote or structured evidence
    observed_at    TEXT NOT NULL,
    valid_from     TEXT,
    valid_to       TEXT,
    jurisdiction   TEXT NOT NULL,
    method         TEXT NOT NULL,      -- human, or generator name and version
    created_by     TEXT NOT NULL,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS review_event (
    event_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    assertion_id   TEXT NOT NULL REFERENCES assertion(assertion_id),
    decision       TEXT NOT NULL CHECK (decision IN ('reviewed','approved','rejected')),
    actor          TEXT NOT NULL,
    note           TEXT NOT NULL DEFAULT '',
    at             TEXT NOT NULL
);

CREATE VIEW IF NOT EXISTS assertion_status AS
SELECT a.assertion_id,
       COALESCE((SELECT e.decision FROM review_event e WHERE e.assertion_id = a.assertion_id
                 ORDER BY e.event_id DESC LIMIT 1), 'candidate') AS status
FROM assertion a;

-- An entity is identified by exactly one namespaced external id (EPA Registry
-- ID, CIK, ...). A name is a label, never identity. Saying two entities are
-- the same thing is a SAME_AS assertion that needs review, not a merge.
CREATE TABLE IF NOT EXISTS entity (
    entity_id      TEXT PRIMARY KEY,
    kind           TEXT NOT NULL,
    namespace      TEXT NOT NULL,
    external_id    TEXT NOT NULL,
    label          TEXT NOT NULL DEFAULT '',   -- as first seen in a source; not identity
    created_at     TEXT NOT NULL,
    UNIQUE (kind, namespace, external_id)
);

CREATE TABLE IF NOT EXISTS target_event (
    event_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    target_id      TEXT NOT NULL,
    state          TEXT NOT NULL,
    maturity       INTEGER NOT NULL,
    content_hash   TEXT,
    note           TEXT NOT NULL DEFAULT '',
    at             TEXT NOT NULL
);
"""
_IMMUTABLE = ("assertion", "review_event", "target_event", "entity")


class ReviewError(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class EvidenceStore:
    def __init__(self, path: str = ":memory:"):
        # One connection; callers must not use it from two threads at once.
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(_DDL)
        for table in _IMMUTABLE:
            for op in ("UPDATE", "DELETE"):
                self.db.execute(
                    f"CREATE TRIGGER IF NOT EXISTS {table}_no_{op.lower()} BEFORE {op} ON {table} "
                    f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END"
                )
        self.db.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
        self.db.commit()

    # -- assertions ---------------------------------------------------------
    def propose(self, *, kind: str, subject: str, predicate: str, object: str, source_id: str,
                artifact_id: str, evidence: str, observed_at: str, jurisdiction: str, method: str,
                created_by: str, valid_from: str | None = None, valid_to: str | None = None) -> str:
        """Record a candidate assertion. Evidence and provenance are mandatory."""
        fields = dict(kind=kind, subject=subject, predicate=predicate, object=object, source_id=source_id,
                      artifact_id=artifact_id, evidence=evidence, observed_at=observed_at,
                      valid_from=valid_from, valid_to=valid_to, jurisdiction=jurisdiction, method=method)
        required = set(fields) - {"valid_from", "valid_to"}
        empty = sorted(k for k in required if not str(fields[k] or "").strip())
        if empty or not created_by.strip():
            raise ValueError(f"assertion is missing required provenance: {', '.join(empty) or 'created_by'}")
        # Content-addressed id: stable, and independent of any mutable label.
        aid = "as-" + hashlib.sha256(canonical_json(fields).encode()).hexdigest()[:20]
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO assertion VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (aid, kind, subject, predicate, object, source_id, artifact_id, evidence, observed_at,
                 valid_from, valid_to, jurisdiction, method, created_by, _now()),
            )
        return aid

    def decide(self, assertion_id: str, decision: str, actor: str, note: str = "") -> None:
        if decision not in DECISIONS:
            raise ReviewError(f"unknown decision {decision!r}")
        row = self.db.execute("SELECT created_by FROM assertion WHERE assertion_id = ?", (assertion_id,)).fetchone()
        if row is None:
            raise ReviewError(f"unknown assertion {assertion_id}")
        history = self.history(assertion_id)
        status = history[-1]["decision"] if history else "candidate"
        if status in ("approved", "rejected"):
            raise ReviewError(f"assertion is already {status}; propose a new assertion instead")
        if not actor.strip() or actor == row["created_by"]:
            raise ReviewError("the proposer cannot review or approve their own assertion")
        if decision == "reviewed" and status != "candidate":
            raise ReviewError("only a candidate can be marked reviewed")
        if decision == "approved":
            if status != "reviewed":
                raise ReviewError("approval requires a prior independent review")
            if actor == history[-1]["actor"]:
                raise ReviewError("the approver must differ from the reviewer")
        with self.db:
            self.db.execute(
                "INSERT INTO review_event (assertion_id, decision, actor, note, at) VALUES (?,?,?,?,?)",
                (assertion_id, decision, actor, note, _now()),
            )

    def history(self, assertion_id: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT decision, actor, note, at FROM review_event WHERE assertion_id = ? ORDER BY event_id",
            (assertion_id,))
        return [dict(r) for r in rows]

    def status(self, assertion_id: str) -> str:
        history = self.history(assertion_id)
        return history[-1]["decision"] if history else "candidate"

    def get(self, assertion_id: str) -> dict:
        row = self.db.execute("SELECT * FROM assertion WHERE assertion_id = ?", (assertion_id,)).fetchone()
        if row is None:
            raise KeyError(assertion_id)
        return {**dict(row), "status": self.status(assertion_id), "history": self.history(assertion_id)}

    # -- entities ----------------------------------------------------------
    def mint_entity(self, kind: str, namespace: str, external_id: str, label: str = "") -> str:
        """Return the stable id for (kind, namespace, external_id), creating it once."""
        kind, namespace, external_id = kind.strip(), namespace.strip(), str(external_id).strip()
        if not (kind and namespace and external_id):
            raise ValueError("an entity needs a kind and a namespaced external id; a name is not identity")
        digest = hashlib.sha256(canonical_json([kind, namespace, external_id]).encode()).hexdigest()[:16]
        eid = f"ent-{kind}-{digest}"
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO entity VALUES (?,?,?,?,?,?)",
                            (eid, kind, namespace, external_id, label, _now()))
        return eid

    def entity(self, entity_id: str) -> dict | None:
        row = self.db.execute("SELECT * FROM entity WHERE entity_id = ?", (entity_id,)).fetchone()
        return dict(row) if row else None

    # -- target lifecycle ---------------------------------------------------
    def record_target(self, target_id: str, state: str, maturity: int,
                      content_hash: str | None = None, note: str = "") -> None:
        if state not in TARGET_STATES:
            raise ValueError(f"unknown target state {state!r}")
        if maturity not in MATURITY:
            raise ValueError(f"maturity must be 0..7, got {maturity}")
        if state == "complete" and not content_hash:
            raise ValueError("a complete target must record the content hash of its artifact")
        with self.db:
            self.db.execute(
                "INSERT INTO target_event (target_id, state, maturity, content_hash, note, at) VALUES (?,?,?,?,?,?)",
                (target_id, state, maturity, content_hash, note, _now()),
            )

    def target_states(self) -> dict[str, dict]:
        rows = self.db.execute(
            "SELECT target_id, state, maturity, content_hash FROM target_event "
            "WHERE event_id IN (SELECT MAX(event_id) FROM target_event GROUP BY target_id)")
        return {r["target_id"]: {"state": r["state"], "maturity": r["maturity"],
                                 "content_hash": r["content_hash"]} for r in rows}
