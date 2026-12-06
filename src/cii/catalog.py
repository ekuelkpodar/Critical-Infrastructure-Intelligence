"""Load and cross-validate the taxonomy, source registry, targets and profiles."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import ValidationError

from .models import Sector, SectorProfile, Source, Target, Taxonomy

DATA_DIR = Path(__file__).parent / "data"
EXPECTED_SECTORS = 16


class CatalogError(Exception):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("catalog validation failed:\n  - " + "\n  - ".join(problems))


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


@dataclass(frozen=True)
class Catalog:
    taxonomy: Taxonomy
    sources: dict[str, Source]
    targets: dict[str, Target]
    profiles: dict[str, SectorProfile]

    @property
    def sectors(self) -> dict[str, Sector]:
        return {s.sector_id: s for s in self.taxonomy.sectors}

    def resolve_sector(self, name: str) -> str:
        """Map an id, label or alias to a stable sector_id."""
        if name in self.sectors:
            return name
        wanted = _norm(name)
        for s in self.taxonomy.sectors:
            if wanted in {_norm(s.label), *(_norm(a) for a in s.aliases)}:
                return s.sector_id
        raise KeyError(f"unknown sector {name!r}")


def _read(path: Path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_catalog(data_dir: Path | None = None) -> Catalog:
    """Parse and validate everything; raise CatalogError listing every problem."""
    d = Path(data_dir) if data_dir else DATA_DIR
    problems: list[str] = []

    def build(model, raw, where):
        try:
            return model.model_validate(raw)
        except ValidationError as e:
            for err in e.errors():
                loc = ".".join(str(p) for p in err["loc"])
                problems.append(f"{where}: {loc}: {err['msg']}")
            return None

    taxonomy = build(Taxonomy, _read(d / "taxonomy.yaml"), "taxonomy.yaml")
    sources: dict[str, Source] = {}
    for raw in _read(d / "sources.yaml")["sources"]:
        s = build(Source, raw, f"sources.yaml[{raw.get('source_id')}]")
        if s:
            if s.source_id in sources:
                problems.append(f"sources.yaml: duplicate source_id {s.source_id}")
            sources[s.source_id] = s
    targets: dict[str, Target] = {}
    for raw in _read(d / "targets.yaml")["targets"]:
        t = build(Target, raw, f"targets.yaml[{raw.get('target_id')}]")
        if t:
            if t.target_id in targets:
                problems.append(f"targets.yaml: duplicate target_id {t.target_id}")
            targets[t.target_id] = t
    profiles: dict[str, SectorProfile] = {}
    for path in sorted((d / "profiles").glob("*.yaml")):
        p = build(SectorProfile, _read(path), f"profiles/{path.name}")
        if p:
            if p.sector_id != path.stem:
                problems.append(f"profiles/{path.name}: sector_id {p.sector_id} does not match file name")
            if p.sector_id in profiles:
                problems.append(f"profiles/{path.name}: duplicate profile for {p.sector_id}")
            profiles[p.sector_id] = p

    if taxonomy:
        problems += _check_taxonomy(taxonomy)
        problems += _check_links(taxonomy, sources, targets, profiles)
    if problems:
        raise CatalogError(problems)
    return Catalog(taxonomy, sources, targets, profiles)


def _check_taxonomy(tax: Taxonomy) -> list[str]:
    out = []
    ids = [s.sector_id for s in tax.sectors]
    if len(tax.sectors) != EXPECTED_SECTORS:
        out.append(f"taxonomy: expected exactly {EXPECTED_SECTORS} sectors, found {len(tax.sectors)}")
    if len(set(ids)) != len(ids):
        out.append("taxonomy: duplicate sector_id")
    if sorted(s.number for s in tax.sectors) != list(range(1, len(tax.sectors) + 1)):
        out.append("taxonomy: sector numbers must be 1..N without gaps or repeats")
    # No name (id, label or alias) may resolve to two different sectors.
    seen: dict[str, str] = {}
    for s in tax.sectors:
        for name in {_norm(s.sector_id), _norm(s.label), *(_norm(a) for a in s.aliases)}:
            if seen.setdefault(name, s.sector_id) != s.sector_id:
                out.append(f"taxonomy: alias collision {name!r} between {seen[name]} and {s.sector_id}")
    return out


def _check_links(tax, sources, targets, profiles) -> list[str]:
    out = []
    sector_ids = {s.sector_id for s in tax.sectors}
    for missing in sorted(sector_ids - profiles.keys()):
        out.append(f"profiles: no profile for sector {missing}")
    for extra in sorted(profiles.keys() - sector_ids):
        out.append(f"profiles: profile {extra} is not in the taxonomy")

    locators: dict[tuple[str, str], str] = {}
    for t in targets.values():
        if t.source_id not in sources:
            out.append(f"targets: {t.target_id} references unknown source {t.source_id}")
        key = (t.source_id, t.locator)
        if locators.setdefault(key, t.target_id) != t.target_id:
            out.append(f"targets: {t.target_id} duplicates canonical artifact {locators[key]}")

    referenced: set[str] = set()
    for p in profiles.values():
        where = f"profiles/{p.sector_id}"
        if p.taxonomy_version != tax.version:
            out.append(f"{where}: taxonomy_version {p.taxonomy_version} != {tax.version}")
        src_ids = [l.source_id for l in p.sources]
        tgt_ids = [l.target_id for l in p.targets]
        sub_ids = [s.subsector_id for s in p.subsectors]
        for label, ids in (("source", src_ids), ("target", tgt_ids), ("subsector", sub_ids)):
            for dup in sorted({i for i in ids if ids.count(i) > 1}):
                out.append(f"{where}: duplicate {label} {dup}")
        for sid in sub_ids:
            if not sid.startswith(p.sector_id + "."):
                out.append(f"{where}: subsector {sid} must be prefixed with the sector id")
        for sid in src_ids:
            if sid not in sources:
                out.append(f"{where}: unknown source {sid}")
        for link in p.targets:
            t = targets.get(link.target_id)
            if t is None:
                out.append(f"{where}: unknown target {link.target_id}")
                continue
            referenced.add(t.target_id)
            if t.source_id not in src_ids:
                out.append(f"{where}: target {t.target_id} needs source {t.source_id} listed in the profile")
            if link.relevance in ("reviewed", "approved") and t.status == "candidate":
                out.append(f"{where}: {t.target_id} relevance is {link.relevance} but the target itself is unverified")
    for orphan in sorted(targets.keys() - referenced):
        out.append(f"targets: {orphan} is not selected by any profile")
    return out
