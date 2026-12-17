> **Superseded (2026-12-16):** the Phase 2 close is in [phase2-close-report.md](phase2-close-report.md), with the re-cut tables in [phase2-shadow-report-2.md](phase2-shadow-report-2.md). This summary is the G3 stage-1 snapshot and is kept as it was.

# Phase 2 shadow: summary for G3 (stage 1)

1. **Cut-off** 2026-12-02 14:45 UTC. **Window** from 2026-11-25 12:03 UTC (7.1 days). **Pairs decided:** 1,549 distinct (1,574 rows). **Verdicts received:** 0.
2. **Safe to enforce? Not yet.** v2 would have hidden atoms in only 10 decisions (6 `replaces`, 4 `same`), and none of them has been judged yet.
3. **The two confirmed-wrong pairs:** both **PASS** (both came out `unrelated`; stored rows of 2026-11-25).
4. **Five counts:**

| measure | value |
|---|---|
| wrong `replaces` | unknown until your verdicts (out of 6) |
| wrong `same` | unknown until your verdicts (out of 4; 1 cannot be reviewed) |
| `review` share | 0 of 1,574 |
| pending share | 0 now; 1 row was ever pending and drained in 178 s |
| same category as legacy | 1,089 of 1,437 (75.8%); 167 of 515 (32.4%) where either side found a relation |

5. **v2 against legacy, on the 1,437 pairs both decided.**
   - Legacy wrote `supersedes` on 112 pairs. v2 would hide an atom on 7 of them and not on the other 105 (7.3% of pairs).
   - v2 would hide an atom on 2 pairs where legacy did not write `supersedes`.
   - Of the 105: the model itself saw no replacement in 56 (28 `refines`, 28 `unrelated`); in the other 49 it chose `replaces` (40) or `same` (9), and a guard or threshold stopped it.
   - Legacy edges hide nothing today, because `MNEMO_RECALL_HIDE_SUPERSEDED=false`.
6. **Cost:** $1.42 per 1,000 stores for pair calls; per-atom calls are not recorded, so the total is higher. **Latency:** the relation step adds 1.7 s at p50 and 2.6 s at p95.
7. **What you need to decide:**
   1. Your verdicts on 68 pairs: `scripts/phase2/review_shadow_stratified.sql`. It is blind: neither v2's answer nor legacy's is shown.
   2. What should happen to a blocked `replaces`? 75 of 81 raw `replaces` ended as `unrelated`, which in enforce mode leaves no link and no review item.
   3. Whether to apply migration 012 and backfill 8.3b. Without them, the marginal variant cannot be replayed.
   4. After stage 2: thresholds and matrix, or more shadow time.
8. **What the shadow data cannot tell us:**
   - Whether the date and origin guards work. No `replaces` reached one that fired, and no pair had two different specified origins.
   - Much about agents other than Clio: 88% of the new atoms are Clio's. Tapio, Illmarinen and Zethus each made one 2-atom store, later deleted by the agent.
   - Knock-on effects of enforce mode, such as a hidden atom no longer being a candidate.
   - How the fallback model behaves. It served no recorded pair call.
   - Whether `state_rule_symmetric` is better. On this data it gives the same relation counts as the as-built matrix at each kind threshold tried.
