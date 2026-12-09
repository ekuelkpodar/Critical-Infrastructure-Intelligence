"""The Nuclear module on the NRC's List of Power Reactor Units, with a synthetic page only."""
from pathlib import Path

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.nrc_reactors import URL
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

PAGE = (Path(__file__).parent / "fixtures" / "synthetic_nrc_reactors.html").read_text()
ALL = graph.STATUSES
TARGET = "ds-nrc-public-records"


class Site:
    def __init__(self, page=PAGE):
        self.page, self.calls = page, []

    def get(self, url, hosts, max_bytes, headers=None):
        self.calls.append((url, list(hosts)))
        return Response(200, self.page.encode(), url)


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect(TARGET)


def loaded(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    return cat, raw, store, datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")


def test_one_page_one_table_and_the_location_is_reduced_to_its_state(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    assert site.calls == [(URL, ["www.nrc.gov"])] and r["state"] == "complete"
    assert "non-commercial" in cat.sources["nrc-adams"].use_limit
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    assert [x["docket"] for x in recs] == ["05009901", "05009902", "05009903", "05209904"]
    assert recs[0] == {"docket": "05009901", "plant_name": "Synthetic Point 1", "license_number": "XX-1",
                       "reactor_type": "PWR", "reference_state": "ZZ", "owner_operator": "Synthetic Power Co. (test data)",
                       "nrc_region": "1", "record_index": 0}
    assert "NEVER READ" not in str(recs) and "Nowhere" not in str(recs)


@pytest.mark.parametrize("page", [
    PAGE.replace('summary="List of Power Reactor Units"', 'summary="Something else"'),       # the table is gone
    PAGE.replace("<table><tr><td>another", '<table summary="List of Power Reactor Units"><tr><td>another'),   # two of them
    PAGE.replace("Owner/Operator", "Licensee"),                                               # a heading changed
    PAGE.replace("05009902", "05009901"),                                                     # one docket twice
    PAGE.replace("<br>05009903", ""),                                                         # a unit with no docket
    PAGE.replace("of Elsewhere, YY", "of Elsewhere"),                                         # no state to read
    PAGE.replace("<td><p>XX-4</p></td>", ""),                                                 # a short row
    PAGE.replace("<td><p>2</p></td></tr>\n</tbody>", "<td><p>two</p></td></tr>\n</tbody>"),
])
def test_a_page_whose_table_has_changed_is_refused_whole(tmp_path, page):
    assert page != PAGE
    try:
        state = collect(tmp_path, Site(page))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_units_are_candidates_with_the_nrcs_words_and_nothing_about_condition_or_place(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 4 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")["assertions_proposed"] == 0
    unit = store.mint_entity("reactor_unit", "nrc-docket", "05009903")
    facts = {f.key: f.value for f in graph.facts_for(store, unit, statuses=ALL) if f.key != "source_record_sha256"}
    assert facts == {"license_number_as_reported": "XX-3", "reactor_type_as_reported": "BWR", "reference_town_state_as_reported": "YY",
                     "owner_or_operator_as_reported": "Imaginary Valley Authority (test data)", "nrc_region_as_reported": "2"}
    assert graph.facts_for(store, unit) == [] and graph.neighborhood(store, unit, statuses=ALL)["edges"] == []
    kinds = {row[0] for row in store.db.execute("SELECT DISTINCT kind FROM entity").fetchall()}
    assert kinds == {"reactor_unit"}                      # the owner or operator is a name on the unit, not a new entity
    text = " ".join(str(v) for row in store.db.execute("SELECT * FROM assertion").fetchall() for v in row)
    assert "NEVER READ" not in text and "miles" not in text
    b = modules.binding("nrc-adams")
    assert "says nothing about a unit's condition" in b.caveat and "never ranked" in b.caveat
    assert modules.owner("nrc-adams").module_id == "nuclear" and modules.ACTIVE.kinds["reactor_unit"] == "nuclear"


def test_the_sectors_questions_count_and_never_rank(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    nuclear = modules.load_all()["nuclear"]
    assert all(a.count_by and not a.where for a in nuclear.analytics)          # every question is a count
    def counts(aid):
        a = next(x for x in nuclear.analytics if x.analytic_id == aid)
        assert a.sources == ("nrc-adams",) and "never ranked" in a.caveat
        out = query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
        return {c["value"]: c["entities"] for c in out["counts"]}
    assert counts("reactor-units-by-type") == {"PWR": 3, "BWR": 1}
    assert counts("reactor-units-by-reference-town-state") == {"ZZ": 2, "YY": 2}
    assert counts("reactor-units-by-nrc-region") == {"1": 2, "2": 2}
    assert counts("reactor-units-by-owner-or-operator")["Synthetic Power Co. (test data)"] == 2
