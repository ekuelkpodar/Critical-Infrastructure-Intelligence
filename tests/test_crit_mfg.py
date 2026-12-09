"""The economic engine on Census CBP and the Critical Manufacturing module that reads it. Synthetic records only."""
import io
import zipfile
from pathlib import Path

import pytest

from cii import datasets, graph, modules, query
from cii.adapters import ADAPTERS
from cii.adapters.census_cbp import MEMBER, URL
from cii.catalog import load_catalog
from cii.collect import Collector, Response
from cii.raw import RawStore
from cii.store import EvidenceStore

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_cbp.zip"
ALL = graph.STATUSES
TARGET = "ds-census-cbp"
TEXT = zipfile.ZipFile(FIXTURE).read(MEMBER).decode()


def packed(text, member=MEMBER):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(member, text)
    return out.getvalue()


class Site:
    def __init__(self, body=None):
        self.body, self.calls = FIXTURE.read_bytes() if body is None else body, []

    def get(self, url, hosts, max_bytes, headers=None):
        self.calls.append((url, list(hosts)))
        return Response(200, self.body, url)


def collect(tmp_path, site):
    cat, raw = load_catalog(), RawStore(tmp_path)
    return cat, raw, Collector(cat, raw, site, ADAPTERS, live=True).collect(TARGET)


def loaded(tmp_path):
    cat, raw, _ = collect(tmp_path, Site())
    store = EvidenceStore()
    return cat, raw, store, datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")


def test_one_bulk_file_no_key_one_state_three_levels(tmp_path):
    site = Site()
    cat, raw, r = collect(tmp_path, site)
    assert site.calls == [(URL, ["www2.census.gov"])] and "key" not in URL and r["state"] == "complete"
    src = cat.sources["census-cbp"]
    assert "non-commercial" in src.use_limit and "identify" in src.use_limit
    recs = datasets.held_copy(cat, raw, ADAPTERS, TARGET)["records"]
    # Kept: total, sectors, subsectors, all legal forms. Left out: four-digit rows, one legal form, another state.
    assert [x["NAICS"] for x in recs] == ["------", "11----", "115///", "31----", "311///", "312///", "331///", "333///",
                                         "335///", "336///", "424///", "44----", "445///", "493///", "51----", "512///",
                                         "515///", "517///", "531///", "711///", "713///", "72----", "721///", "722///"]
    metals = recs[6]
    assert metals["EMP_NF"] == "N" and "EMP" not in metals and "AP" not in metals and metals["EST"] == 7
    assert recs[9]["EMP"] == 2000 and recs[9]["NAICS"] == "336///" and not [k for x in recs for k in x if k.upper().startswith(("N<", "N5", "E<"))]


@pytest.mark.parametrize("body", [
    b"not a zip",
    packed(TEXT, member="other.txt"),
    packed(TEXT.replace("emp_nf,", "", 1)),                                   # a column the layout promises is gone
    packed(TEXT + "10,336///,-,G,1,G,1,G,1,1,1,1\n"),                         # one industry twice
    packed(TEXT.replace("10,333///,-,H,1500", "10,333///,-,X,1500")),         # a flag the layout does not define
    packed(TEXT.replace("10,333///,-,H,1500", "10,333///,-,H,about 1500")),
    packed(TEXT.replace("10,------,-", "10,------,C")),                       # no total row for the state
    packed(TEXT.replace("10,72----,-,G,40000", "10,72----,-,G")),             # a short row
])
def test_a_file_that_is_not_as_the_layout_says_is_refused_whole(tmp_path, body):
    try:
        state = collect(tmp_path, Site(body))[2]["state"]
    except ValueError:
        state = "refused"
    assert state != "complete"


def test_cells_are_statistics_with_flags_and_a_withheld_figure_is_never_zero(tmp_path):
    cat, raw, store, r = loaded(tmp_path)
    assert r["records"] == 24 and r["status"] == "candidate"
    assert datasets.load(store, cat, raw, ADAPTERS, TARGET, created_by="test-loader")["assertions_proposed"] == 0
    cell = lambda code: store.mint_entity("industry_statistic", "census-cbp", f"2023/10/{code}")
    facts = lambda code: {f.key: f.value for f in graph.facts_for(store, cell(code), statuses=ALL)}
    machinery, metals = facts("333///"), facts("331///")
    assert machinery["employment_mid_march_as_reported"] == 1500 and machinery["employment_noise_flag_as_reported"] == "H"
    assert machinery["annual_payroll_thousand_usd_as_reported"] == 120000 and machinery["data_year"] == "2023"
    assert metals["employment_noise_flag_as_reported"] == "N" and metals["establishments_as_reported"] == 7
    assert not [k for k in metals if k.startswith(("employment_mid", "annual_payroll_thousand", "first_quarter_payroll_thousand"))]
    # A statistic names no business and is linked to nothing.
    assert graph.neighborhood(store, cell("333///"), statuses=ALL)["edges"] == []
    kinds = {row[0] for row in store.db.execute("SELECT DISTINCT kind FROM entity").fetchall()}
    assert kinds == {"industry_statistic"}
    b = modules.binding("census-cbp")
    assert "never zero" in b.caveat and "must not be used to identify any business" in b.caveat


def test_the_engine_owns_the_source_and_the_sector_only_consumes_it():
    mods = modules.load_all()
    eco, mfg = mods["economic"], mods["crit-mfg"]
    assert eco.kind == "engine" and not eco.sector_ids and modules.owner("census-cbp").module_id == "economic"
    assert mfg.kind == "sector" and mfg.consumes == ("census-cbp",) and not mfg.datasets
    assert modules.ACTIVE.kinds["industry_statistic"] == "economic" and modules.check(load_catalog()) == []
    assert sorted(a.where[0][-6:-3] for a in mfg.analytics if a.analytic_id.endswith("-statistics")) == ["331", "333", "335", "336"]
    with pytest.raises(ValueError):
        mfg.schemas["sector_industry"](slug="x", cisa_term="x", naics_subsector="33")


def test_the_sectors_questions_answer_from_the_engines_cells(tmp_path):
    _, _, store, _ = loaded(tmp_path)
    mfg = modules.load_all()["crit-mfg"]
    def run(aid):
        a = next(x for x in mfg.analytics if x.analytic_id == aid)
        assert a.sources == ("census-cbp",) and "not CISA's" in a.caveat and "no business" in a.caveat
        return query.find(store, a.kind, a.where, a.follow, ALL, 10, a.count_by, sources=a.sources)
    for slug, code in (("primary-metals", "331"), ("machinery", "333"), ("electrical-equipment", "335"),
                       ("transportation-equipment", "336")):
        assert [r["entity"]["external_id"] for r in run(f"{slug}-statistics")["results"]] == [f"census-cbp:2023/10/{code}///"]
    flags = run("manufacturing-subsectors-by-employment-noise-flag")
    assert flags["matched"] == 6 and {c["value"]: c["entities"] for c in flags["counts"]} == {"G": 2, "H": 2, "J": 1, "N": 1}
