import shutil

import pytest
import yaml

from cii.catalog import DATA_DIR, CatalogError, load_catalog
from cii.models import Source


@pytest.fixture(scope="module")
def cat():
    return load_catalog()


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(DATA_DIR, d)
    return d


def edit(path, fn):
    raw = yaml.safe_load(path.read_text())
    fn(raw)
    path.write_text(yaml.safe_dump(raw))


def test_exactly_16_sectors_with_profiles(cat):
    assert len(cat.sectors) == 16
    assert set(cat.profiles) == set(cat.sectors)


def test_sector_catalog_milestone(cat):
    """Roadmap gate: every profile has owner, scope, status, facts, source, gaps, jurisdiction."""
    for p in cat.profiles.values():
        assert p.owner and p.scope and p.status and p.jurisdiction
        assert p.required_facts and p.known_gaps and p.sources and p.targets


VERIFIED_SOURCES = {"cisa-kev", "eia", "openfda", "epa-frs", "nvd", "epa-echo", "epa-sdwis", "fdic-bankfind", "cms-provider-data", "bts", "census-cbp", "fema", "nrc-adams", "usaspending", "gsa-buildings", "usace-nid", "fcc-opendata"}      # docs/source-review, Decisions
RESEARCH_ONLY = {"epa-frs", "epa-tri", "epa-echo", "epa-rmp", "epa-sdwis", "fdic-bankfind", "cms-provider-data", "bts", "census-cbp", "fema", "nrc-adams", "usaspending", "gsa-buildings", "usace-nid", "fcc-opendata"}     # rights approved with a use limit


def test_only_the_sources_the_owner_approved_have_left_candidate(cat):
    # Each promotion is a recorded decision by a person; the data must not claim more.
    assert {s.source_id for s in cat.sources.values() if s.status.value != "candidate"} == VERIFIED_SOURCES
    assert {s.source_id for s in cat.sources.values() if s.rights_status != "unreviewed"} == VERIFIED_SOURCES | RESEARCH_ONLY
    assert {s.source_id for s in cat.sources.values() if s.use_limit} == RESEARCH_ONLY
    assert all("non-commercial" in cat.sources[s].use_limit for s in RESEARCH_ONLY)
    assert all(t.status == "candidate" for t in cat.targets.values())
    assert all(l.relevance == "candidate" for p in cat.profiles.values() for l in p.targets)


def test_resolve_by_label_and_alias(cat):
    assert cat.resolve_sector("Water and Wastewater Systems") == "water"
    assert cat.resolve_sector("telecom") == "comms"
    with pytest.raises(KeyError):
        cat.resolve_sector("space")


def test_alias_collision_rejected(data):
    def clash(raw):
        raw["sectors"][0]["aliases"].append("Energy")
    edit(data / "taxonomy.yaml", clash)
    with pytest.raises(CatalogError, match="alias collision"):
        load_catalog(data)


def test_seventeenth_sector_rejected(data):
    def add(raw):
        raw["sectors"].append({"sector_id": "space", "number": 16, "label": "Space", "mvp_rank": 3})
    edit(data / "taxonomy.yaml", add)
    with pytest.raises(CatalogError, match="exactly 16"):
        load_catalog(data)


def test_unknown_target_and_missing_source_rejected(data):
    def bad(raw):
        raw["targets"].append({"target_id": "cfr-99-1"})
        raw["sources"] = [s for s in raw["sources"] if s["source_id"] != "epa-echo"]
    edit(data / "profiles" / "chem.yaml", bad)
    with pytest.raises(CatalogError) as e:
        load_catalog(data)
    text = str(e.value)
    assert "unknown target cfr-99-1" in text
    assert "needs source epa-echo" in text


def test_duplicate_canonical_artifact_rejected(data):
    def dup(raw):
        raw["targets"].append({"target_id": "cfr-40-68-copy", "kind": "cfr_part", "source_id": "ecfr",
                               "locator": "title:40/part:68", "label": "dup"})
    edit(data / "targets.yaml", dup)
    with pytest.raises(CatalogError, match="duplicates canonical artifact cfr-40-68"):
        load_catalog(data)


def test_source_cannot_be_promoted_without_rights_review():
    base = dict(source_id="x", name="X", owner="o", authority_role="publisher",
                hosts=["example.gov"], access="public_api")
    with pytest.raises(ValueError, match="rights review"):
        Source(**base, status="active")
    assert Source(**base, status="active", rights_status="approved").status.value == "active"
    with pytest.raises(ValueError, match="bare lowercase DNS"):
        Source(**{**base, "hosts": ["https://example.gov/api"]})
