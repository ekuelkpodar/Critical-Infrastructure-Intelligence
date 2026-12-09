"""The Communications module's industry questions, which read the economic engine's cells. Synthetic records only."""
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


def test_it_binds_nothing_and_says_a_count_is_of_businesses_not_networks():
    mod = modules.load_all()["comms"]
    assert mod.kind == "sector" and mod.sector_ids == ("comms",) and mod.consumes == ("census-cbp",)
    assert modules.owner("census-cbp").module_id == "economic" and modules.check(load_catalog()) == []
    industry = [a for a in mod.analytics if a.kind == "industry_statistic"]
    assert len(industry) == 3 and len(mod.analytics) == 8
    for a in industry:
        assert a.sources == ("census-cbp",) and a.kind == "industry_statistic" and not a.count_by
        assert "broader than the sector" in a.caveat and "not CISA's" in a.caveat and "no business is named" in a.caveat
        assert "not a tower, cable or station" in a.caveat
    telecom = next(a for a in mod.analytics if a.analytic_id == "telecommunications-statistics")
    assert "cannot be told apart" in telecom.caveat       # wireline, wireless, satellite and cable are one group here
    schema = mod.schemas["industry_group"]
    with pytest.raises(ValueError):                       # a four-digit code is not held, so it cannot be declared
        schema(slug="x", cisa_terms=("satellite",), group="x", cbp_code="5174//", broader_because="x")
    with pytest.raises(ValueError):
        schema(slug="x", cisa_terms=(), group="x", cbp_code="517///", broader_because="x")


def test_each_question_finds_its_one_cell_and_no_network_kind_is_split_out(store):
    mod = modules.load_all()["comms"]
    found = {}
    for a in (x for x in mod.analytics if x.kind == "industry_statistic"):
        out = query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
        (row,) = out["results"]
        found[a.analytic_id] = row["entity"]["external_id"]
        assert query.find(store, a.kind, a.where, a.follow, limit=10, sources=a.sources)["matched"] == 0   # unreviewed: hidden by default
    assert found == {
        "telecommunications-statistics": "census-cbp:2023/10/517///",
        "broadcasting-statistics": "census-cbp:2023/10/515///",
        "information-sector-statistics": "census-cbp:2023/10/51----",
    }
    radio = store.mint_entity("industry_statistic", "census-cbp", "2023/10/515///")
    facts = {f.key: f.value for f in graph.facts_for(store, radio, statuses=ALL)}
    assert facts["establishments_as_reported"] == 26 and facts["employment_noise_flag_as_reported"] == "N"
    assert "employment_mid_march_as_reported" not in facts            # withheld is absent, never zero
    wireless = store.db.execute("SELECT 1 FROM entity WHERE external_id LIKE ?", ("%5173%",)).fetchone()
    assert wireless is None                               # the four-digit wireless row in the file is not held
