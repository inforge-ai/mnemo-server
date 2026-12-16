"""Phase 2 shadow report, stage 1: every table, as markdown on stdout.

    .venv/bin/python scripts/phase2/shadow_report.py \\
        --database-url postgresql://mnemo_migrator@localhost:5432/mnemo \\
        --log-extract ~/mnemo-review/shadow_log_extract.jsonl > /path/tables.md

READ ONLY: the session is default_transaction_read_only and everything runs in
one REPEATABLE READ READ ONLY transaction. No model calls, no network but the
database. Prints counts, rates and ids; never selects any text column.
Rows are limited to [SINCE, CUT); atom status is the status when it is run.
"""
import argparse
import asyncio
import json
import os
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime

import asyncpg

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from mnemo.server.services.relations import FINAL, KINDS, RELATIONS, Thresholds, cell, replay  # noqa: E402

SINCE = datetime.fromisoformat("2026-11-25T12:03:00+00:00")
CUT = datetime.fromisoformat("2026-12-02T14:45:00+00:00")   # first report; --cut overrides
WEEK1 = datetime.fromisoformat("2026-12-02T14:45:00+00:00")  # end of the first report's window
FINALS = ("same", "replaces", "refines", "conflict", "unrelated", "review", "pending")
WRONG = ("b5cec0b3-010b-4a35-bed8-ce4f8bf3595a", "d8589da9", "823680ee")  # Tom's two confirmed-wrong pairs
TH = Thresholds()


def j(v):
    return json.loads(v) if isinstance(v, str) else (v or {})


def h(t):
    print(f"\n### {t}\n")


def table(head, rows):
    print("| " + " | ".join(map(str, head)) + " |\n|" + "---|" * len(head))
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, round(p * (len(xs) - 1)))] if xs else None


def stats(xs):
    xs = [x for x in xs if x is not None]
    return (len(xs), q(xs, .5), q(xs, .95), max(xs)) if xs else (0, "-", "-", "-")


async def main(a):
    global CUT
    if a.cut:
        CUT = datetime.fromisoformat(a.cut)
    conn = await asyncpg.connect(a.database_url, server_settings={"default_transaction_read_only": "on"})
    tx = conn.transaction(isolation="repeatable_read", readonly=True)
    await tx.start()
    f, fv = conn.fetch, conn.fetchval
    W = "created_at >= $1 AND created_at < $2"
    ext = [json.loads(x) for x in open(os.path.expanduser(a.log_extract))]
    # the extract may cover the whole container log: keep timed events inside the window
    ext = [e for e in ext if "timestamp" not in e or SINCE <= datetime.fromisoformat(e["timestamp"]) < CUT]
    stores = [e for e in ext if e["event"] == "store_complete"]
    checks = [e for e in ext if e["event"] == "lifecycle_check"]
    agents = {r["id"]: r["name"] for r in await f("SELECT id, name FROM agents")}
    allrows = await f(f"""
        SELECT d.*, n.confidence_alpha IS NOT NULL AS has_new FROM relation_decisions d
        LEFT JOIN atoms n ON n.id = d.new_atom_id WHERE d.{W.replace(' AND ', ' AND d.')} ORDER BY d.created_at, d.id""",
                      SINCE, CUT)
    D = []
    for r in allrows:
        d = dict(r)
        d["inputs"], d["probabilities"] = j(r["inputs"]), j(r["probabilities"])
        d["agent"] = agents.get(r["agent_id"], "?")
        D.append(d)
    live = [d for d in D if d["decided_by"] == "relation_v2"]
    back = [d for d in D if d["decided_by"] == "relation_v2_backfill"]
    kp = lambda d: (d["inputs"]["new"]["kind"], d["inputs"]["old"]["kind"])
    op = lambda d: (d["inputs"]["new"]["origin_class"], d["inputs"]["old"]["origin_class"])
    pp = lambda d: (d["inputs"]["new"]["precision"], d["inputs"]["old"]["precision"])
    pwin = lambda d: d["probabilities"]["relation"].get(d["raw_choice"], 0.0)
    print(f"Window {SINCE:%Y-%m-%d %H:%M} to cut-off {CUT:%Y-%m-%d %H:%M} UTC.")

    h("1. Invariants")
    e_v2 = await fv(f"SELECT count(*) FROM edges WHERE decided_by IN ('relation_v2','relation_v2_backfill') AND {W}", SINCE, CUT)
    e_ag = await fv(f"SELECT count(*) FROM edges WHERE decided_by='agent' AND {W}", SINCE, CUT)
    st = {r["status"]: r["n"] for r in await f("SELECT status, count(*) n FROM atoms GROUP BY 1")}
    base = await f("SELECT a.status, count(*) n FROM repair_kind_2026_12 r JOIN atoms a ON a.id=r.atom_id GROUP BY 1")
    newst = await f(f"SELECT status, count(*) n FROM atoms WHERE {W} GROUP BY 1", SINCE, CUT)
    npairs = len({(d["new_atom_id"], d["old_atom_id"]) for d in live if d["new_atom_id"]})
    table(("check", "value"), [
        ("schema", await fv("SELECT max(version) FROM schema_migrations WHERE version LIKE '011%' OR version LIKE '012%'")),
        ("decision rows live / backfill", f"{len(live)} / {len(back)}"),
        ("first / last live row", f"{live[0]['created_at']:%F %T} / {live[-1]['created_at']:%F %T}"),
        ("days between them", round((live[-1]["created_at"] - live[0]["created_at"]).total_seconds() / 86400, 2)),
        ("days from shadow-on to cut-off", round((CUT - SINCE).total_seconds() / 86400, 2)),
        ("distinct (new, old) pairs, both atoms stored", npairs),
        ("live rows with new atom NULL (legacy 0.97 dedup merged it)", sum(d["new_atom_id"] is None for d in live)),
        ("rows with mode <> shadow", sum(d["mode"] != "shadow" for d in D)),
        ("v2 / v2_backfill edges", e_v2), ("agent edges", e_ag),
        ("rows with edge_id set", sum(d["edge_id"] is not None for d in D)),
        ("conflicts rows (all time)", await fv("SELECT count(*) FROM conflicts")),
        ("atoms by status now", st),
        ("8.3 plan atoms (active 2026-11-25) by status now", {r["status"]: r["n"] for r in base}),
        ("atoms created in the window by status now", {r["status"]: r["n"] for r in newst}),
        ("relation_mode in store_complete logs", dict(Counter(s["relation_mode"] for s in stores))),
        ("outbound HTTP", {f"{e['host']} {e['status']}": e["n"] for e in ext if e["event"] == "http_count"}),
    ])

    h("2. Volume and coverage")
    jobs = await f(f"SELECT agent_id, created_at::date d, status, created_at, completed_at FROM store_jobs WHERE {W}", SINCE, CUT)
    atoms = await f(f"""SELECT a.id, a.agent_id, a.created_at, a.created_at::date d, a.kind, a.kind_p, a.verification, a.confidence_alpha ca,
        a.confidence_beta cb, COALESCE(s.origin_class,'unspecified') origin, a.date_precision
        FROM atoms a LEFT JOIN sources s ON s.id=a.source_id WHERE a.{W.replace(' AND ', ' AND a.')}""", SINCE, CUT)
    asked = defaultdict(int)
    for d in live:
        if d["new_atom_id"]:
            asked[d["new_atom_id"]] += 1
    keys = sorted({(r["d"], r["agent_id"]) for r in atoms} | {(r["d"], r["agent_id"]) for r in jobs}, key=lambda k: (k[0], agents.get(k[1], "?")))
    table(("day", "agent", "stores", "atoms", "atoms with a relation check"), [
        (d, agents.get(g, "?"), sum(r["d"] == d and r["agent_id"] == g for r in jobs),
         sum(r["d"] == d and r["agent_id"] == g for r in atoms),
         sum(r["d"] == d and r["agent_id"] == g and r["id"] in asked for r in atoms)) for d, g in keys])
    print()
    retried = [d for d in live if d["inputs"].get("retried")]
    pend = [(d["decided_at"] - d["created_at"]).total_seconds() for d in retried if d["decided_at"]]
    table(("measure", "value"), [
        ("stores / atoms / atoms checked", f"{len(jobs)} / {len(atoms)} / {len(asked)}"),
        ("candidates per checked atom", dict(Counter(asked.values()))),
        ("atoms with no candidates row", len(atoms) - len(asked)),
        ("decided / pending now", f"{sum(d['final_relation'] != 'pending' for d in live)} / {sum(d['final_relation'] == 'pending' for d in live)}"),
        ("went pending, then decided by the worker", len(retried)),
        ("pending drain seconds n/p50/p95/max", stats(pend)),
        ("model", dict(Counter(d["model"] for d in live))),
        ("attempts", dict(Counter(d["attempts"] for d in live))),
        ("stores with budget exhausted", f"{sum(bool(s['relation_budget_exhausted']) for s in stores)} of {len(stores)} logged stores"),
        ("logged stores / store_jobs", f"{len(stores)} / {len(jobs)}"),
    ])

    h("3a. Raw choice (rows) against final relation (columns)")
    c = Counter((d["raw_choice"], d["final_relation"]) for d in live)
    table(("raw", *FINALS, "total"), [(r, *(c[r, x] for x in FINALS), sum(c[r, x] for x in FINALS)) for r in RELATIONS])
    h("3b. Guards")
    g = Counter((d["guard_fired"] or "none", d["raw_choice"], d["final_relation"]) for d in live)
    table(("guard", "raw", "final", "n"), [(*k, n) for k, n in g.most_common()])
    print()
    gs = sorted({k[0] for k in g} - {"none"})
    table(("guard", "replaces blocked", "same blocked", "conflict blocked", "refines blocked"), [
        (x, *(sum(n for k, n in g.items() if k[0] == x and k[1] == rel and k[2] != rel)
              for rel in ("replaces", "same", "conflict", "refines"))) for x in gs])
    h("3c. Kind pair (new, old) by final relation")
    c = Counter((kp(d), d["final_relation"]) for d in live)
    na = Counter(kp(d) for d in live if d["raw_choice"] != "unrelated" and d["raw_choice"] not in cell(*kp(d)))
    nar = Counter((kp(d), d["raw_choice"]) for d in live if d["raw_choice"] != "unrelated" and d["raw_choice"] not in cell(*kp(d)))
    kps = sorted({kp(d) for d in live})
    table(("new", "old", *FINALS, "asked for what the cell forbids"), [
        (*k, *(c[k, x] for x in FINALS), f"{na[k]} " + str({r: n for (kk, r), n in nar.items() if kk == k} or "")) for k in kps])
    h("3d. Winning probability by raw choice, deciles")
    c = Counter((d["raw_choice"], min(9, int(pwin(d) * 10))) for d in live)
    table(("raw", *(f"{i/10:.1f}" for i in range(10))), [(r, *(c[r, i] for i in range(10))) for r in RELATIONS])
    print()
    table(("raw", "threshold", "within 0.05 below", "within 0.05 at/above"), [
        (r, TH.for_relation(r), sum(TH.for_relation(r) - .05 <= pwin(d) < TH.for_relation(r) for d in live if d["raw_choice"] == r),
         sum(TH.for_relation(r) <= pwin(d) <= TH.for_relation(r) + .05 for d in live if d["raw_choice"] == r))
        for r in ("replaces", "same", "conflict", "refines")])
    h("3e. Hypothetical impact in enforce mode (stored decisions, no knock-on effects)")
    act = {r["agent_id"]: r["n"] for r in await f("SELECT agent_id, count(*) n FROM atoms WHERE status='active' AND created_at < $1 GROUP BY 1", CUT)}
    rows = []
    for gid in sorted({d["agent_id"] for d in live}, key=str):
        L = [d for d in live if d["agent_id"] == gid]
        sup = {d["old_atom_id"] for d in L if d["final_relation"] == "replaces"}
        mer = {d["new_atom_id"] for d in L if d["final_relation"] == "same" and d["new_atom_id"]}
        dd = sum(d["final_relation"] == "same" and d["new_atom_id"] is None for d in L)
        rows.append((agents.get(gid), len(sup), len(mer), dd, act.get(gid, 0), pct(len(sup | mer), act.get(gid, 0))))
    table(("agent", "superseded", "merged", "`same` rows legacy dedup had already merged", "active atoms", "hidden share"), rows)
    cf = [d for d in live if d["final_relation"] == "conflict"]
    cs = {frozenset((d["new_atom_id"], d["old_atom_id"])) for d in cf}
    ca = Counter(x for s in cs for x in s)
    print(f"\nConflicts that would have opened: {len(cs)}; atoms in more than one: {sum(n > 1 for n in ca.values())}.")
    h("3f. Dates")
    tu = [d for d in live if d["inputs"]["new"]["time_unresolved"] or d["inputs"]["old"]["time_unresolved"]]
    table(("measure", "value"), [
        ("review from precision / date_order / time_unresolved", " / ".join(str(sum(d["guard_fired"] == x for d in live)) for x in ("precision", "date_order", "time_unresolved"))),
        ("pairs with a time_unresolved side", len(tu)),
        ("their finals", dict(Counter(d["final_relation"] for d in tu))),
        ("precision pairs (new/old)", {"/".join(k): n for k, n in Counter(map(pp, live)).most_common()}),
        ("precision pairs where raw = replaces", {"/".join(k): n for k, n in Counter(pp(d) for d in live if d["raw_choice"] == "replaces").most_common()}),
    ])

    h("4. Agreement with the legacy detector")
    led = await f(f"SELECT source_id, target_id, edge_type FROM edges WHERE edge_type IN ('supersedes','tension_with','narrows') AND (decided_by IS NULL OR decided_by='legacy_lifecycle') AND {W}", SINCE, CUT)
    eb = {(r["source_id"], r["target_id"]): r["edge_type"] for r in led}
    lg = {}
    for e in checks:
        if not e.get("dlq"):
            lg[e["new_atom_id"], e["candidate_atom_id"]] = e["edge_type"] or "none"
    lp = {(str(d["new_atom_id"]), str(d["old_atom_id"])): d for d in live if d["new_atom_id"] and d["final_relation"] != "pending"}
    both = {k: (lg[k], lp[k]) for k in sorted(lg.keys() & lp.keys())}
    table(("measure", "value"), [
        ("legacy edges in the window", dict(Counter(eb.values()))),
        ("legacy edges whose pair is in the logged checks with the same type", sum(lg.get((str(a_), str(b_))) == t for (a_, b_), t in eb.items())),
        ("legacy checks logged (pairs)", len(lg)), ("v2 decided pairs", len(lp)), ("both", len(both)),
        ("v2 only / legacy only", f"{len(lp.keys() - lg.keys())} / {len(lg.keys() - lp.keys())}"),
        ("legacy-only pairs by legacy type", dict(Counter(lg[k] for k in sorted(lg.keys() - lp.keys())))),
        ("v2-only pairs by final", dict(Counter(lp[k]["final_relation"] for k in sorted(lp.keys() - lg.keys())))),
    ])
    print()
    LT = ("supersedes", "tension_with", "narrows", "none")
    c = Counter((l, d["final_relation"]) for l, d in both.values())
    table(("legacy \\ v2", *FINALS, "total"), [(l, *(c[l, x] for x in FINALS), sum(c[l, x] for x in FINALS)) for l in LT])
    print()
    c = Counter((l, d["raw_choice"]) for l, d in both.values())
    table(("legacy \\ v2 RAW", *RELATIONS), [(l, *(c[l, x] for x in RELATIONS)) for l in LT])
    print()
    MAP = {"supersedes": {"replaces"}, "tension_with": {"conflict"}, "narrows": {"refines"}, "none": {"unrelated"}}
    hide = lambda d: d["final_relation"] in ("replaces", "same")
    A = [d for l, d in both.values() if l == "supersedes" and not hide(d)]
    B = [d for l, d in both.values() if l != "supersedes" and hide(d)]
    table(("disagreement", "n", "share of pairs both decided"), [
        ("legacy `supersedes`, v2 would not hide", len(A), pct(len(A), len(both))),
        ("v2 would hide (replaces/same), legacy not `supersedes`", len(B), pct(len(B), len(both))),
        ("v2 would hide, pair never checked by legacy", sum(hide(lp[k]) for k in sorted(lp.keys() - lg.keys())), "n/a")])
    print("\nFirst row, by v2 guard:", dict(Counter(f"{d['raw_choice']}/{d['guard_fired'] or 'none'}" for d in A)))
    for name, key in (("agent", lambda d: d["agent"]), ("kind pair (new/old)", lambda d: "/".join(kp(d))), ("origin pair (new/old)", lambda d: "/".join(op(d)))):
        n, ok, x, y = Counter(), Counter(), Counter(), Counter()
        for l, d in both.values():
            k = key(d)
            n[k] += 1
            ok[k] += d["final_relation"] in MAP[l]
            x[k] += l == "supersedes" and not hide(d)
            y[k] += l != "supersedes" and hide(d)
        print()
        table((name, "pairs", "same category", "share", "legacy hides only", "v2 hides only"), [(k, m, ok[k], pct(ok[k], m), x[k], y[k]) for k, m in n.most_common()])
    tot = sum(d["final_relation"] in MAP[l] for l, d in both.values())
    rel = [(l, d) for l, d in both.values() if l != "none" or d["final_relation"] != "unrelated"]
    print(f"\nOverall same category: {tot} of {len(both)} ({pct(tot, len(both))}). Where at least one side found a relation: "
          f"{sum(d['final_relation'] in MAP[l] for l, d in rel)} of {len(rel)} ({pct(sum(d['final_relation'] in MAP[l] for l, d in rel), len(rel))}).")

    if CUT > WEEK1:
        h("4b. First week against the later period")
        def period(lo, hi):
            L = [d for d in live if lo <= d["created_at"] < hi]
            B = [(l, d) for l, d in both.values() if lo <= d["created_at"] < hi]
            S = [s for s in stores if lo <= datetime.fromisoformat(s["timestamp"]) < hi]
            rc = lambda r: sum(d["raw_choice"] == r for d in L)
            fc = lambda r: sum(d["final_relation"] == r for d in L)
            blocked = lambda r: pct(sum(d["final_relation"] != r for d in L if d["raw_choice"] == r), rc(r))
            ok = sum(d["final_relation"] in MAP[l] for l, d in B)
            mix = Counter(d["agent"] for d in L)
            return [
                sum(lo <= r["created_at"] < hi for r in jobs), sum(lo <= r["created_at"] < hi for r in atoms), len(L),
                f"{rc('replaces')} / {fc('replaces')}", blocked("replaces"),
                f"{rc('same')} / {fc('same')}", blocked("same"),
                f"{rc('conflict')} / {fc('conflict')}", blocked("conflict"),
                f"{sum(bool(d['inputs'].get('retried')) for d in L)} ({pct(sum(bool(d['inputs'].get('retried')) for d in L), len(L))})",
                f"{ok} of {len(B)} ({pct(ok, len(B))})",
                ", ".join(f"{k} {pct(n, len(L))}" for k, n in mix.most_common()),
                f"{sum(bool(s['relation_budget_exhausted']) for s in S)} of {len(S)}"]
        cols = [period(SINCE, WEEK1), period(WEEK1, CUT), period(SINCE, CUT)]
        names = ("stores (store_jobs)", "atoms created", "decision rows", "raw / final replaces", "raw replaces blocked",
                 "raw / final same", "raw same blocked", "raw / final conflict", "raw conflict blocked",
                 "rows that went pending", "same category as legacy", "agent mix of decision rows", "stores with budget exhausted (logged)")
        table(("measure", f"week 1 (to {WEEK1:%m-%d %H:%M})", f"later (to {CUT:%m-%d %H:%M})", "total"),
              [(n, *(c[i] for c in cols)) for i, n in enumerate(names)])
        h("4c. Agent coverage per week (stores / atoms)")
        from datetime import timedelta
        wk = []
        lo = SINCE
        while lo < CUT:
            wk.append((lo, min(CUT, lo + timedelta(days=7))))
            lo += timedelta(days=7)
        rows = []
        for gid, nm in sorted(agents.items(), key=lambda x: x[1]):
            cells = [f"{sum(r['agent_id'] == gid and a_ <= r['created_at'] < b_ for r in jobs)} / "
                     f"{sum(r['agent_id'] == gid and a_ <= r['created_at'] < b_ for r in atoms)}" for a_, b_ in wk]
            rows.append((nm, *cells))
        table(("agent", *(f"{a_:%m-%d} to {b_:%m-%d}" for a_, b_ in wk)), rows)
        last = await f("SELECT agent_id, max(created_at) t FROM store_jobs WHERE created_at < $1 GROUP BY 1", CUT)
        print("\nLast store before the cut-off, per agent:", {agents.get(r["agent_id"], "?"): f"{r['t']:%F}" for r in sorted(last, key=lambda r: r["t"])})

    h("5. The 15 Phase 1 pairs (stored rows of 2026-11-25)")
    table(("decision id", "legacy edge id", "legacy", "new atom", "old atom", "kinds", "raw", "final", "guard", "relation probabilities", "change / same_attr"), [
        (d["id"], d["inputs"]["legacy_edge_id"], d["inputs"]["legacy_edge_type"], str(d["new_atom_id"])[:8], str(d["old_atom_id"])[:8],
         "/".join(kp(d)), d["raw_choice"], d["final_relation"], d["guard_fired"] or "-",
         " ".join(f"{k[:4]} {v:.2f}" for k, v in d["probabilities"]["relation"].items()),
         f"{d['probabilities']['change']:.2f} / {d['probabilities']['same_attribute']:.2f}") for d in back])
    print()
    for nm, hit in (("edge b5cec0b3", [d for d in back if d["inputs"]["legacy_edge_id"] == WRONG[0]]),
                    ("d8589da9 -> 823680ee", [d for d in back if str(d["new_atom_id"]).startswith(WRONG[1]) and str(d["old_atom_id"]).startswith(WRONG[2])])):
        print(f"- confirmed-wrong pair {nm}: rows {len(hit)}, " + ", ".join(f"final {d['final_relation']}: {'FAIL' if d['final_relation'] == 'replaces' else 'PASS'}" for d in hit))

    h("6. Kind, confidence, grounding")
    for nm, key in (("agent", lambda r: agents.get(r["agent_id"], "?")), ("origin class", lambda r: r["origin"])):
        c = Counter((key(r), r["kind"]) for r in atoms)
        ks = (*KINDS, "unknown")
        table((nm, *ks, "unknown share"), [(k, *(c[k, x] for x in ks), pct(c[k, "unknown"], sum(c[k, x] for x in ks))) for k in sorted({k for k, _ in c})])
        print()
    table(("new-atom kind_p", "n"), [(f"{i/10:.1f}", n) for i, n in sorted(Counter(min(9, int(r["kind_p"] * 10)) for r in atoms if r["kind_p"] is not None).items())])
    print()
    dets = {"ungrounded_quote", "quote_inexact", "unsupported_term", "no_subject"}
    c, fl = Counter(), Counter()
    for r in atoms:
        v = j(r["verification"])
        fs = set(v.get("flags") or [])
        fl.update(fs)
        c["model_ungrounded" in fs, bool(fs & dets)] += 1
    table(("", "deterministic flag", "no deterministic flag"), [("Jev flag", c[True, True], c[True, False]), ("no Jev flag", c[False, True], c[False, False])])
    print("\nFlags:", dict(fl))
    print("\nConfidence priors of new atoms now (alpha/beta):", {f"{k[0]:g}/{k[1]:g}": n for k, n in Counter((round(r["ca"], 2), round(r["cb"], 2)) for r in atoms).most_common(12)})
    print("\nDuplicate merges (source_merges) in the window:", await fv(f"SELECT count(*) FROM source_merges WHERE {W}", SINCE, CUT))

    h("7. Latency and cost")
    ks = ("decompose", "embed", "relations_candidates", "relations_classify", "relations_pairs", "persist")
    table(("store_complete timing, ms", "n", "p50", "p95", "max"), [(k, *stats([s["timings_ms"].get(k) for s in stores])) for k in ks]
          + [("sum of parts", *stats([sum(s["timings_ms"].get(k, 0) for k in ks) for s in stores])),
             ("relations total", *stats([sum(s["timings_ms"].get(k, 0) for k in ks if k.startswith("relations")) for s in stores]))])
    print()
    sj = await f("SELECT created_at, completed_at, atoms_created FROM store_jobs WHERE status='complete' AND created_at < $1", CUT)
    rows = []
    for nm, lo, hi in (("before shadow (2026-11-23 to 11-25 12:03), no check", datetime.fromisoformat("2026-11-23T00:00+00:00"), SINCE), ("shadow", SINCE, CUT)):
        L = [r for r in sj if lo <= r["created_at"] < hi]
        rows.append((nm, *stats([round((r["completed_at"] - r["created_at"]).total_seconds(), 2) for r in L]),
                     round(statistics.mean(r["atoms_created"] for r in L), 1) if L else "-"))
    table(("store_jobs created to completed, s", "n", "p50", "p95", "max", "mean atoms"), rows)
    cost = sum(float(d["cost"] or 0) for d in live)
    orc = sum(e["n"] for e in ext if e["event"] == "http_count" and "openrouter" in e["host"])
    print()
    table(("measure", "value"), [
        ("pair-call latency ms n/p50/p95/max", stats([d["latency_ms"] for d in live])),
        ("pair calls recorded / OpenRouter requests logged", f"{len(live)} / {orc}"),
        ("OpenRouter requests per store", round(orc / len(jobs), 1)),
        ("pair-call cost, window", f"${cost:.4f}"),
        ("pair-call cost per 1,000 stores", f"${1000 * cost / len(jobs):.2f}"),
        ("legacy Haiku calls / input / output tokens", f"{len(checks)} / {sum(e.get('haiku_input_tokens') or 0 for e in checks)} / {sum(e.get('haiku_output_tokens') or 0 for e in checks)}"),
    ])

    if a.export:
        with open(os.path.expanduser(a.export), "w") as out:
            for d in live:
                out.write(json.dumps({
                    "pair_id": str(d["id"]), "agent": d["agent"], "raw": d["raw_choice"], "final": d["final_relation"],
                    "guard": d["guard_fired"], "inputs": d["inputs"], "probabilities": d["probabilities"],
                    "legacy": lg.get((str(d["new_atom_id"]), str(d["old_atom_id"])), "not_checked")}) + "\n")

    h("8. Backfill tables")
    for t, w in (("repair_dates_2026_12", "true"), ("repair_time_2026_12", "asked_at IS NOT NULL"), ("repair_kind_2026_12", "asked_at IS NOT NULL")):
        r = await conn.fetchrow(f"SELECT count(*) n, count(applied_at) ap, count(reverted_at) rv, min(applied_at) lo, max(applied_at) hi FROM {t} WHERE {w}")
        print(f"- `{t}`: rows {r['n']}, applied {r['ap']}, reverted {r['rv']}, applied {r['lo']:%F %T} to {r['hi']:%F %T} UTC")
    print(f"- legacy `supersedes` edges re-decided: {len(back)} of {await fv('SELECT count(*) FROM edges WHERE edge_type=$1 AND decided_by=$2', 'supersedes', 'legacy_lifecycle')} tagged legacy_lifecycle")

    h("Replay (no model calls; decision rule and kind threshold; possibly_* labels)")
    R = [d for d in live if d["final_relation"] != "pending" and d["probabilities"]]
    RF = [x for x in FINAL if x != "pending"]
    rows = []
    for rule in ("matrix", "simple"):
        for k in ((.5, .6, .7) if rule == "matrix" else (.6,)):
            th = Thresholds(kind=k, rule=rule)
            o = []
            for d in R:
                f = replay(d["inputs"], d["probabilities"], th).final
                o.append("possibly_same" if f == "same" and d["guard_fired"] == "second_same" else f)
            c = Counter(o)
            rows.append((rule, k, *(c[x] for x in RF)))
    table(("rule", "kind threshold", *RF), rows)
    print("\nThe simple rule ignores kind except for the single-event rule on two observations.")

    h("Boundary pairs (Phase 3 seeds): 20 closest to a relation threshold")
    cand = sorted((abs(pwin(d) - TH.for_relation(d["raw_choice"])), str(d["id"]), d) for d in live if d["raw_choice"] in ("replaces", "same", "conflict") and d["new_atom_id"])
    table(("decision id", "kind pair", "origin pair", "raw", "final", "distance"), [(i, "/".join(kp(d)), "/".join(op(d)), d["raw_choice"], d["final_relation"], f"{x:.3f}") for x, i, d in cand[:20]])
    await tx.rollback()
    await conn.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--database-url", required=True)
    ap.add_argument("--log-extract", required=True)
    ap.add_argument("--cut", help="cut-off, ISO 8601 with offset (default: the first report's)")
    ap.add_argument("--export", help="write the decisions (ids, enums, dates, probabilities; no text) for score_verdicts.py")
    asyncio.run(main(ap.parse_args()))
