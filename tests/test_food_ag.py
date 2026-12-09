"""The Food and Agriculture module, which reads the economic engine's cells. Synthetic records only."""
from pathlib import Path

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_cbp.zip"
ALL = graph.STATUSES


class Site:
    def get(self, url, hosts, max_bytes, headers=None):
        return Response(200, FIXTURE.read_bytes(), url)


@pytest.fixture()
def store(tmp_path):
    cat, raw, store = load_catalog(), RawStore(tmp_path), EvidenceStore()
    Collector(cat, raw, Site(), ADAPTERS, live=True).collect("ds-census-cbp")
    datasets.load(store, cat, raw, ADAPTERS, "ds-census-cbp", created_by="test-loader")
    return store


def test_it_binds_nothing_and_every_caveat_says_farms_are_not_counted():
    mod = modules.load_all()["food-ag"]
    assert mod.kind == "sector" and mod.sector_ids == ("food-ag",) and mod.consumes == ("census-cbp", "openfda") and not mod.datasets
    assert not mod.ontology.kinds and modules.owner("census-cbp").module_id == "economic"
    assert modules.check(load_catalog()) == [] and len(mod.analytics) == 11
    industry = [a for a in mod.analytics if a.kind == "industry_statistic"]
    assert len(industry) == 8
    for a in industry:
        assert a.sources == ("census-cbp",) and a.kind == "industry_statistic" and not a.count_by
        assert "nothing here is about farms" in a.caveat and "not CISA's" in a.caveat and "no business is named" in a.caveat
        assert "This group is not the sector" in a.caveat
    # No question is asked of a crop or animal production cell: the source does not have them.
    assert not [a for a in mod.analytics for w in a.where if "=111" in w or "=112" in w]
    whole = next(a for a in mod.analytics if a.analytic_id == "agriculture-forestry-fishing-covered-part-statistics")
    assert "not a count of farms" in whole.caveat
    schema = mod.schemas["industry_group"]
    with pytest.raises(ValueError):                       # a four-digit code is not held, so it cannot be declared
        schema(slug="x", stages=("slaughter",), group="x", cbp_code="3116//", broader_because="x")
    with pytest.raises(ValueError):
        schema(slug="x", stages=(), group="x", cbp_code="311///", broader_because="x")


def test_each_question_finds_its_one_cell_and_no_farm_cell_exists(store):
    mod = modules.load_all()["food-ag"]
    found = {}
    for a in (x for x in mod.analytics if x.kind == "industry_statistic"):
        out = query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
        (row,) = out["results"]
        found[a.analytic_id] = row["entity"]["external_id"]
        assert query.find(store, a.kind, a.where, a.follow, limit=10, sources=a.sources)["matched"] == 0   # unreviewed: hidden by default
    assert found == {
        "food-manufacturing-statistics": "census-cbp:2023/10/311///",
        "beverage-and-tobacco-manufacturing-statistics": "census-cbp:2023/10/312///",
        "nondurable-goods-wholesale-statistics": "census-cbp:2023/10/424///",
        "warehousing-and-storage-statistics": "census-cbp:2023/10/493///",
        "food-and-beverage-stores-statistics": "census-cbp:2023/10/445///",
        "food-services-and-drinking-places-statistics": "census-cbp:2023/10/722///",
        "agriculture-support-activities-statistics": "census-cbp:2023/10/115///",
        "agriculture-forestry-fishing-covered-part-statistics": "census-cbp:2023/10/11----",
    }
    storage = store.mint_entity("industry_statistic", "census-cbp", "2023/10/493///")
    facts = {f.key: f.value for f in graph.facts_for(store, storage, statuses=ALL)}
    assert facts["establishments_as_reported"] == 95 and facts["employment_noise_flag_as_reported"] == "N"
    assert "employment_mid_march_as_reported" not in facts            # withheld is absent, never zero
    for farms in ("111", "112"):
        assert store.db.execute("SELECT 1 FROM entity WHERE external_id LIKE ?", (f"%/{farms}%",)).fetchone() is None
