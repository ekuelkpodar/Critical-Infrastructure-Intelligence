"""Read-only bridge to RegKG, the canonical legal store.

RegKG owns legal text, provisions, versions and their review history. This
module never writes to RegKG, never copies its text, and never runs its
migrations: it reads a checkout's committed records (hashes and counts, no
text) and, optionally, a canonical store opened read-only.

Shared identity is RegKG's citation-derived id (`/us/cfr/t40/pt68`), so a CFR
part is the same record in both systems.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import subprocess
from pathlib import Path

import yaml

from .catalog import DATA_DIR, Catalog

_LOC = re.compile(r"^title:(\d+)/part:([0-9A-Za-z-]+)(?:/section:([0-9A-Za-z.-]+))?$")
# The records RegKG commits beside each part's manifest (regkg.industries.plan).
COMMITTED_FILES = ("links", "candidates", "retrieval-baseline", "fr-text")


def canonical_id(target) -> str | None:
    """RegKG's id for a CFR target, or None for anything that is not CFR."""
    m = _LOC.match(target.locator) if target.kind in ("cfr_part", "cfr_section") else None
    if not m:
        return None
    title, part, section = m.groups()
    return f"/us/cfr/t{int(title)}/s{section}" if section else f"/us/cfr/t{int(title)}/pt{part}"


def part_id(target) -> str | None:
    """The part that holds a CFR target (RegKG ingests whole parts)."""
    m = _LOC.match(target.locator) if target.kind in ("cfr_part", "cfr_section") else None
    return f"/us/cfr/t{int(m.group(1))}/pt{m.group(2)}" if m else None


def _stem(pid: str) -> str:
    return pid.strip("/").replace("/", "-")


class RegKGCheckout:
    def __init__(self, path):
        self.path = Path(path)
        if not (self.path / "config" / "taxonomy.json").is_file():
            raise FileNotFoundError(f"{self.path} is not a RegKG checkout (no config/taxonomy.json)")
        self.corpus = self.path / "data" / "corpus"

    def _json(self, *parts):
        return json.loads(self.path.joinpath(*parts).read_text(encoding="utf-8"))

    def commit(self) -> str | None:
        try:
            out = subprocess.run(["git", "-C", str(self.path), "rev-parse", "HEAD"],
                                 capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return out.stdout.strip() if out.returncode == 0 else None

    def taxonomy(self) -> dict:
        return self._json("config", "taxonomy.json")

    def source_ids(self) -> set[str]:
        return {s["source_id"] for s in self._json("config", "sources.json")["sources"]}

    def part_record(self, pid: str) -> dict | None:
        """What the committed files say about one part; None when no manifest exists."""
        stem = _stem(pid)
        path = self.corpus / f"{stem}.manifest.json"
        if not path.is_file():
            return None
        raw = path.read_bytes()
        counts = json.loads(raw)["counts"]
        missing = [n for n in COMMITTED_FILES if not (self.corpus / f"{stem}.{n}.json").is_file()]
        candidates = None  # unknown, not zero
        if "candidates" not in missing:
            candidates = self._json("data", "corpus", f"{stem}.candidates.json")["counts"]["candidates"]
        return {"part_id": pid, "sections": counts.get("sections"),
                "section_versions": counts.get("section_versions"), "appendices": counts.get("appendices"),
                "candidates_unreviewed": candidates, "missing_files": missing,
                "manifest_sha256": hashlib.sha256(raw).hexdigest()}

    def held_parts(self) -> list[str]:
        out = []
        for p in sorted(self.corpus.glob("us-cfr-t*-pt*.manifest.json")):
            title, part = re.match(r"us-cfr-t(\d+)-pt(.+)\.manifest\.json$", p.name).groups()
            out.append(f"/us/cfr/t{title}/pt{part}")
        return out


def target_states(catalog: Catalog, checkout: RegKGCheckout) -> dict[str, dict]:
    """Coverage states for CFR targets, from the evidence RegKG has committed.

    Mirrors RegKG's own rule: a manifest with every companion record is
    complete (L3: extracted, nothing reviewed); a manifest alone is partial
    (L2). Maturity never goes past L3 from software.
    """
    states = {}
    for t in catalog.targets.values():
        pid = part_id(t)
        rec = checkout.part_record(pid) if pid else None
        if rec is None:
            continue
        full = not rec["missing_files"]
        states[t.target_id] = {"state": "complete" if full else "partial", "maturity": 3 if full else 2,
                               "content_hash": "sha256:" + rec["manifest_sha256"], "regkg": rec}
    return states


def store_counts(store_path) -> dict[str, dict]:
    """Per-part provision and assertion counts from a RegKG canonical store.

    The file is opened read-only so RegKG's migrations and append-only rules
    are untouched. Only counts leave the store, never text or unapproved claims.
    """
    path = Path(store_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        out: dict[str, dict] = {}
        for title, part, n in con.execute(
                "SELECT title, part, COUNT(*) FROM provisions WHERE kind = 'section' GROUP BY title, part"):
            out[f"/us/cfr/t{title}/pt{part}"] = {"sections": n, "assertions": {}}
        for title, part, status, n in con.execute(
                "SELECT p.title, p.part, s.status, COUNT(*) FROM assertions a "
                "JOIN assertion_status s ON s.assertion_id = a.id "
                "JOIN provision_versions v ON v.id = a.provision_version_id "
                "JOIN provisions p ON p.id = v.provision_id GROUP BY p.title, p.part, s.status"):
            out.setdefault(f"/us/cfr/t{title}/pt{part}", {"sections": 0, "assertions": {}})["assertions"][status] = n
        return out
    finally:
        con.close()


def load_industry_map(catalog: Catalog, checkout: RegKGCheckout | None = None, data_dir: Path | None = None) -> dict:
    """Validate the 50-industry -> 16-sector map; with a checkout, also against RegKG itself."""
    raw = yaml.safe_load(((data_dir or DATA_DIR) / "industry_map.yaml").read_text(encoding="utf-8"))
    problems = []
    for ind, sectors in raw["industries"].items():
        for s in sectors:
            if s not in catalog.sectors:
                problems.append(f"{ind}: unknown sector {s}")
        if len(set(sectors)) != len(sectors):
            problems.append(f"{ind}: repeated sector")
    if checkout:
        tax = checkout.taxonomy()
        if tax["taxonomy_version"] != raw["regkg_taxonomy_version"]:
            problems.append(f"map is for RegKG taxonomy {raw['regkg_taxonomy_version']}, "
                            f"checkout has {tax['taxonomy_version']}")
        theirs, ours = set(tax["industries"]), set(raw["industries"])
        problems += [f"RegKG industry {i} is not mapped" for i in sorted(theirs - ours)]
        problems += [f"{i} is not a RegKG industry" for i in sorted(ours - theirs)]
    if problems:
        raise ValueError("industry map invalid:\n  - " + "\n  - ".join(problems))
    by_sector = {sid: sorted(i for i, ss in raw["industries"].items() if sid in ss) for sid in sorted(catalog.sectors)}
    return {"regkg_taxonomy_version": raw["regkg_taxonomy_version"], "status": raw["status"],
            "industries": raw["industries"], "by_sector": by_sector,
            "unmapped_industries": sorted(i for i, ss in raw["industries"].items() if not ss),
            "sectors_without_industry": [s for s, inds in by_sector.items() if not inds]}


def status_report(catalog: Catalog, checkout: RegKGCheckout, store_path=None) -> dict:
    states = target_states(catalog, checkout)
    store = store_counts(store_path) if store_path else None
    rows = []
    for t in sorted(catalog.targets.values(), key=lambda t: t.target_id):
        cid = canonical_id(t)
        if cid is None:
            continue
        rec = states.get(t.target_id, {})
        info = rec.get("regkg") or {}
        row = {"target_id": t.target_id, "canonical_id": cid, "part_id": part_id(t),
               "state": rec.get("state", "not_held"), "sections": info.get("sections"),
               "candidates_unreviewed": info.get("candidates_unreviewed"),
               "sectors": sorted(s for s, p in catalog.profiles.items()
                                 if any(l.target_id == t.target_id for l in p.targets))}
        if store is not None:
            row["store"] = store.get(part_id(t))  # None = not in this store
        rows.append(row)
    known = checkout.source_ids()
    return {
        "regkg_commit": checkout.commit(),
        "regkg_taxonomy_version": checkout.taxonomy()["taxonomy_version"],
        "regkg_parts_on_file": len(checkout.held_parts()),
        "cfr_targets": len(rows),
        "held": sum(1 for r in rows if r["state"] != "not_held"),
        "not_held": [r["canonical_id"] for r in rows if r["state"] == "not_held"],
        "unknown_regkg_source_ids": sorted(s.regkg_source_id for s in catalog.sources.values()
                                           if s.regkg_source_id and s.regkg_source_id not in known),
        "store_read": store is not None,
        "targets": rows,
        "note": "Held means RegKG has committed records for the part. Nothing is reviewed.",
    }
