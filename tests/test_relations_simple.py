"""Phase 2 close, branch B: the simple decision rule (pure).

The raw choice at its threshold, the date-order guard for `replaces`, and the
single-event rule for `same` between two observations. Kind is otherwise a
label only: no matrix, no †/‡/§, no origin / precision / time-unresolved guard.
A blocked same / replaces / conflict is possibly_* (decision 3).
"""

from datetime import datetime, timezone

import pytest

from mnemo.server.services import relations as r
from mnemo.server.services.relations import Answers, Side, Thresholds
from mnemo.server.services.relations import decide as _decide
from mnemo.server.services.relations import replay as _replay


def decide(new, old, a, th=None):
    """The simple rule is selectable, not the default: pin it when no thresholds are given."""
    return _decide(new, old, a, th or Thresholds(rule="simple"))


def replay(inputs, probs, th=None):
    return _replay(inputs, probs, th or Thresholds(rule="simple"))

D1 = datetime(2026, 11, 20, tzinfo=timezone.utc)
D2 = datetime(2026, 11, 23, tzinfo=timezone.utc)


def side(kind, when=D2, precision="day", basis="event", origin="unspecified", unresolved=False):
    return Side(kind=kind, valid_from=when, precision=precision, basis=basis,
                origin_class=origin, time_unresolved=unresolved)


def ans(raw, p=0.95, change=0.0, attr=0.0, corr=0.0):
    """Harsh yes/no answers by default: the simple rule must not look at them."""
    probs = {k: 0.0 for k in r.RELATIONS}
    probs[raw] = p
    rest = [k for k in r.RELATIONS if k != raw]
    for k in rest:
        probs[k] = (1 - p) / len(rest)
    return Answers(relation=probs, change=change, same_attribute=attr, correction=corr)


def test_matrix_is_the_default_rule():
    """Phase 2 close: branch A on the weighted P_raw (Tom, 2026-12-16); simple stays selectable."""
    assert Thresholds().rule == "matrix"


def test_unknown_rule_is_refused():
    with pytest.raises(ValueError):
        decide(side("state"), side("state", D1), ans("replaces"), Thresholds(rule="marginal"))


KINDS = (*r.KINDS, "unknown")


@pytest.mark.parametrize("new_kind", KINDS)
@pytest.mark.parametrize("old_kind", KINDS)
@pytest.mark.parametrize("raw", ("replaces", "refines", "conflict", "unrelated"))
def test_kind_does_not_gate_any_relation(new_kind, old_kind, raw):
    """Every kind pair, including unknown: a confident raw choice stands."""
    d = decide(side(new_kind, D2), side(old_kind, D1), ans(raw))
    assert (d.final, d.guard) == (raw, None)


@pytest.mark.parametrize("raw, p", [("replaces", 0.79), ("same", 0.84), ("conflict", 0.59)])
def test_below_threshold_is_possibly(raw, p):
    d = decide(side("state"), side("state", D1), ans(raw, p=p))
    assert (d.final, d.guard) == (r.POSSIBLY[raw], "threshold")


def test_refines_below_threshold_is_unrelated():
    d = decide(side("state"), side("state", D1), ans("refines", p=0.45))
    assert (d.final, d.guard) == ("unrelated", "threshold")


@pytest.mark.parametrize("raw", ("replaces", "same", "conflict", "refines"))
def test_at_threshold_passes(raw):
    th = Thresholds(rule="simple")
    assert decide(side("state"), side("state", D1), ans(raw, p=th.for_relation(raw)), th).final == raw


def test_thresholds_are_configurable():
    assert decide(side("state"), side("state", D1), ans("replaces", p=0.6), Thresholds(replaces=0.5, rule="simple")).final == "replaces"


# ── the date-order guard ──
def test_older_atom_never_replaces_a_newer_one():
    d = decide(side("state", D1), side("state", D2), ans("replaces"))
    assert (d.final, d.guard) == ("possibly_replaces", "date_order")


def test_date_order_at_coarser_precision():
    same_month = side("state", datetime(2026, 11, 1, tzinfo=timezone.utc), precision="month")
    assert decide(same_month, side("state", D2), ans("replaces")).final == "replaces"
    earlier = side("state", datetime(2026, 10, 1, tzinfo=timezone.utc), precision="month")
    assert decide(earlier, side("state", D2), ans("replaces")).guard == "date_order"


def test_unknown_precision_compares_by_year():
    assert decide(side("state", D2, precision="unknown"), side("state", D1), ans("replaces")).final == "replaces"
    last_year = side("state", datetime(2025, 6, 1, tzinfo=timezone.utc), precision="unknown")
    assert decide(last_year, side("state", D1), ans("replaces")).guard == "date_order"


def test_undated_side_skips_the_date_order_guard():
    assert decide(side("state", None), side("state", D1), ans("replaces")).final == "replaces"


@pytest.mark.parametrize("raw", ("same", "conflict", "refines"))
def test_date_order_applies_to_replaces_only(raw):
    assert decide(side("state", D1), side("state", D2), ans(raw)).final == raw


# ── guards the simple rule dropped ──
def test_no_origin_guard():
    d = decide(side("state", origin="measurement"), side("state", D1, origin="user_stated"), ans("replaces"))
    assert (d.final, d.guard) == ("replaces", None)


@pytest.mark.parametrize("new", [side("state", precision="year"), side("plan", unresolved=True)])
def test_no_precision_or_time_unresolved_guard(new):
    assert decide(new, side("state", D1, precision="year"), ans("replaces")).final == "replaces"


def test_no_change_attribute_or_correction_condition():
    d = decide(side("observation"), side("state", D1), ans("replaces", change=0.0, attr=0.0, corr=0.0))
    assert (d.final, d.guard) == ("replaces", None)


# ── the single-event rule for same ──
@pytest.mark.parametrize("new, old, ok", [
    (side("observation", D2), side("observation", D2), True),
    (side("observation", D2), side("observation", D1), False),
    (side("observation", D2, basis="stated"), side("observation", D2), False),
    (side("observation", D2, precision="month"), side("observation", D2), False),
])
def test_same_between_observations_needs_one_event_day(new, old, ok):
    d = decide(new, old, ans("same"))
    assert (d.final, d.guard) == (("same", None) if ok else ("possibly_same", "same_observation"))


@pytest.mark.parametrize("kinds", [("state", "state"), ("rule", "rule"), ("observation", "state"),
                                   ("unknown", "observation"), ("plan", "plan")])
def test_same_for_other_kinds_on_different_days(kinds):
    assert decide(side(kinds[0], D2), side(kinds[1], D1), ans("same")).final == "same"


# ── replay ──
def _row(new, old, a):
    return ({"new": new.to_json(), "old": old.to_json()},
            {"relation": a.relation, "change": a.change, "same_attribute": a.same_attribute, "correction": a.correction})


def test_replay_matches_decide_under_both_rules():
    new, old, a = side("plan"), side("state", D1), ans("replaces", p=0.9)
    inputs, probs = _row(new, old, a)
    assert replay(inputs, probs) == decide(new, old, a) == r.Decision("replaces", None, "replaces")
    m = replay(inputs, probs, Thresholds(rule="matrix"))
    assert (m.final, m.guard) == ("possibly_replaces", "matrix")


def test_replay_ignores_kind_probs_in_old_rows():
    new, old, a = side("state"), side("state", D1), ans("replaces")
    inputs, probs = _row(new, old, a)
    inputs["new"]["kind_probs"] = {"state": 0.9, "plan": 0.1, "observation": 0.0, "rule": 0.0}
    inputs["new_kind_probs"] = inputs["new"]["kind_probs"]
    assert replay(inputs, probs).final == "replaces"


def test_final_labels():
    assert set(r.POSSIBLY.values()) <= set(r.FINAL)
    assert "unrelated" in r.FINAL and "pending" in r.FINAL
