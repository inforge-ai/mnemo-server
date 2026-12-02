"""Phase 2 shadow report, stage 2: score Tom's verdicts. Offline.

    .venv/bin/python scripts/phase2/score_verdicts.py \\
        ~/mnemo-review/shadow_verdicts.csv ~/mnemo-review/shadow_decisions.jsonl > stage2.md

Inputs: the verdict CSV (pair_id, tom_verdict, note) and the ids-only decision
export of shadow_report.py --export. No network, database or model calls; the
note column is never read. Output: markdown, ids and counts only.

The sample is stratified (review_shadow_stratified.sql): every acted-on decision
but only some of the rest. Precision of same/replaces/conflict is therefore the
window's true precision; recall and "correct lost" describe the sample only.
"""
import csv
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from mnemo.server.services.relations import RELATIONS, Thresholds, replay  # noqa: E402

VERDICTS = (*RELATIONS, "skip")
FINALS = (*RELATIONS, "review")
GRID = {
    "replaces": [.50, .55, .60, .65, .70, .75, .80, .85, .90, .95],
    "same": [.50, .55, .60, .65, .70, .75, .80, .85, .90, .95],
    "conflict": [.40, .45, .50, .55, .60, .65, .70, .75, .80],
    "refines": [.30, .40, .50, .60, .70, .80],
    "kind": [.40, .50, .60, .70, .80],
}
MIN_ACTED = 30   # fewer judged decisions of a relation than this: its threshold is noise


def load(verdict_path, decisions_path):
    dec = {}
    with open(decisions_path) as f:
        for line in f:
            d = json.loads(line)
            dec[d["pair_id"]] = d
    out, info = [], Counter()
    with open(verdict_path, newline="") as f:
        for r in csv.DictReader(f):
            v = (r["tom_verdict"] or "").strip().lower()
            if not v:
                info["blank"] += 1
            elif v not in VERDICTS:
                raise SystemExit(f"pair {r['pair_id']}: verdict not one of {', '.join(VERDICTS)}")
            elif r["pair_id"] not in dec:
                raise SystemExit(f"pair {r['pair_id']}: not in the decision export")
            elif v == "skip":
                info["skip"] += 1
            else:
                out.append((dec[r["pair_id"]], v))
    return out, info


def outcome(pairs, **kw):
    """Counts at the given thresholds. `lost`: right as recorded, not right now."""
    th = Thresholds(**kw)
    o = Counter()
    for d, v in pairs:
        new = replay(d["inputs"], d["probabilities"], th).final
        if d["guard"] == "second_same" and new == "same":
            new = "refines"      # replay() cannot see the one-same-per-atom rule
        o["wrong_replaces"] += new == "replaces" and v != "replaces"
        o["wrong_same"] += new == "same" and v != "same"
        o["right"] += new == v
        o["lost"] += d["final"] == v and new != v
        o["to_review"] += new == "review" and d["final"] != "review"
    return o


def table(head, rows):
    lines = ["| " + " | ".join(map(str, head)) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(map(str, r)) + " |" for r in rows]) + "\n"


def ratio(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "none"


def report(pairs, info):
    out = [f"## Stage 2: Tom's verdicts\n\nScored {len(pairs)}; skipped {info['skip']}; blank {info['blank']}.\n"]
    for key, name, cols in (("final", "v2 final relation", FINALS), ("raw", "raw model choice", RELATIONS)):
        c = Counter((d[key], v) for d, v in pairs)
        out.append(f"### {name} (rows) against Tom's verdict (columns)\n")
        out.append(table((name, *RELATIONS), [(x, *(c[x, v] for v in RELATIONS)) for x in cols]))
        out.append(table(("relation", "precision", "recall (sample only)"), [
            (r, ratio(c[r, r], sum(c[r, v] for v in RELATIONS)), ratio(c[r, r], sum(c[x, r] for x in cols)))
            for r in RELATIONS]))
    out.append("### Threshold tradeoffs (one at a time, the others as deployed)\n")
    for name, grid in GRID.items():
        rows, loosest = [], None
        for t in grid:
            o = outcome(pairs, **{name: t})
            zero = not o["wrong_replaces"] and not o["wrong_same"]
            if zero and loosest is None:
                loosest = (t, o)
            mark = " (deployed)" if abs(t - getattr(Thresholds(), name)) < 1e-9 else ""
            rows.append((f"{t:.2f}{mark}", o["wrong_replaces"], o["wrong_same"], o["right"], o["lost"], o["to_review"]))
        out.append(f"**{name}**\n")
        out.append(table(("threshold", "wrong replaces", "wrong same", "correct", "correct lost", "moved to review"), rows))
        out.append(f"Loosest with zero wrong replaces and zero wrong same: {loosest[0]:.2f}, correct lost {loosest[1]['lost']}.\n"
                   if loosest else "No value reaches zero wrong replaces and zero wrong same.\n")
    out.append("### Errors\n")
    err = [(d, v) for d, v in pairs if d["final"] != v]
    side = lambda d, k: f"{d['inputs']['new'][k]}/{d['inputs']['old'][k]}"
    cause = lambda d, v: ("model" if d["raw"] != v else "matrix cell" if d["guard"] == "matrix" else f"guard {d['guard']}")
    out.append(table(("cause", "n"), Counter(cause(d, v) for d, v in err).most_common()))
    out.append(table(("pair_id", "final", "raw", "tom", "cause", "guard", "kinds", "origins", "precisions", "p(raw)"), [
        (d["pair_id"], d["final"], d["raw"], v, cause(d, v), d["guard"] or "-", side(d, "kind"), side(d, "origin_class"),
         side(d, "precision"), f"{d['probabilities']['relation'].get(d['raw'], 0):.2f}")
        for d, v in sorted(err, key=lambda x: (x[0]["final"], x[1], x[0]["pair_id"]))]))
    out.append("### Sample size\n")
    n = Counter(d["final"] for d, _ in pairs)
    for r in ("replaces", "same", "conflict"):
        out.append(f"- `{r}`: {n[r]} judged decisions." + (f" Fewer than {MIN_ACTED}: a threshold tuned on these is noise."
                                                           if n[r] < MIN_ACTED else "") + "\n")
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(report(*load(sys.argv[1], sys.argv[2])))
