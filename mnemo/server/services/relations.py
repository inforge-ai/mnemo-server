"""Relation decision (docs/phase2-design.md §3; docs/mnemo-v2-phase2-close-spec.md).

Pure functions, no I/O. `decide()` depends only on what is stored in a
relation_decisions row (inputs + probabilities), so any decision can be
replayed at other thresholds or under the other rule (`replay`).

Two rules (Thresholds.rule):
- "matrix" (the default and the deployed rule): the as-built kind matrix and
  guards. The Phase 2 close applied branch A on the population-weighted P_raw
  (Tom, 2026-12-16).
- "simple" (selectable): the model's raw choice at its probability threshold,
  the date-order guard for `replaces`, and the single-event rule for `same`
  between two observations. Kind is otherwise a stored label only.

Under both rules a blocked `same`, `replaces` or `conflict` is never recorded
as `unrelated`: it becomes `possibly_same`, `possibly_replaces` or
`possibly_conflict` (close spec, decision 3).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime

KINDS = ("state", "plan", "observation", "rule")
RELATIONS = ("same", "replaces", "refines", "conflict", "unrelated")
POSSIBLY = {"same": "possibly_same", "replaces": "possibly_replaces", "conflict": "possibly_conflict"}
FINAL = RELATIONS + tuple(POSSIBLY.values()) + ("review", "pending")
RULES = ("simple", "matrix")

DAGGER, DDAGGER, SECTION = "dagger", "ddagger", "section"
# state <-> observation (Tom, 2026-11-24): the change question (‡) AND the
# same_attribute part of † must both pass; origin is not part of this condition.
DDAGGER_ATTR = "ddagger_attr"

# (new kind, old kind) -> {relation: extra condition or None}. `same` is added
# by `cell()` where the kinds are equal and known. Spec matrix, phase2-spec.md.
# Used by the "matrix" rule only.
MATRIX: dict[tuple[str, str], dict[str, str | None]] = {
    ("state", "state"):             {"replaces": DAGGER, "refines": None, "conflict": None},
    ("state", "plan"):              {"replaces": DDAGGER, "refines": None},
    ("state", "observation"):       {"replaces": DDAGGER_ATTR, "refines": None, "conflict": None},
    ("state", "rule"):              {"refines": None, "conflict": None},
    ("plan", "state"):              {"refines": None},
    ("plan", "plan"):               {"replaces": DAGGER, "refines": None},
    ("plan", "observation"):        {"refines": None},
    ("plan", "rule"):               {"refines": None},
    ("observation", "state"):       {"replaces": DDAGGER_ATTR, "refines": None, "conflict": None},
    ("observation", "plan"):        {"replaces": DDAGGER, "refines": None},
    ("observation", "observation"): {"replaces": SECTION, "refines": None, "conflict": None},
    ("observation", "rule"):        {"refines": None, "conflict": None},
    ("rule", "state"):              {"refines": None},
    ("rule", "plan"):               {"refines": None},
    ("rule", "observation"):        {"refines": None},
    ("rule", "rule"):               {"replaces": DAGGER, "refines": None, "conflict": None},
}
UNKNOWN_CELL: dict[str, str | None] = {"refines": None}


@dataclass
class Side:
    kind: str = "unknown"
    valid_from: datetime | None = None
    precision: str = "unknown"            # day | month | year | unknown
    basis: str | None = None              # event | stated
    origin_class: str = "unspecified"
    time_unresolved: bool = False

    def to_json(self) -> dict:
        d = asdict(self)
        d["valid_from"] = self.valid_from.isoformat() if self.valid_from else None
        return d

    @classmethod
    def from_json(cls, d: dict) -> "Side":
        """Unknown keys (e.g. kind_probs in rows written before the close) are ignored."""
        d = dict(d)
        if d.get("valid_from"):
            d["valid_from"] = datetime.fromisoformat(d["valid_from"])
        return cls(**{k: d.get(k, getattr(cls(), k)) for k in cls.__dataclass_fields__})


@dataclass
class Answers:
    relation: dict[str, float]            # probabilities over RELATIONS
    change: float = 0.0                   # ‡
    same_attribute: float = 0.0           # †
    correction: float = 0.0               # §

    @property
    def raw(self) -> str:
        return max(RELATIONS, key=lambda r: self.relation.get(r, 0.0))

    def p(self, rel: str) -> float:
        return float(self.relation.get(rel, 0.0))


@dataclass
class Thresholds:
    same: float = 0.85
    replaces: float = 0.80
    conflict: float = 0.60
    refines: float = 0.50
    change: float = 0.50
    same_attribute: float = 0.50
    correction: float = 0.50
    kind: float = 0.60   # Tom, 2026-11-24
    rule: str = "matrix"   # one of RULES; matrix deployed (branch A, weighted P_raw), simple selectable

    def for_relation(self, rel: str) -> float:
        return getattr(self, rel)


@dataclass
class Decision:
    final: str
    guard: str | None
    raw: str
    notes: list[str] = field(default_factory=list)


def cell(new_kind: str, old_kind: str) -> dict[str, str | None]:
    if new_kind not in KINDS or old_kind not in KINDS:
        return dict(UNKNOWN_CELL)
    allowed = dict(MATRIX[(new_kind, old_kind)])
    if new_kind == old_kind:
        allowed["same"] = None
    return allowed


def origin_compatible(a: Side, b: Side) -> bool:
    """'unspecified' is a wildcard (G1 change 1)."""
    return "unspecified" in (a.origin_class, b.origin_class) or a.origin_class == b.origin_class


_ORDER = {"day": 0, "month": 1, "year": 2}


def _coarser(p1: str, p2: str) -> str:
    p1, p2 = (p if p in _ORDER else "year" for p in (p1, p2))   # unknown compares as year
    return p1 if _ORDER[p1] >= _ORDER[p2] else p2


def _trunc(d: datetime, precision: str) -> tuple:
    if precision == "day":
        return (d.year, d.month, d.day)
    if precision == "month":
        return (d.year, d.month)
    return (d.year,)


def earlier_at_coarser(new: Side, old: Side) -> bool:
    """New valid_from earlier than old's, compared at the coarser precision.
    False when either side has no date (cannot be ordered)."""
    if new.valid_from is None or old.valid_from is None:
        return False
    p = _coarser(new.precision, old.precision)
    return _trunc(new.valid_from, p) < _trunc(old.valid_from, p)


def _dated(s: Side) -> bool:
    return s.valid_from is not None and s.precision in ("day", "month")


def _same_day(a: Side, b: Side) -> bool:
    return a.valid_from is not None and b.valid_from is not None and a.valid_from.date() == b.valid_from.date()


def single_event(new: Side, old: Side) -> bool:
    """Two observations are `same` only if they describe one event: both dated
    to the day from the event itself, on the same day. Other kinds pass."""
    if not (new.kind == "observation" and old.kind == "observation"):
        return True
    return (new.precision == "day" and old.precision == "day" and new.basis == "event"
            and old.basis == "event" and _same_day(new, old))


def blocked(ans: Answers, th: Thresholds, raw: str, guard: str) -> Decision:
    """A raw choice that did not pass. same / replaces / conflict become
    possibly_*; a blocked refines becomes unrelated."""
    if raw in POSSIBLY:
        return Decision(POSSIBLY[raw], guard, raw)
    return Decision("refines" if ans.p("refines") >= th.refines else "unrelated", guard, raw)


# ── the simple rule (selectable; close spec branch B) ────────────────────────

def decide_simple(new: Side, old: Side, ans: Answers, th: Thresholds) -> Decision:
    raw = ans.raw
    if raw == "unrelated":
        return Decision("unrelated", None, raw)
    if ans.p(raw) < th.for_relation(raw):
        return blocked(ans, th, raw, "threshold")
    if raw == "same" and not single_event(new, old):
        return blocked(ans, th, raw, "same_observation")
    if raw == "replaces" and earlier_at_coarser(new, old):
        return blocked(ans, th, raw, "date_order")
    return Decision(raw, None, raw)


# ── the as-built matrix rule (default; deployed) ────────────────────────────

def _cell_guard(raw: str, cond: str | None, new_kind: str, old_kind: str, new: Side, old: Side,
                ans: Answers, th: Thresholds) -> str | None:
    """The guard that fails for `raw` in the cell (new_kind, old_kind), or None.
    `raw` is already known to be allowed in the cell."""
    if cond == DAGGER and not (ans.same_attribute >= th.same_attribute and origin_compatible(new, old)):
        return "dagger"
    if cond == DDAGGER and ans.change < th.change:
        return "ddagger"
    if cond == DDAGGER_ATTR and not (ans.change >= th.change and ans.same_attribute >= th.same_attribute):
        return "ddagger_attr"
    if cond == SECTION and not (new.precision == "day" and old.precision == "day"
                                and new.basis == "event" and old.basis == "event"
                                and _same_day(new, old) and ans.correction >= th.correction):
        return "section"
    if raw == "same" and not single_event(new, old):
        return "same_observation"   # two observations: same only for one event
    return None


def _global_guards(raw: str, new: Side, old: Side, conflict_allowed: bool) -> Decision | None:
    if raw != "replaces":
        return None
    if not origin_compatible(new, old):              # both specified and different
        return Decision("conflict" if conflict_allowed else "review", "origin_differs", raw)
    if not (_dated(new) and _dated(old)):
        return Decision("review", "precision", raw)
    if new.time_unresolved or old.time_unresolved:
        return Decision("review", "time_unresolved", raw)
    if earlier_at_coarser(new, old):
        return Decision("review", "date_order", raw)
    return None


def decide_matrix(new: Side, old: Side, ans: Answers, th: Thresholds) -> Decision:
    raw = ans.raw
    if raw == "unrelated":
        return Decision("unrelated", None, raw)
    allowed = cell(new.kind, old.kind)
    if raw not in allowed:
        return blocked(ans, th, raw, "matrix")
    guard = _cell_guard(raw, allowed[raw], new.kind, old.kind, new, old, ans, th)
    if guard:
        return blocked(ans, th, raw, guard)
    if ans.p(raw) < th.for_relation(raw):
        return blocked(ans, th, raw, "threshold")
    return _global_guards(raw, new, old, "conflict" in allowed) or Decision(raw, None, raw)


def decide(new: Side, old: Side, ans: Answers, th: Thresholds | None = None) -> Decision:
    th = th or Thresholds()
    if th.rule == "matrix":
        return decide_matrix(new, old, ans, th)
    if th.rule != "simple":
        raise ValueError(f"unknown decision rule {th.rule!r}")
    return decide_simple(new, old, ans, th)


def _replay_kind(side: Side, top: str | None, p: float | None, th: Thresholds) -> Side:
    """Re-apply the kind threshold when the row recorded the model's top kind."""
    if top in KINDS and p is not None:
        side.kind = top if p >= th.kind else "unknown"
    return side


def replay(inputs: dict, probabilities: dict, th: Thresholds | None = None) -> Decision:
    """Re-run decide() from a stored relation_decisions row, at any thresholds
    (the kind threshold too, where the row recorded each side's top kind) and
    under either rule."""
    th = th or Thresholds()
    ans = Answers(relation=probabilities["relation"], change=probabilities.get("change", 0.0),
                  same_attribute=probabilities.get("same_attribute", 0.0),
                  correction=probabilities.get("correction", 0.0))
    new = _replay_kind(Side.from_json(inputs["new"]), inputs.get("new_kind_top"), inputs.get("new_kind_p"), th)
    old = Side.from_json(inputs["old"])
    if inputs.get("old_kind_lazy") or inputs.get("old_kind_stored") == "unknown":
        old = _replay_kind(old, inputs.get("old_kind_top"), inputs.get("old_kind_p"), th)
    return decide(new, old, ans, th)
