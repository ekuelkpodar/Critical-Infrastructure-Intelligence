"""The rule below is SYNTHETIC test data, not a statement of any real law."""
from cii.assess import Condition, Fact, Rule, assess

RULE = Rule(
    rule_id="test-rule", provision="synthetic:1", review_status="approved", jurisdiction="US",
    effective_from="2020-01-01",
    conditions=(Condition(fact_key="quantity_lbs", op="ge", value=1000),
                Condition(fact_key="role", op="eq", value="operator")),
    exceptions=(Condition(fact_key="is_retail", op="eq", value=True),),
)


def fact(key, value, source="src-a", **kw):
    return Fact(key=key, value=value, source_id=source, observed_at="2026-01-01", **kw)


FULL = [fact("quantity_lbs", 5000), fact("role", "operator"), fact("is_retail", False)]


def run(facts, rule=RULE, as_of="2026-06-01", jurisdiction="US"):
    return assess(rule, "entity:test", facts, as_of, jurisdiction)


def test_applicable_with_full_trace():
    a = run(FULL)
    assert a.outcome == "applicable"
    assert [s["result"] for s in a.trace] == [True, True, False]
    assert all("src-a" in s["detail"] for s in a.trace)
    assert "Not legal advice" in a.disclaimer


def test_failed_condition_is_not_applicable_even_with_gaps():
    a = run([fact("quantity_lbs", 10)])
    assert a.outcome == "not_applicable"


def test_missing_fact_is_unknown():
    a = run([FULL[0], FULL[2]])
    assert a.outcome == "unknown" and a.missing_facts == ("role",)


def test_missing_exception_fact_is_unknown():
    a = run(FULL[:2])
    assert a.outcome == "unknown" and a.missing_facts == ("is_retail",)


def test_exception_applies():
    assert run(FULL[:2] + [fact("is_retail", True)]).outcome == "not_applicable"


def test_conflicting_sources_are_unknown():
    a = run(FULL + [fact("quantity_lbs", 10, source="src-b")])
    assert a.outcome == "unknown" and a.conflicting_facts == ("quantity_lbs",)


def test_unsourced_and_expired_facts_are_ignored():
    unsourced = [Fact(key="quantity_lbs", value=5000)] + FULL[1:]
    assert run(unsourced).outcome == "unknown"
    expired = [fact("quantity_lbs", 5000, valid_to="2025-12-31")] + FULL[1:]
    assert run(expired).outcome == "unknown"


def test_unapproved_rule_never_decides():
    for status in ("candidate", "reviewed", "rejected"):
        a = run(FULL, rule=RULE.model_copy(update={"review_status": status}))
        assert a.outcome == "unknown" and a.trace == ()


def test_dates_and_jurisdiction():
    assert run(FULL, as_of="2019-06-01").outcome == "not_applicable"
    assert run(FULL, rule=RULE.model_copy(update={"effective_from": None})).outcome == "unknown"
    assert run(FULL, jurisdiction="US-TX").outcome == "not_applicable"
    assert run(FULL, jurisdiction=None).outcome == "unknown"
