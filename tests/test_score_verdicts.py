"""scripts/phase2/score_verdicts.py on a synthetic verdict file (no network, no DB)."""

import importlib.util
import json
import pathlib

import pytest

from mnemo.server.services.relations import Answers, Side, decide

PATH = pathlib.Path(__file__).parent.parent / "scripts" / "phase2" / "score_verdicts.py"
spec = importlib.util.spec_from_file_location("score_verdicts", PATH)
sv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sv)


def decision(pid, raw, p, kind="state"):
    rest = (1 - p) / 4
    rel = {r: (p if r == raw else rest) for r in sv.RELATIONS}
    s = {"kind": kind, "valid_from": "2026-11-20T00:00:00+00:00", "precision": "day", "basis": "event",
         "origin_class": "unspecified", "time_unresolved": False}
    probs = {"relation": rel, "change": .9, "same_attribute": .9, "correction": .1}
    d = decide(Side.from_json(s), Side.from_json(s), Answers(rel, .9, .9, .1))
    return {"pair_id": pid, "agent": "a", "raw": raw, "final": d.final, "guard": d.guard, "legacy": "none",
            "inputs": {"new": s, "old": s, "new_kind_top": kind, "new_kind_p": .9}, "probabilities": probs}


def write(tmp_path, decs, verdicts):
    dp, vp = tmp_path / "d.jsonl", tmp_path / "v.csv"
    dp.write_text("".join(json.dumps(d) + "\n" for d in decs))
    vp.write_text("pair_id,tom_verdict,note\n" + "".join(f"{p},{v},SECRET NOTE\n" for p, v in verdicts))
    return vp, dp


DECS = [decision("p1", "replaces", .92), decision("p2", "replaces", .82), decision("p3", "replaces", .70),
        decision("p4", "same", .90), decision("p5", "unrelated", .95), decision("p6", "refines", .80)]


def test_tables_and_thresholds(tmp_path):
    pairs, info = sv.load(*write(tmp_path, DECS, [("p1", "replaces"), ("p2", "refines"), ("p3", "replaces"),
                                                  ("p4", "same"), ("p5", "skip"), ("p6", "")]))
    assert len(pairs) == 4 and info["skip"] == 1 and info["blank"] == 1
    assert [d["final"] for d, _ in pairs] == ["replaces", "replaces", "unrelated", "same"]
    now = sv.outcome(pairs)
    assert (now["wrong_replaces"], now["wrong_same"], now["right"], now["lost"]) == (1, 0, 2, 0)
    assert sv.outcome(pairs, replaces=.85)["wrong_replaces"] == 0
    assert sv.outcome(pairs, replaces=.95)["lost"] == 1        # p1 is dropped
    assert sv.outcome(pairs, replaces=.65)["right"] == 3       # p3 is recovered
    md = sv.report(pairs, info)
    assert "Loosest with zero wrong replaces and zero wrong same: 0.85, correct lost 0." in md
    assert "SECRET" not in md and "noise" in md and "guard threshold" in md


@pytest.mark.parametrize("verdicts", [[("p1", "maybe")], [("nope", "same")]])
def test_bad_rows_stop(tmp_path, verdicts):
    with pytest.raises(SystemExit):
        sv.load(*write(tmp_path, DECS, verdicts))
