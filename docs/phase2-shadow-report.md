# Phase 2 shadow report

**Cut-off: 2026-12-02 14:45:00 UTC.** Every number is as of that time, over [2026-11-25 12:03, cut-off), unless it says otherwise.
**Spec:** `docs/phase2-shadow-spec.md`. **Status:** stage 1, stopped at gate S1 for Tom's verdicts. Counts, rates and ids only.
**Invariants: all passed.**

## How to reproduce

- `scripts/phase2/shadow_report.py` prints every table in the second half, in one read-only transaction. Two runs gave identical output.
- It also needs `~/mnemo-review/shadow_log_extract.jsonl`: ids, numbers and enums from the container log, made by `shadow_extract_logs.py`. The container log is lost when the container is recreated, so this file is the only lasting source for the legacy `independent` verdicts and the store timings.
- Atom status is the status when the script runs. The database does not keep its history.

## Preflight

| check | result |
|---|---|
| build | `9f72c42` (image id equals the tag `mnemo-server:9f72c42`), schema `011_relations` |
| relation mode | `shadow` throughout. The container was created 2026-11-25 12:02:09 with that setting and never recreated; all 40 stores logged `shadow`. No interval excluded. |
| gaps | One host reboot: down 2026-11-29 20:42:39 to 20:43:04 UTC. All 40 stores in the window are `complete`. |
| exit rule (7 days and 100 pairs) | met: 7.11 days from shadow-on to cut-off, 1,549 pairs. First to last decision is 6.73 days; the last store was at 05:33 on 2026-12-02. |
| v2 edges / conflicts / non-shadow rows | 0 / 0 / 0 |
| status changes | None of the 9,117 atoms active at backfill 8.3 has changed status. 8 atoms created in the window are archived, all `deleted_by_agent`. No atom is `superseded` or `merged`. |
| hide superseded / legacy detector | `false` / on, for the life of the container |
| `zdr: true` | By test, not by log: `tests/test_decisions_client.py` (17 passed) shows a body without exactly `{"zdr": true}` is refused before sending. `mnemo/server/decisions` is unchanged since the deployed build. Logs record 2,017 OpenRouter responses, all HTTP 200, but not request bodies. |

## What the tables show

- **Coverage.** All 311 new atoms got a relation check; 309 had 5 candidates and 2 had 2. The 3-second budget ran out on 1 of 40 stores, leaving 1 pending pair. Jev served every recorded pair call; no outage shows in the log.
- **Guards and thresholds do most of the work on `replaces`.** 81 raw `replaces` became 6. The 75 stopped: threshold 34, matrix 16, `section` 16, `ddagger_attr` 6, `ddagger` 2, `dagger` 1. All 75 ended as `unrelated`.
- **`review` never occurred.** The precision, date-order, time-unresolved and origin guards run only on a `replaces` that has passed everything else. Six did, and none tripped one. These guards are untested on real data.
- **Fragility.** 11 of 81 raw `replaces` are within 0.05 of the threshold, 9 of 25 raw `conflict`, 3 of 30 raw `same`.
- **Legacy.** The one failed legacy check (`dlq`) is excluded. A legacy edge with `decided_by` NULL counts as legacy (the known tagging gap in this build). "Same category" maps supersedes = replaces, tension_with = conflict, narrows = refines, none = unrelated.
- **Duplicates.** 25 rows have no new atom, because the legacy 0.97 dedup merged it (5 atoms, 5 candidates each). One of them is a `same`. They cannot be reviewed: the new text was not kept as an atom.
- **The 15 Phase 1 pairs** are the rows stored on 2026-11-25. Tom agreed not to re-run them, since that would write to production.
- **Confidence.** Streaming the 2026-11-24 pre-Phase-2 backup against today: of 13,148 atoms, 1 changed confidence. That atom took 2 dedup merges, one before shadow and one in the window. Of the 311 new atoms, 307 have the values of their origin and grounding group and the other 4 are the targets of the window's other 4 dedup merges. No change is left over for `replaces`, `conflict` or the 20 recalls in the window to explain.
- **Grounding.** Jev flagged 13 of 311 (4.2%); the deterministic check flagged none, so they never agree on a flag.
- **Tom's kind labels** (`scripts/eval/data/kind_label_check.csv`) cover 27 **synthetic** atoms, not production ones. The file now differs from the generated labels on 6 rows, not 8: Tom later corrected two. Jev's accuracy and calibration against them are in `docs/phase2-kind-bakeoff.md` (95.0%, ECE 0.040, over the 160 synthetic atoms). Kind reliability on production atoms cannot be computed.
- **Latency baseline is weak.** The 17 stores before shadow span several builds and prompt versions, so the 3.9 s to 6.7 s difference in p50 is not purely the relation check. The relation step itself is measured at 1.7 s p50.

## Missing

- Cost of the per-atom calls (kind, grounding, time): neither stored nor logged. The log has 2,017 OpenRouter responses against 1,574 pair rows.
- Tokens per decision call, for either model: not stored.
- Cost and latency of the fallback: it served no recorded pair call.
- The marginal kind rule: needs `atoms.kind_probs` (migration 012 and backfill 8.3b), neither applied.
- Every accuracy figure: waits for Tom's verdicts.

## Backfills

| step | state | needed for a clean G3? |
|---|---|---|
| 8.1 date precision | executed 2026-11-25, 13,148 atoms, none reverted | yes, done before shadow |
| 8.2 time unresolved | executed 2026-11-25, 152 atoms (63 unresolved), none reverted | yes, done before shadow |
| 8.3 kind | executed 2026-11-25 12:01:58, 9,117 atoms, none reverted | yes, done before shadow |
| 8.3b kind distributions | not run | only for the marginal variant |
| legacy-pair re-decision | 15 of 207 tagged `supersedes` edges, 2026-11-25 | no; needed before legacy edges are retired |

## Review pack

- `review_shadow.sql` exists and runs on the window, but picks all 19 acted decisions plus a random 20 (3 `refines`, 17 `unrelated`), shows v2's answer, and uses a different CSV schema.
- `review_shadow_stratified.sql` (new): 18 acted (cap 150, not reached), 10 `refines`, 10 `unrelated`, and 30 of the 110 **blocked** pairs. The blocked stratum is an addition to the spec: without it, stage 2 cannot show what a looser threshold would gain. It is blind and shuffled.
- Verdict CSV, kept outside the repo: `pair_id` (`relation_decisions.id`), `tom_verdict` (`same`, `replaces`, `refines`, `conflict`, `unrelated`, `skip`), `note`.
- `score_verdicts.py` works from the CSV and `~/mnemo-review/shadow_decisions.jsonl` (ids-only export). Tested on synthetic verdicts in `tests/test_score_verdicts.py`, and run with sockets blocked.

## Open questions in the spec

1. Continuous? Yes, apart from the 25-second reboot.
2. Backfills? 8.1, 8.2 and 8.3 all finished before shadow decisions started (the first is at 12:07:02).
3. `review_shadow.sql`? Exists, did not cover item 9; stratified version added.
4. Kind-label file? Available; synthetic atoms only.

## Tables (generated)

Window 2026-11-25 12:03 to cut-off 2026-12-02 14:45 UTC.

### 1. Invariants

| check | value |
|---|---|
| schema | 011_relations |
| decision rows live / backfill | 1574 / 15 |
| first / last live row | 2026-11-25 12:07:02 / 2026-12-02 05:33:18 |
| days between them | 6.73 |
| days from shadow-on to cut-off | 7.11 |
| distinct (new, old) pairs, both atoms stored | 1549 |
| live rows with new atom NULL (legacy 0.97 dedup merged it) | 25 |
| rows with mode <> shadow | 0 |
| v2 / v2_backfill edges | 0 |
| agent edges | 0 |
| rows with edge_id set | 0 |
| conflicts rows (all time) | 0 |
| atoms by status now | {'archived': 4060, 'active': 9420} |
| 8.3 plan atoms (active 2026-11-25) by status now | {'active': 9117} |
| atoms created in the window by status now | {'active': 303, 'archived': 8} |
| relation_mode in store_complete logs | {'shadow': 40} |
| outbound HTTP | {'api.anthropic.com 200': 1495, 'openrouter.ai 200': 2017} |

### 2. Volume and coverage

| day | agent | stores | atoms | atoms with a relation check |
|---|---|---|---|---|
| 2026-11-25 | illmarinen | 1 | 2 | 2 |
| 2026-11-25 | lloyd | 2 | 9 | 9 |
| 2026-11-25 | tapio | 1 | 2 | 2 |
| 2026-11-25 | clio | 2 | 16 | 16 |
| 2026-11-25 | zethus | 1 | 2 | 2 |
| 2026-11-26 | lloyd | 2 | 22 | 22 |
| 2026-11-26 | clio | 10 | 73 | 73 |
| 2026-11-27 | clio | 3 | 17 | 17 |
| 2026-11-28 | clio | 3 | 37 | 37 |
| 2026-11-29 | clio | 6 | 50 | 50 |
| 2026-11-30 | clio | 5 | 44 | 44 |
| 2026-12-01 | clio | 3 | 27 | 27 |
| 2026-12-02 | clio | 1 | 10 | 10 |

| measure | value |
|---|---|
| stores / atoms / atoms checked | 40 / 311 / 311 |
| candidates per checked atom | {5: 309, 2: 2} |
| atoms with no candidates row | 0 |
| decided / pending now | 1574 / 0 |
| went pending, then decided by the worker | 1 |
| pending drain seconds n/p50/p95/max | (1, 177.776316, 177.776316, 177.776316) |
| model | {'typesafe/jev-1.14-20261014': 1574} |
| attempts | {1: 1572, 2: 2} |
| stores with budget exhausted | 1 of 40 logged stores |
| logged stores / store_jobs | 40 / 40 |

### 3a. Raw choice (rows) against final relation (columns)

| raw | same | replaces | refines | conflict | unrelated | review | pending | total |
|---|---|---|---|---|---|---|---|---|
| same | 4 | 0 | 1 | 0 | 25 | 0 | 0 | 30 |
| replaces | 0 | 6 | 0 | 0 | 75 | 0 | 0 | 81 |
| refines | 0 | 0 | 333 | 0 | 40 | 0 | 0 | 373 |
| conflict | 0 | 0 | 0 | 9 | 16 | 0 | 0 | 25 |
| unrelated | 0 | 0 | 0 | 0 | 1065 | 0 | 0 | 1065 |

### 3b. Guards

| guard | raw | final | n |
|---|---|---|---|
| none | unrelated | unrelated | 1065 |
| none | refines | refines | 333 |
| threshold | refines | unrelated | 40 |
| threshold | replaces | unrelated | 34 |
| matrix | replaces | unrelated | 16 |
| section | replaces | unrelated | 16 |
| matrix | same | unrelated | 13 |
| threshold | same | unrelated | 11 |
| threshold | conflict | unrelated | 10 |
| none | conflict | conflict | 9 |
| ddagger_attr | replaces | unrelated | 6 |
| none | replaces | replaces | 6 |
| matrix | conflict | unrelated | 6 |
| none | same | same | 4 |
| ddagger | replaces | unrelated | 2 |
| dagger | replaces | unrelated | 1 |
| same_observation | same | unrelated | 1 |
| second_same | same | refines | 1 |

| guard | replaces blocked | same blocked | conflict blocked | refines blocked |
|---|---|---|---|---|
| dagger | 1 | 0 | 0 | 0 |
| ddagger | 2 | 0 | 0 | 0 |
| ddagger_attr | 6 | 0 | 0 | 0 |
| matrix | 16 | 13 | 6 | 0 |
| same_observation | 0 | 1 | 0 | 0 |
| second_same | 0 | 1 | 0 | 0 |
| section | 16 | 0 | 0 | 0 |
| threshold | 34 | 11 | 10 | 40 |

### 3c. Kind pair (new, old) by final relation

| new | old | same | replaces | refines | conflict | unrelated | review | pending | asked for what the cell forbids |
|---|---|---|---|---|---|---|---|---|---|
| observation | observation | 3 | 1 | 83 | 5 | 408 | 0 | 0 | 0  |
| observation | plan | 0 | 1 | 13 | 0 | 35 | 0 | 0 | 1 {'same': 1} |
| observation | rule | 0 | 0 | 5 | 0 | 8 | 0 | 0 | 1 {'same': 1} |
| observation | state | 0 | 2 | 39 | 3 | 137 | 0 | 0 | 1 {'same': 1} |
| observation | unknown | 0 | 0 | 13 | 0 | 31 | 0 | 0 | 2 {'replaces': 2} |
| plan | observation | 0 | 0 | 6 | 0 | 60 | 0 | 0 | 1 {'same': 1} |
| plan | plan | 1 | 0 | 23 | 0 | 67 | 0 | 0 | 3 {'conflict': 3} |
| plan | rule | 0 | 0 | 3 | 0 | 8 | 0 | 0 | 0  |
| plan | state | 0 | 0 | 5 | 0 | 20 | 0 | 0 | 0  |
| plan | unknown | 0 | 0 | 5 | 0 | 27 | 0 | 0 | 4 {'same': 2, 'replaces': 2} |
| rule | observation | 0 | 0 | 0 | 0 | 11 | 0 | 0 | 0  |
| rule | plan | 0 | 0 | 2 | 0 | 6 | 0 | 0 | 1 {'same': 1} |
| rule | rule | 0 | 0 | 10 | 0 | 8 | 0 | 0 | 0  |
| rule | state | 0 | 0 | 1 | 0 | 8 | 0 | 0 | 0  |
| rule | unknown | 0 | 0 | 3 | 0 | 6 | 0 | 0 | 1 {'replaces': 1} |
| state | observation | 0 | 2 | 23 | 0 | 48 | 0 | 0 | 1 {'same': 1} |
| state | plan | 0 | 0 | 4 | 0 | 22 | 0 | 0 | 0  |
| state | rule | 0 | 0 | 3 | 0 | 3 | 0 | 0 | 1 {'same': 1} |
| state | state | 0 | 0 | 34 | 1 | 115 | 0 | 0 | 0  |
| state | unknown | 0 | 0 | 9 | 0 | 16 | 0 | 0 | 2 {'replaces': 2} |
| unknown | observation | 0 | 0 | 22 | 0 | 89 | 0 | 0 | 5 {'replaces': 4, 'conflict': 1} |
| unknown | plan | 0 | 0 | 2 | 0 | 28 | 0 | 0 | 2 {'conflict': 1, 'replaces': 1} |
| unknown | rule | 0 | 0 | 2 | 0 | 4 | 0 | 0 | 0  |
| unknown | state | 0 | 0 | 18 | 0 | 34 | 0 | 0 | 5 {'same': 2, 'replaces': 3} |
| unknown | unknown | 0 | 0 | 6 | 0 | 22 | 0 | 0 | 4 {'same': 2, 'replaces': 1, 'conflict': 1} |

### 3d. Winning probability by raw choice, deciles

| raw | 0.0 | 0.1 | 0.2 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|---|---|---|
| same | 0 | 0 | 0 | 0 | 6 | 5 | 4 | 6 | 3 | 6 |
| replaces | 0 | 0 | 0 | 4 | 13 | 21 | 17 | 12 | 10 | 4 |
| refines | 0 | 0 | 0 | 8 | 32 | 57 | 72 | 81 | 64 | 59 |
| conflict | 0 | 0 | 0 | 1 | 4 | 11 | 4 | 1 | 1 | 3 |
| unrelated | 0 | 0 | 0 | 10 | 32 | 83 | 96 | 104 | 160 | 580 |

| raw | threshold | within 0.05 below | within 0.05 at/above |
|---|---|---|---|
| replaces | 0.8 | 6 | 5 |
| same | 0.85 | 1 | 2 |
| conflict | 0.6 | 6 | 3 |
| refines | 0.5 | 19 | 37 |

### 3e. Hypothetical impact in enforce mode (stored decisions, no knock-on effects)

| agent | superseded | merged | `same` rows legacy dedup had already merged | active atoms | hidden share |
|---|---|---|---|---|---|
| illmarinen | 0 | 0 | 0 | 611 | 0.0% |
| lloyd | 0 | 0 | 0 | 67 | 0.0% |
| tapio | 0 | 0 | 0 | 1436 | 0.0% |
| clio | 6 | 3 | 1 | 1856 | 0.5% |
| zethus | 0 | 0 | 0 | 2 | 0.0% |

Conflicts that would have opened: 9; atoms in more than one: 2.

### 3f. Dates

| measure | value |
|---|---|
| review from precision / date_order / time_unresolved | 0 / 0 / 0 |
| pairs with a time_unresolved side | 21 |
| their finals | {'unrelated': 20, 'refines': 1} |
| precision pairs (new/old) | {'day/day': 1458, 'day/month': 41, 'year/day': 40, 'month/day': 19, 'day/year': 15, 'month/year': 1} |
| precision pairs where raw = replaces | {'day/day': 75, 'day/month': 5, 'month/day': 1} |

### 4. Agreement with the legacy detector

| measure | value |
|---|---|
| legacy edges in the window | {'narrows': 229, 'supersedes': 114, 'tension_with': 38} |
| legacy edges whose pair is in the logged checks with the same type | 381 |
| legacy checks logged (pairs) | 1455 |
| v2 decided pairs | 1549 |
| both | 1437 |
| v2 only / legacy only | 112 / 18 |
| legacy-only pairs by legacy type | {'none': 13, 'supersedes': 2, 'tension_with': 2, 'narrows': 1} |
| v2-only pairs by final | {'unrelated': 105, 'refines': 7} |

| legacy \ v2 | same | replaces | refines | conflict | unrelated | review | pending | total |
|---|---|---|---|---|---|---|---|---|
| supersedes | 2 | 5 | 24 | 0 | 81 | 0 | 0 | 112 |
| tension_with | 0 | 0 | 9 | 5 | 22 | 0 | 0 | 36 |
| narrows | 0 | 1 | 157 | 0 | 70 | 0 | 0 | 228 |
| none | 1 | 0 | 134 | 4 | 922 | 0 | 0 | 1061 |

| legacy \ v2 RAW | same | replaces | refines | conflict | unrelated |
|---|---|---|---|---|---|
| supersedes | 11 | 45 | 28 | 0 | 28 |
| tension_with | 0 | 4 | 12 | 12 | 8 |
| narrows | 7 | 7 | 161 | 0 | 53 |
| none | 5 | 20 | 158 | 12 | 866 |

| disagreement | n | share of pairs both decided |
|---|---|---|
| legacy `supersedes`, v2 would not hide | 105 | 7.3% |
| v2 would hide (replaces/same), legacy not `supersedes` | 2 | 0.1% |
| v2 would hide, pair never checked by legacy | 0 | n/a |

First row, by v2 guard: {'refines/none': 23, 'refines/threshold': 5, 'unrelated/none': 28, 'replaces/threshold': 18, 'same/second_same': 1, 'same/matrix': 6, 'replaces/matrix': 10, 'replaces/ddagger_attr': 3, 'replaces/section': 9, 'same/threshold': 2}

| agent | pairs | same category | share | legacy hides only | v2 hides only |
|---|---|---|---|---|---|
| clio | 1294 | 957 | 74.0% | 104 | 2 |
| lloyd | 131 | 120 | 91.6% | 1 | 0 |
| tapio | 5 | 5 | 100.0% | 0 | 0 |
| illmarinen | 5 | 5 | 100.0% | 0 | 0 |
| zethus | 2 | 2 | 100.0% | 0 | 0 |

| kind pair (new/old) | pairs | same category | share | legacy hides only | v2 hides only |
|---|---|---|---|---|---|
| observation/observation | 474 | 366 | 77.2% | 25 | 1 |
| observation/state | 173 | 137 | 79.2% | 12 | 0 |
| state/state | 120 | 92 | 76.7% | 9 | 0 |
| unknown/observation | 104 | 82 | 78.8% | 8 | 0 |
| plan/plan | 75 | 63 | 84.0% | 3 | 0 |
| state/observation | 68 | 51 | 75.0% | 3 | 1 |
| plan/observation | 62 | 53 | 85.5% | 0 | 0 |
| observation/plan | 49 | 30 | 61.2% | 9 | 0 |
| unknown/state | 48 | 26 | 54.2% | 12 | 0 |
| observation/unknown | 40 | 29 | 72.5% | 5 | 0 |
| unknown/plan | 30 | 25 | 83.3% | 2 | 0 |
| plan/unknown | 27 | 20 | 74.1% | 3 | 0 |
| state/plan | 26 | 19 | 73.1% | 3 | 0 |
| unknown/unknown | 25 | 14 | 56.0% | 6 | 0 |
| state/unknown | 23 | 14 | 60.9% | 2 | 0 |
| plan/state | 23 | 19 | 82.6% | 1 | 0 |
| rule/rule | 13 | 7 | 53.8% | 0 | 0 |
| observation/rule | 12 | 6 | 50.0% | 1 | 0 |
| plan/rule | 10 | 10 | 100.0% | 0 | 0 |
| rule/plan | 7 | 4 | 57.1% | 0 | 0 |
| rule/unknown | 7 | 5 | 71.4% | 0 | 0 |
| rule/observation | 6 | 6 | 100.0% | 0 | 0 |
| state/rule | 6 | 3 | 50.0% | 1 | 0 |
| rule/state | 5 | 5 | 100.0% | 0 | 0 |
| unknown/rule | 4 | 3 | 75.0% | 0 | 0 |

| origin pair (new/old) | pairs | same category | share | legacy hides only | v2 hides only |
|---|---|---|---|---|---|
| unspecified/unspecified | 1306 | 969 | 74.2% | 104 | 2 |
| user_stated/unspecified | 107 | 96 | 89.7% | 1 | 0 |
| user_stated/user_stated | 24 | 24 | 100.0% | 0 | 0 |

Overall same category: 1089 of 1437 (75.8%). Where at least one side found a relation: 167 of 515 (32.4%).

### 5. The 15 Phase 1 pairs (stored rows of 2026-11-25)

| decision id | legacy edge id | legacy | new atom | old atom | kinds | raw | final | guard | relation probabilities | change / same_attr |
|---|---|---|---|---|---|---|---|---|---|---|
| d1cd4309-f63b-402d-b094-f341cd6b87f4 | a43541f4-1d82-490a-bf96-6618458a3380 | supersedes | e4f858c8 | f7a00b5d | state/plan | replaces | unrelated | threshold | same 0.00 refi 0.44 conf 0.00 repl 0.52 unre 0.04 | 0.92 / 0.32 |
| 54483582-c38d-46cc-b63b-6746fed81e74 | b0e01316-c0d1-40d4-bae4-e9d4acc7851f | supersedes | 5a1952c5 | 382dd089 | plan/state | refines | refines | - | same 0.03 refi 0.56 conf 0.01 repl 0.04 unre 0.36 | 0.08 / 0.83 |
| 35f7d5b9-607d-4596-8a02-dd9762d6b984 | c38f027e-f008-400b-97ca-46af69e30b50 | supersedes | d8589da9 | 823680ee | plan/plan | unrelated | unrelated | - | same 0.00 refi 0.15 conf 0.11 repl 0.06 unre 0.68 | 0.11 / 0.49 |
| 6f2b23c2-75ff-47d4-96e3-7991c030bfc9 | b5cec0b3-010b-4a35-bed8-ce4f8bf3595a | supersedes | 1fb7eab4 | ba0ca4ff | observation/state | conflict | unrelated | threshold | same 0.07 refi 0.20 conf 0.44 repl 0.29 unre 0.00 | 0.60 / 0.81 |
| 66c3d8e8-d735-458f-b6d2-ef487a2d04ee | b4fa8fc0-9901-4b32-b4f5-eb6c1e689c58 | supersedes | 48cbf5b7 | 5a1952c5 | plan/plan | refines | refines | - | same 0.07 refi 0.81 conf 0.08 repl 0.04 unre 0.00 | 0.22 / 0.87 |
| 55af98fc-1a7c-4964-b479-a5992a44bff5 | 86e3b917-dfee-4d32-897e-7fb112cb8c9a | supersedes | 2352b823 | 9f4f7e8b | plan/state | refines | refines | - | same 0.02 refi 0.51 conf 0.01 repl 0.17 unre 0.29 | 0.15 / 0.28 |
| 2d8715d7-c581-46f4-9ad7-08037fd7b88c | 266472c3-3d20-4758-aff5-2ee8b7338b26 | supersedes | 2352b823 | 3eefb1cb | plan/plan | unrelated | unrelated | - | same 0.00 refi 0.08 conf 0.01 repl 0.06 unre 0.85 | 0.38 / 0.25 |
| 9be51343-7f7d-4830-b2a2-e464bafe5e4b | 8905dd4f-18d4-4337-974c-7bfed4e99755 | supersedes | 2ec7bd4c | ea7175f6 | observation/unknown | refines | refines | - | same 0.27 refi 0.64 conf 0.06 repl 0.02 unre 0.01 | 0.52 / 0.74 |
| 86e9d050-a6ff-40cc-8990-f0dc687ff57b | 4dc2e11b-7326-4b7e-9382-610213f89a4f | supersedes | 2ec7bd4c | d8589da9 | observation/plan | conflict | unrelated | matrix | same 0.00 refi 0.15 conf 0.43 repl 0.32 unre 0.10 | 0.62 / 0.88 |
| 4a33671a-d844-497d-aa38-4599355c2bdd | c036ef52-3c75-46ff-b51e-6747fc49d29c | supersedes | 1fda3f0d | 7e38c2d0 | state/state | unrelated | unrelated | - | same 0.33 refi 0.25 conf 0.00 repl 0.01 unre 0.41 | 0.05 / 0.82 |
| d1faef10-31c8-4889-939c-fecfde78c186 | b0c4e3d7-215f-4cf4-b6ab-39837cf13ca2 | supersedes | cc3a9ef9 | 837eb207 | unknown/plan | unrelated | unrelated | - | same 0.00 refi 0.10 conf 0.00 repl 0.03 unre 0.87 | 0.21 / 0.71 |
| 0314aff2-7809-4f84-8eea-1cdff1e2c2d9 | 006b2193-f7f7-456a-85bb-9679c89e46b4 | supersedes | cb9271f9 | a1d96f02 | state/state | refines | refines | - | same 0.17 refi 0.70 conf 0.01 repl 0.02 unre 0.10 | 0.08 / 0.84 |
| 2e0bb016-c4f9-4d3e-9a16-87436c31b64d | d81bdce7-a5be-4fda-98d7-967e4c877740 | supersedes | cb9271f9 | b7c042b7 | state/state | refines | refines | - | same 0.23 refi 0.72 conf 0.01 repl 0.02 unre 0.02 | 0.07 / 0.87 |
| 0eee133d-fd64-443a-b47c-f9a22e949bc6 | 9fd6762e-8c96-403b-af0d-ed39a5af2275 | supersedes | 4f09f46d | a3f55468 | state/observation | unrelated | unrelated | - | same 0.00 refi 0.02 conf 0.00 repl 0.07 unre 0.91 | 0.28 / 0.90 |
| 60718750-80f6-4c79-8def-599126adf30d | f93d26a0-e10e-402f-aac0-9eb5ea995edf | supersedes | 4f09f46d | 7d09a017 | state/plan | replaces | unrelated | threshold | same 0.00 refi 0.30 conf 0.00 repl 0.41 unre 0.29 | 0.51 / 0.65 |

- confirmed-wrong pair edge b5cec0b3: rows 1, final unrelated: PASS
- confirmed-wrong pair d8589da9 -> 823680ee: rows 1, final unrelated: PASS

### 6. Kind, confidence, grounding

| agent | state | plan | observation | rule | unknown | unknown share |
|---|---|---|---|---|---|---|
| clio | 43 | 41 | 138 | 9 | 43 | 15.7% |
| illmarinen | 1 | 0 | 1 | 0 | 0 | 0.0% |
| lloyd | 10 | 1 | 17 | 1 | 2 | 6.5% |
| tapio | 0 | 0 | 1 | 1 | 0 | 0.0% |
| zethus | 0 | 0 | 1 | 0 | 1 | 50.0% |

| origin class | state | plan | observation | rule | unknown | unknown share |
|---|---|---|---|---|---|---|
| unspecified | 44 | 41 | 142 | 10 | 45 | 16.0% |
| user_stated | 10 | 1 | 16 | 1 | 1 | 3.4% |

| new-atom kind_p | n |
|---|---|
| 0.3 | 3 |
| 0.4 | 11 |
| 0.5 | 32 |
| 0.6 | 34 |
| 0.7 | 41 |
| 0.8 | 44 |
| 0.9 | 146 |

|  | deterministic flag | no deterministic flag |
|---|---|---|
| Jev flag | 0 | 13 |
| no Jev flag | 0 | 298 |

Flags: {'model_ungrounded': 13}

Confidence priors of new atoms now (alpha/beta): {'4/2': 270, '5/2': 24, '2.5/2': 8, '3/2': 5, '5.07/2.36': 4}

Duplicate merges (source_merges) in the window: 5

### 7. Latency and cost

| store_complete timing, ms | n | p50 | p95 | max |
|---|---|---|---|---|
| decompose | 40 | 4342 | 5982 | 8252 |
| embed | 40 | 714 | 1132 | 1417 |
| relations_candidates | 40 | 80 | 182 | 214 |
| relations_classify | 40 | 484 | 800 | 1155 |
| relations_pairs | 40 | 1101 | 1686 | 2237 |
| persist | 40 | 128 | 247 | 424 |
| sum of parts | 40 | 6823 | 9129 | 13338 |
| relations total | 40 | 1690 | 2571 | 3245 |

| store_jobs created to completed, s | n | p50 | p95 | max | mean atoms |
|---|---|---|---|---|---|
| before shadow (2026-11-23 to 11-25 12:03), no check | 17 | 3.94 | 8.66 | 12.58 | 7.4 |
| shadow | 40 | 6.69 | 9.05 | 12.92 | 7.8 |

| measure | value |
|---|---|
| pair-call latency ms n/p50/p95/max | (1574, 293, 374, 2064) |
| pair calls recorded / OpenRouter requests logged | 1574 / 2017 |
| OpenRouter requests per store | 50.4 |
| pair-call cost, window | $0.0569 |
| pair-call cost per 1,000 stores | $1.42 |
| legacy Haiku calls / input / output tokens | 1456 / 886397 / 129574 |

### 8. Backfill tables

- `repair_dates_2026_12`: rows 13148, applied 13148, reverted 0, applied 2026-11-25 11:56:22 to 2026-11-25 11:56:22 UTC
- `repair_time_2026_12`: rows 152, applied 152, reverted 0, applied 2026-11-25 11:56:45 to 2026-11-25 11:56:45 UTC
- `repair_kind_2026_12`: rows 9117, applied 9117, reverted 0, applied 2026-11-25 12:01:58 to 2026-11-25 12:01:58 UTC
- legacy `supersedes` edges re-decided: 15 of 207 tagged legacy_lifecycle

### Replay (no model calls; matrix and kind threshold)

| matrix | kind threshold | same | replaces | refines | conflict | unrelated | review | differs from recorded |
|---|---|---|---|---|---|---|---|---|
| as_built | 0.5 | 5 | 8 | 333 | 9 | 1219 | 0 | 3 |
| as_built | 0.6 | 5 | 6 | 333 | 9 | 1221 | 0 | 1 |
| as_built | 0.7 | 5 | 4 | 333 | 4 | 1228 | 0 | 8 |
| state_rule_symmetric | 0.5 | 5 | 8 | 333 | 9 | 1219 | 0 | 3 |
| state_rule_symmetric | 0.6 | 5 | 6 | 333 | 9 | 1221 | 0 | 1 |
| state_rule_symmetric | 0.7 | 5 | 4 | 333 | 4 | 1228 | 0 | 8 |

### Boundary pairs (Phase 3 seeds): 20 closest to a relation threshold

| decision id | kind pair | origin pair | raw | final | distance |
|---|---|---|---|---|---|
| 2e0c853a-8db1-4fc8-9ab2-b97d202f277d | observation/observation | unspecified/unspecified | replaces | unrelated | 0.000 |
| fe652750-914c-4a38-855f-2ceab38cccf8 | observation/observation | unspecified/unspecified | conflict | conflict | 0.000 |
| 0d89a2c0-67bf-4377-92bc-d59926c155eb | observation/observation | unspecified/unspecified | replaces | unrelated | 0.010 |
| 2938b5de-0103-4986-ad7c-233f802dba08 | observation/observation | unspecified/unspecified | conflict | unrelated | 0.010 |
| a6a08348-850a-4f88-bf15-b337621dd0d0 | observation/observation | unspecified/unspecified | conflict | conflict | 0.010 |
| dea6bcad-b8af-4ac9-8b85-499faffa4945 | state/state | unspecified/unspecified | replaces | unrelated | 0.010 |
| 99e40e70-f78f-4f0c-a854-ba6b4e1fa96e | unknown/state | unspecified/unspecified | same | unrelated | 0.020 |
| b846f030-7879-492a-9829-9f24cdc51c71 | state/observation | unspecified/unspecified | conflict | unrelated | 0.020 |
| 74668b71-751d-4274-baf2-238c457cdcfc | observation/state | unspecified/unspecified | replaces | unrelated | 0.030 |
| fb3785ec-f306-4c92-87d8-e3fbe490f364 | observation/plan | unspecified/unspecified | replaces | unrelated | 0.030 |
| 483b9835-f5f9-474d-9917-8f29b58f1e6c | state/observation | unspecified/unspecified | conflict | unrelated | 0.040 |
| 6eaae3b0-e76e-4754-9a0b-54d31096cfb2 | unknown/unknown | unspecified/unspecified | conflict | unrelated | 0.040 |
| 48240dd0-51e1-44e6-8649-22412038a8ef | observation/observation | unspecified/unspecified | conflict | conflict | 0.040 |
| a88b7384-fa34-4754-a0ff-b3bd6d9e6cbe | observation/state | unspecified/unspecified | replaces | unrelated | 0.040 |
| 32fd6d9e-7bb4-4df6-8d9e-65ee292403bd | observation/state | user_stated/unspecified | replaces | unrelated | 0.050 |
| 51612da0-ea16-4ee3-8126-1ef3f61b0d10 | observation/plan | unspecified/unspecified | same | unrelated | 0.050 |
| 880bc1fb-fa42-4390-a49b-d37c66084c79 | plan/plan | unspecified/unspecified | conflict | unrelated | 0.050 |
| 41d9b9e0-2fc3-4e7a-8cb4-de1b7e1dade3 | state/plan | unspecified/unspecified | replaces | unrelated | 0.050 |
| 72bd7dcf-5ad2-4e01-8eb0-d9b6f596442b | state/plan | unspecified/unspecified | replaces | unrelated | 0.050 |
| 83a8fdf2-94f7-4638-aa5f-53af3097d73f | state/state | unspecified/unspecified | replaces | unrelated | 0.050 |

