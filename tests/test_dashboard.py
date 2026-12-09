import dataclasses
import re

from cii import dashboard
from cii.catalog import load_catalog
from cii.models import Sector


def test_page_is_self_contained_and_states_its_limits():
    html = dashboard.render(load_catalog(), "2026-12-06")
    assert "<script" not in html.lower() and not re.search(r"\bsrc\s*=", html, re.I)
    links = re.findall(r"href\s*=\s*['\"]?([^'\" >]+)", html, re.I)
    assert links and all(l.startswith("#") for l in links)          # links stay on the page
    assert "url(" not in html and "@import" not in html
    assert "http://" not in html and "https://" not in html
    for phrase in ("not legal advice", "discovery scope", "RegKG not consulted", "17 of 59"):
        assert phrase in html
    assert html.count("<tr><td>") >= 16 + 57


def test_values_are_escaped():
    cat = load_catalog()
    evil = cat.taxonomy.sectors[0].model_copy(update={"label": "<img src=x onerror=alert(1)>"})
    tax = cat.taxonomy.model_copy(update={"sectors": (evil, *cat.taxonomy.sectors[1:])})
    html = dashboard.render(dataclasses.replace(cat, taxonomy=tax), "2026-12-06")
    assert "<img" not in html and "&lt;img src=x" in html


def test_a_one_sector_page_shows_only_that_sector_and_counts_only_its_own():
    html = dashboard.render(load_catalog(), "2026-12-06", sector_ids=["chem"])
    assert "<title>Chemical Intelligence" in html and "1</b> of 16 sectors shown" in html
    assert "openFDA" not in html and "EPA Facility Registry Service" in html
    assert "research use only" in html and "endpoint not verified" in html      # approved rights, no confirmed endpoint
    assert "id='s-chem' open" in html and "id='s-health'" not in html


def test_unknown_is_said_in_words_not_shown_as_zero():
    html = dashboard.render(load_catalog(), "2026-12-06")
    assert "No evidence store was given" in html and "not the same as zero" in html
    assert "RegKG was not consulted" in html and "not looked at" in html


def test_evidence_counts_and_term_owners_are_shown(tmp_path):
    from cii.store import EvidenceStore
    store = EvidenceStore()
    store.mint_entity("recall", "openfda-recall", "X-1", "<b>synthetic</b>")
    html = dashboard.render(load_catalog(), "2026-12-06", store=store)
    assert "<td>recall<td>recalls<td class=n>1" in html and "candidates awaiting review" in html
    assert "USES_FUEL · energy" in html and "SAME_AS · person only" in html and "<b>synthetic" not in html
