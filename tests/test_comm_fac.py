"""The Commercial Facilities module, which reads the economic engine's cells. Synthetic records only."""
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


def test_it_binds_nothing_and_says_every_group_is_broader_than_the_sector():
    mod = modules.load_all()["comm-fac"]
    assert mod.kind == "sector" and mod.consumes == ("census-cbp",) and not mod.datasets
    assert not mod.ontology.kinds and modules.owner("census-cbp").module_id == "economic"
    assert modules.check(load_catalog()) == [] and len(mod.analytics) == 6
    for a in mod.analytics:
        assert a.sources == ("census-cbp",) and a.kind == "industry_statistic"
        assert "broader than the sector" in a.caveat and "not CISA's" in a.caveat and "no business is named" in a.caveat
    schema = mod.schemas["industry_group"]
    with pytest.raises(ValueError):                       # a four-digit code is not held, so it cannot be declared
        schema(slug="x", cisa_terms=("gaming",), group="x", cbp_code="7132//", broader_because="x")
    with pytest.raises(ValueError):
        schema(slug="x", cisa_terms=(), group="x", cbp_code="713///", broader_because="x")


def test_each_question_finds_its_one_cell_and_a_withheld_figure_stays_absent(store):
    mod = modules.load_all()["comm-fac"]
    found = {}
    for a in mod.analytics:
        out = query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
        (row,) = out["results"]
        found[a.analytic_id] = row["entity"]["external_id"]
        assert query.find(store, a.kind, a.where, a.follow, limit=10, sources=a.sources)["matched"] == 0   # unreviewed: hidden by default
    assert found == {
        "retail-trade-statistics": "census-cbp:2023/10/44----",
        "accommodation-statistics": "census-cbp:2023/10/721///",
        "real-estate-statistics": "census-cbp:2023/10/531///",
        "performing-arts-and-spectator-sports-statistics": "census-cbp:2023/10/711///",
        "amusement-gambling-and-recreation-statistics": "census-cbp:2023/10/713///",
        "motion-picture-and-sound-recording-statistics": "census-cbp:2023/10/512///",
    }
    arts = store.mint_entity("industry_statistic", "census-cbp", "2023/10/711///")
    facts = {f.key: f.value for f in graph.facts_for(store, arts, statuses=ALL)}
    assert facts["establishments_as_reported"] == 230 and facts["employment_noise_flag_as_reported"] == "N"
    assert "employment_mid_march_as_reported" not in facts
    casinos = store.db.execute("SELECT 1 FROM entity WHERE external_id LIKE ?", ("%7132%",)).fetchone()
    assert casinos is None                                # the four-digit gambling row is not held
