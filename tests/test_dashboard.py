import dataclasses
import re

from cii import dashboard
from cii.catalog import load_catalog
from cii.models import Sector


def test_page_is_self_contained_and_states_its_limits():
    html = dashboard.render(load_catalog(), "2026-12-06")
    assert "<script" not in html.lower() and not re.search(r"(src|href)\s*=", html, re.I)
    assert "http://" not in html and "https://" not in html
    for phrase in ("not legal advice", "discovery scope", "RegKG not consulted", "0 of 57"):
        assert phrase in html
    assert html.count("<tr><td>") >= 16 + 57


def test_values_are_escaped():
    cat = load_catalog()
    evil = cat.taxonomy.sectors[0].model_copy(update={"label": "<img src=x onerror=alert(1)>"})
    tax = cat.taxonomy.model_copy(update={"sectors": (evil, *cat.taxonomy.sectors[1:])})
    html = dashboard.render(dataclasses.replace(cat, taxonomy=tax), "2026-12-06")
    assert "<img" not in html and "&lt;img src=x" in html
