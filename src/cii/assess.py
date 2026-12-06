"""Three-valued advisory assessment: applicable / not_applicable / unknown.

An assessment combines one *approved* rule with dated, sourced facts about a
named entity. Anything missing, conflicting or unreviewed yields `unknown`
with an explanation. It never guesses. Output is decision support, not a
legal or compliance determination.
"""
from __future__ import annotations

import operator
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Outcome = Literal["applicable", "not_applicable", "unknown"]
DISCLAIMER = "Advisory research output. Not legal advice or a compliance determination."

_OPS = {
    "eq": operator.eq, "ne": operator.ne, "gt": operator.gt, "ge": operator.ge,
    "lt": operator.lt, "le": operator.le, "in": lambda a, b: a in b,
}


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Fact(_M):
    key: str
    value: Any
    source_id: str = ""
    observed_at: str = ""
    valid_from: str | None = None  # ISO dates; None = open-ended
    valid_to: str | None = None


class Condition(_M):
    fact_key: str
    op: Literal["eq", "ne", "gt", "ge", "lt", "le", "in"]
    value: Any


class Rule(_M):
    rule_id: str
    provision: str                   # target / provision id the rule was reviewed from
    review_status: Literal["candidate", "reviewed", "approved", "rejected"]
    jurisdiction: str
    effective_from: str | None       # None = effective date not established
    effective_to: str | None = None
    conditions: tuple[Condition, ...]      # all must hold
    exceptions: tuple[Condition, ...] = () # any one removes applicability


class Assessment(_M):
    rule_id: str
    provision: str
    entity: str
    as_of: str
    outcome: Outcome
    reasons: tuple[str, ...]
    missing_facts: tuple[str, ...]
    conflicting_facts: tuple[str, ...]
    trace: tuple[dict, ...]
    disclaimer: str = DISCLAIMER


def _lookup(key: str, facts: list[Fact], as_of: str) -> tuple[str, Any, str]:
    """Return (state, value, detail) where state is ok / missing / conflict."""
    usable, unsourced = [], 0
    for f in facts:
        if f.key != key:
            continue
        if not f.source_id or not f.observed_at:
            unsourced += 1
            continue
        if (f.valid_from is None or f.valid_from <= as_of) and (f.valid_to is None or as_of <= f.valid_to):
            usable.append(f)
    if not usable:
        why = f"{unsourced} unsourced fact(s) ignored" if unsourced else "no sourced fact valid on the as-of date"
        return "missing", None, why
    if any(f.value != usable[0].value for f in usable[1:]):
        srcs = ", ".join(sorted({f.source_id for f in usable}))
        return "conflict", None, f"sources disagree ({srcs})"
    return "ok", usable[0].value, f"from {usable[0].source_id}, observed {usable[0].observed_at}"


def _evaluate(cond: Condition, facts: list[Fact], as_of: str, role: str,
              missing: list[str], conflicts: list[str]) -> tuple[bool | None, dict]:
    state, value, detail = _lookup(cond.fact_key, facts, as_of)
    step = {"role": role, "fact_key": cond.fact_key, "op": cond.op, "expected": cond.value,
            "fact_state": state, "fact_value": value, "detail": detail, "result": None}
    if state == "missing":
        missing.append(cond.fact_key)
        return None, step
    if state == "conflict":
        conflicts.append(cond.fact_key)
        return None, step
    try:
        result = bool(_OPS[cond.op](value, cond.value))
    except TypeError:
        step["detail"] += "; value not comparable"
        missing.append(cond.fact_key)
        return None, step
    step["result"] = result
    return result, step


def assess(rule: Rule, entity: str, facts: list[Fact], as_of: str, jurisdiction: str | None) -> Assessment:
    missing: list[str] = []
    conflicts: list[str] = []
    trace: list[dict] = []

    def done(outcome: Outcome, *reasons: str) -> Assessment:
        return Assessment(rule_id=rule.rule_id, provision=rule.provision, entity=entity, as_of=as_of,
                          outcome=outcome, reasons=reasons, missing_facts=tuple(dict.fromkeys(missing)),
                          conflicting_facts=tuple(dict.fromkeys(conflicts)), trace=tuple(trace))

    if rule.review_status != "approved":
        return done("unknown", f"rule is {rule.review_status}, not approved by independent review")
    if not rule.conditions:
        return done("unknown", "rule has no reviewed conditions")
    if not jurisdiction:
        return done("unknown", "entity jurisdiction not provided")
    if jurisdiction != rule.jurisdiction:
        return done("not_applicable", f"rule jurisdiction {rule.jurisdiction} differs from {jurisdiction}")
    if rule.effective_from is None:
        return done("unknown", "effective date of the rule has not been established")
    if as_of < rule.effective_from or (rule.effective_to is not None and as_of > rule.effective_to):
        return done("not_applicable", "as-of date is outside the rule's effective period")

    results = []
    for cond in rule.conditions:
        r, step = _evaluate(cond, facts, as_of, "condition", missing, conflicts)
        results.append(r)
        trace.append(step)
    if any(r is False for r in results):
        return done("not_applicable", "at least one required condition is not met")

    exc = []
    for cond in rule.exceptions:
        r, step = _evaluate(cond, facts, as_of, "exception", missing, conflicts)
        exc.append(r)
        trace.append(step)
    if any(r is True for r in exc):
        return done("not_applicable", "an exception applies")
    if any(r is None for r in results) or any(r is None for r in exc):
        return done("unknown", "required facts are missing or conflicting")
    return done("applicable", "all conditions met and no exception applies")
