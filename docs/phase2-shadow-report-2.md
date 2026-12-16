# Phase 2 shadow report 2 (close)

Second cut of the shadow report, for the Phase 2 close (docs/mnemo-v2-phase2-close-spec.md, items 1 to 4). It replaces the first report's numbers. The first report (docs/phase2-shadow-report.md) stays as it was.

## Method

- **Window:** shadow on 2026-11-25 12:03 UTC to the cut-off 2026-12-16 20:00 UTC (21.3 days). The last live decision row is 2026-12-16 05:35.
- **Log (item 1):** the container log was extracted whole, from 2026-11-25 12:02:53 to the cut-off, with every day present. The container was created on 2026-11-25 at 12:02 and never recreated; it restarted once, on 2026-12-10 at 21:51, without losing its log. The first report's cut-off was the extract's end, not the data's. The extract and an ids-only decision export are in `~/mnemo-review/` (mode 600, outside the repo).
- **Commands:**
  - `scripts/phase2/shadow_report.py --cut 2026-12-16T20:00:00+00:00 ...`
  - `scripts/phase2/review_shadow_stratified.sql`, with the close strata and seed
  - `scripts/phase2/score_verdicts.py`
- **Verdicts (item 3):** judge Claude, blind. Judging used the pair texts and dates only; the raw choice, the final relation and the probabilities were hidden.
  - Each CSV row carries `judge=claude`.
  - File: `~/mnemo-review/verdicts_2026-12-16.csv`.
  - sha256 `63c4b1e922dae45f4ff12fd14abecfb4f4e718d0802cea028aeb0d57586e7ac2`, computed at 2026-12-16 20:51:24 UTC, before unblinding. It was unchanged at scoring.
- **Blinding exposure:** before judging I had seen the first report's 20 boundary-pair ids with their raw and final relations. Up to 20 of the 259 judged pairs may not have been judged blind.
- **Strata:**

  | stratum | available | judged |
  |---|---|---|
  | acted (final `replaces`, `same` or `conflict`) | 69 | all 69 |
  | blocked (raw `replaces`, `same` or `conflict` ended otherwise) | 315 | 150, random with a fixed seed (165 above the cap) |
  | `refines` | 671 | 20 |
  | `unrelated` | 2,368 | 20 |

  - Pairs whose new atom was merged away by the legacy 0.97 dedup cannot be judged: 1, 9, 6 and 24 rows, in the strata order above.
  - Of the 259 verdicts, 3 are `skip`: the old atom's year, 2024, looks like a dating error. 256 were scored.

## Decision rule (item 4)

| relation | raw right / raw | P_raw | final right / final | P_final | blocked / raw right | L |
|---|---|---|---|---|---|---|
| replaces | 103/145 | 0.710 | 43/47 | 0.915 | 60/103 | 0.583 |
| same | 36/49 | 0.735 | 9/9 | 1.000 | 27/36 | 0.750 |
| conflict | 4/22 | 0.182 | 4/12 | 0.333 | 0/4 | 0.000 |

**Branch B** (P_raw ≥ 0.70 and L ≥ 0.50): `decide()` is simplified to the raw choice at its threshold, the date-order guard and the single-event rule for `same`. The as-built matrix is kept as `MNEMO_RELATION_DECISION_RULE=matrix`, for replay.

**Caveat, stated and not acted on:** P_raw is computed as the spec defines it, on the judged pairs. The blocked stratum was sampled (98 of 216 raw-`replaces` blocked pairs judged) while every acted pair was judged. Weighted to the population (48 acted, 216 blocked), P_raw for `replaces` is **0.667** and L is 0.751, which is branch A's side of 0.70. The unweighted figure is two verdicts above the line. The spec says apply the first branch that fits and do not reinterpret, so branch B stands.

In annotate mode this changes labels only: the matrix's extra blocks become `possibly_replaces` instead of `replaces`, and nothing is hidden either way. Setting `MNEMO_RELATION_DECISION_RULE=matrix` reverts it without a code change. The weighted figures for the other two:
- `same`: P_raw 0.712, L 0.842.
- `conflict`: P_raw 0.098.

**Wrong at the current thresholds (judged pairs):**

| rule | final `replaces` / wrong | final `same` / wrong | final `conflict` / wrong |
|---|---|---|---|
| as-built matrix (as recorded) | 47 / 4 | 9 / 0 | 12 / 8 |
| simple (deployed) | 53 / 7 | 12 / 0 | 13 / 9 |

- The 4 wrong `replaces` as recorded are all plan/plan or state/plan pairs with p ≥ 0.92.
- No threshold was tuned.

## Replay with the new labels (all 3,463 stored decisions)

A blocked `same`, `replaces` or `conflict` becomes `possibly_*`; nothing is downgraded to `unrelated`.


| rule | kind threshold | same | replaces | refines | conflict | unrelated | possibly_same | possibly_replaces | possibly_conflict | review |
|---|---|---|---|---|---|---|---|---|---|---|
| matrix | 0.5 | 10 | 51 | 677 | 14 | 2392 | 79 | 212 | 27 | 1 |
| matrix | 0.6 | 10 | 48 | 677 | 12 | 2392 | 79 | 215 | 29 | 1 |
| matrix | 0.7 | 10 | 35 | 677 | 7 | 2392 | 79 | 228 | 34 | 1 |
| simple | 0.6 | 16 | 61 | 677 | 16 | 2392 | 73 | 203 | 25 | 0 |

The simple rule ignores kind except for the single-event rule on two observations.

## Phase 3 seed pairs

Disagreements: 130. The 20 closest to the threshold of their raw choice:

| pair id | kind pair | origin pair | raw (p) | final | verdict | distance |
|---|---|---|---|---|---|---|
| 6f39bf0f-121f-4ce1-92b6-69691e071797 | state/state | unspecified/unspecified | replaces (0.8) | unrelated | replaces | 0.00 |
| fe652750-914c-4a38-855f-2ceab38cccf8 | observation/observation | unspecified/unspecified | conflict (0.6) | conflict | unrelated | 0.00 |
| 246bc69d-5f40-423a-a259-498da9d601ab | observation/plan | unspecified/unspecified | replaces (0.79) | unrelated | replaces | 0.01 |
| 6c184260-a960-4bd9-a013-6668fc3c96dc | unknown/unknown | unspecified/unspecified | replaces (0.79) | unrelated | replaces | 0.01 |
| a6a08348-850a-4f88-bf15-b337621dd0d0 | observation/observation | unspecified/unspecified | conflict (0.61) | conflict | same | 0.01 |
| d8cc7e14-711f-4478-ada1-038bb14584c6 | observation/plan | unspecified/unspecified | refines (0.51) | refines | replaces | 0.01 |
| b846f030-7879-492a-9829-9f24cdc51c71 | state/observation | unspecified/unspecified | conflict (0.58) | unrelated | same | 0.02 |
| 4d94cc9c-1dd9-43e4-a21c-d518bc31d795 | state/state | unspecified/unspecified | replaces (0.83) | unrelated | replaces | 0.03 |
| 72f63fcd-3514-4e9f-b8a7-4bc7e74fcdc2 | plan/plan | unspecified/unspecified | conflict (0.63) | unrelated | same | 0.03 |
| a1785902-d111-42df-8fc2-1bc92fdc5aea | plan/plan | unspecified/unspecified | same (0.82) | unrelated | same | 0.03 |
| fb3785ec-f306-4c92-87d8-e3fbe490f364 | observation/plan | unspecified/unspecified | replaces (0.77) | unrelated | replaces | 0.03 |
| 615f338b-b372-4bba-ae43-eaab56cfe781 | state/state | unspecified/unspecified | replaces (0.76) | unrelated | replaces | 0.04 |
| 32fd6d9e-7bb4-4df6-8d9e-65ee292403bd | observation/state | user_stated/unspecified | replaces (0.85) | unrelated | replaces | 0.05 |
| 6347a685-14fe-4025-a4b1-061da7f25523 | state/observation | unspecified/unspecified | replaces (0.75) | unrelated | replaces | 0.05 |
| 72bd7dcf-5ad2-4e01-8eb0-d9b6f596442b | state/plan | unspecified/unspecified | replaces (0.75) | unrelated | refines | 0.05 |
| 83b9b984-8576-4d45-ba05-39e4677abf40 | state/observation | unspecified/unspecified | same (0.9) | unrelated | same | 0.05 |
| bb00f6d5-99ac-4c96-9942-0ec6a8ecd8b6 | observation/observation | unspecified/unspecified | replaces (0.75) | unrelated | replaces | 0.05 |
| d8425a7f-d512-47e8-a73d-48ce06407cd9 | observation/state | unspecified/unspecified | replaces (0.75) | unrelated | replaces | 0.05 |
| e1b8ae63-c6d7-4724-802f-9370134b6bd2 | state/state | unspecified/unspecified | replaces (0.75) | unrelated | replaces | 0.05 |
| 130cd525-71ab-4a1e-975c-aec8ecce11a7 | state/observation | unspecified/unspecified | same (0.79) | unrelated | same | 0.06 |

## Shadow tables (cut-off 2026-12-16 20:00 UTC)

Window 2026-11-25 12:03 to cut-off 2026-12-16 20:00 UTC.

### 1. Invariants

| check | value |
|---|---|
| schema | 011_relations |
| decision rows live / backfill | 3463 / 15 |
| first / last live row | 2026-11-25 12:07:02 / 2026-12-16 05:35:50 |
| days between them | 20.73 |
| days from shadow-on to cut-off | 21.33 |
| distinct (new, old) pairs, both atoms stored | 3423 |
| live rows with new atom NULL (legacy 0.97 dedup merged it) | 40 |
| rows with mode <> shadow | 0 |
| v2 / v2_backfill edges | 0 |
| agent edges | 0 |
| rows with edge_id set | 0 |
| conflicts rows (all time) | 0 |
| atoms by status now | {'archived': 4060, 'active': 9799} |
| 8.3 plan atoms (active 2026-11-25) by status now | {'active': 9117} |
| atoms created in the window by status now | {'active': 682, 'archived': 8} |
| relation_mode in store_complete logs | {'shadow': 81} |
| outbound HTTP | {'api.anthropic.com 200': 3361, 'openrouter.ai 200': 4513} |

### 2. Volume and coverage

| day | agent | stores | atoms | atoms with a relation check |
|---|---|---|---|---|
| 2026-11-25 | clio | 2 | 16 | 16 |
| 2026-11-25 | illmarinen | 1 | 2 | 2 |
| 2026-11-25 | lloyd | 2 | 9 | 9 |
| 2026-11-25 | tapio | 1 | 2 | 2 |
| 2026-11-25 | zethus | 1 | 2 | 2 |
| 2026-11-26 | clio | 10 | 73 | 73 |
| 2026-11-26 | lloyd | 2 | 22 | 22 |
| 2026-11-27 | clio | 3 | 17 | 17 |
| 2026-11-28 | clio | 3 | 37 | 37 |
| 2026-11-29 | clio | 6 | 50 | 50 |
| 2026-11-30 | clio | 5 | 44 | 44 |
| 2026-12-01 | clio | 3 | 27 | 27 |
| 2026-12-02 | clio | 2 | 16 | 16 |
| 2026-12-03 | clio | 3 | 32 | 32 |
| 2026-12-04 | clio | 3 | 25 | 25 |
| 2026-12-04 | lloyd | 2 | 5 | 5 |
| 2026-12-05 | clio | 5 | 36 | 36 |
| 2026-12-06 | clio | 3 | 37 | 37 |
| 2026-12-07 | clio | 2 | 18 | 18 |
| 2026-12-08 | clio | 1 | 11 | 11 |
| 2026-12-09 | clio | 2 | 24 | 24 |
| 2026-12-10 | clio | 2 | 19 | 19 |
| 2026-12-11 | clio | 1 | 10 | 10 |
| 2026-12-12 | clio | 3 | 22 | 22 |
| 2026-12-13 | clio | 2 | 21 | 21 |
| 2026-12-13 | zethus | 1 | 7 | 7 |
| 2026-12-14 | clio | 5 | 58 | 58 |
| 2026-12-15 | clio | 4 | 37 | 37 |
| 2026-12-16 | clio | 1 | 11 | 11 |

| measure | value |
|---|---|
| stores / atoms / atoms checked | 81 / 690 / 690 |
| candidates per checked atom | {5: 681, 2: 9} |
| atoms with no candidates row | 0 |
| decided / pending now | 3463 / 0 |
| went pending, then decided by the worker | 72 |
| pending drain seconds n/p50/p95/max | (72, 85.912054, 177.776316, 212.204162) |
| model | {'typesafe/jev-1.14-20261014': 3463} |
| attempts | {1: 3389, 2: 74} |
| stores with budget exhausted | 3 of 81 logged stores |
| logged stores / store_jobs | 81 / 81 |

### 3a. Raw choice (rows) against final relation (columns)

| raw | same | replaces | refines | conflict | unrelated | review | pending | total |
|---|---|---|---|---|---|---|---|---|
| same | 10 | 0 | 2 | 0 | 77 | 0 | 0 | 89 |
| replaces | 0 | 48 | 0 | 0 | 215 | 1 | 0 | 264 |
| refines | 0 | 0 | 677 | 0 | 116 | 0 | 0 | 793 |
| conflict | 0 | 0 | 0 | 12 | 29 | 0 | 0 | 41 |
| unrelated | 0 | 0 | 0 | 0 | 2276 | 0 | 0 | 2276 |

### 3b. Guards

| guard | raw | final | n |
|---|---|---|---|
| none | unrelated | unrelated | 2276 |
| none | refines | refines | 677 |
| threshold | refines | unrelated | 116 |
| threshold | replaces | unrelated | 111 |
| none | replaces | replaces | 48 |
| matrix | replaces | unrelated | 44 |
| threshold | same | unrelated | 43 |
| section | replaces | unrelated | 41 |
| matrix | same | unrelated | 32 |
| matrix | conflict | unrelated | 16 |
| threshold | conflict | unrelated | 13 |
| none | conflict | conflict | 12 |
| none | same | same | 10 |
| ddagger_attr | replaces | unrelated | 8 |
| dagger | replaces | unrelated | 6 |
| ddagger | replaces | unrelated | 5 |
| same_observation | same | unrelated | 2 |
| second_same | same | refines | 2 |
| precision | replaces | review | 1 |

| guard | replaces blocked | same blocked | conflict blocked | refines blocked |
|---|---|---|---|---|
| dagger | 6 | 0 | 0 | 0 |
| ddagger | 5 | 0 | 0 | 0 |
| ddagger_attr | 8 | 0 | 0 | 0 |
| matrix | 44 | 32 | 16 | 0 |
| precision | 1 | 0 | 0 | 0 |
| same_observation | 0 | 2 | 0 | 0 |
| second_same | 0 | 2 | 0 | 0 |
| section | 41 | 0 | 0 | 0 |
| threshold | 111 | 43 | 13 | 116 |

### 3c. Kind pair (new, old) by final relation

| new | old | same | replaces | refines | conflict | unrelated | review | pending | asked for what the cell forbids |
|---|---|---|---|---|---|---|---|---|---|
| observation | observation | 3 | 1 | 152 | 6 | 910 | 0 | 0 | 0  |
| observation | plan | 0 | 2 | 25 | 0 | 105 | 0 | 0 | 5 {'same': 4, 'conflict': 1} |
| observation | rule | 0 | 0 | 5 | 0 | 14 | 0 | 0 | 1 {'same': 1} |
| observation | state | 0 | 9 | 59 | 4 | 216 | 0 | 0 | 2 {'same': 2} |
| observation | unknown | 0 | 0 | 30 | 0 | 89 | 0 | 0 | 10 {'replaces': 6, 'conflict': 3, 'same': 1} |
| plan | observation | 0 | 0 | 13 | 0 | 102 | 0 | 0 | 3 {'same': 1, 'replaces': 2} |
| plan | plan | 2 | 6 | 44 | 0 | 202 | 1 | 0 | 7 {'conflict': 7} |
| plan | rule | 0 | 0 | 3 | 0 | 8 | 0 | 0 | 0  |
| plan | state | 0 | 0 | 21 | 0 | 36 | 0 | 0 | 1 {'replaces': 1} |
| plan | unknown | 0 | 0 | 10 | 0 | 62 | 0 | 0 | 7 {'same': 2, 'replaces': 4, 'conflict': 1} |
| rule | observation | 0 | 0 | 3 | 0 | 27 | 0 | 0 | 3 {'same': 2, 'replaces': 1} |
| rule | plan | 0 | 0 | 7 | 0 | 13 | 0 | 0 | 1 {'same': 1} |
| rule | rule | 0 | 0 | 11 | 0 | 9 | 0 | 0 | 0  |
| rule | state | 0 | 0 | 3 | 0 | 12 | 0 | 0 | 1 {'same': 1} |
| rule | unknown | 0 | 0 | 7 | 0 | 8 | 0 | 0 | 2 {'replaces': 2} |
| state | observation | 0 | 5 | 69 | 0 | 148 | 0 | 0 | 8 {'same': 8} |
| state | plan | 0 | 2 | 11 | 0 | 55 | 0 | 0 | 1 {'same': 1} |
| state | rule | 0 | 0 | 3 | 0 | 4 | 0 | 0 | 1 {'same': 1} |
| state | state | 5 | 23 | 86 | 2 | 291 | 0 | 0 | 0  |
| state | unknown | 0 | 0 | 24 | 0 | 54 | 0 | 0 | 7 {'replaces': 5, 'same': 2} |
| unknown | observation | 0 | 0 | 33 | 0 | 164 | 0 | 0 | 8 {'replaces': 6, 'conflict': 1, 'same': 1} |
| unknown | plan | 0 | 0 | 15 | 0 | 67 | 0 | 0 | 7 {'conflict': 2, 'replaces': 5} |
| unknown | rule | 0 | 0 | 4 | 0 | 4 | 0 | 0 | 0  |
| unknown | state | 0 | 0 | 28 | 0 | 67 | 0 | 0 | 9 {'same': 2, 'replaces': 7} |
| unknown | unknown | 0 | 0 | 13 | 0 | 46 | 0 | 0 | 8 {'same': 2, 'replaces': 5, 'conflict': 1} |

### 3d. Winning probability by raw choice, deciles

| raw | 0.0 | 0.1 | 0.2 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|---|---|---|
| same | 0 | 0 | 0 | 6 | 17 | 13 | 14 | 17 | 7 | 15 |
| replaces | 0 | 0 | 0 | 13 | 36 | 59 | 55 | 39 | 33 | 29 |
| refines | 0 | 0 | 1 | 28 | 87 | 124 | 152 | 151 | 127 | 123 |
| conflict | 0 | 0 | 0 | 2 | 9 | 14 | 5 | 1 | 6 | 4 |
| unrelated | 0 | 0 | 0 | 26 | 81 | 194 | 206 | 232 | 357 | 1180 |

| raw | threshold | within 0.05 below | within 0.05 at/above |
|---|---|---|---|
| replaces | 0.8 | 19 | 22 |
| same | 0.85 | 4 | 4 |
| conflict | 0.6 | 7 | 4 |
| refines | 0.5 | 45 | 81 |

### 3e. Hypothetical impact in enforce mode (stored decisions, no knock-on effects)

| agent | superseded | merged | `same` rows legacy dedup had already merged | active atoms | hidden share |
|---|---|---|---|---|---|
| illmarinen | 0 | 0 | 0 | 611 | 0.0% |
| lloyd | 0 | 0 | 0 | 72 | 0.0% |
| tapio | 0 | 0 | 0 | 1436 | 0.0% |
| clio | 31 | 9 | 1 | 2223 | 1.7% |
| zethus | 0 | 0 | 0 | 9 | 0.0% |

Conflicts that would have opened: 12; atoms in more than one: 2.

### 3f. Dates

| measure | value |
|---|---|
| review from precision / date_order / time_unresolved | 1 / 0 / 0 |
| pairs with a time_unresolved side | 38 |
| their finals | {'unrelated': 34, 'refines': 4} |
| precision pairs (new/old) | {'day/day': 3240, 'day/month': 96, 'month/day': 53, 'year/day': 40, 'day/year': 32, 'month/year': 1, 'month/month': 1} |
| precision pairs where raw = replaces | {'day/day': 254, 'day/month': 8, 'month/day': 1, 'day/year': 1} |

### 4. Agreement with the legacy detector

| measure | value |
|---|---|
| legacy edges in the window | {'narrows': 505, 'supersedes': 413, 'tension_with': 70} |
| legacy edges whose pair is in the logged checks with the same type | 988 |
| legacy checks logged (pairs) | 3277 |
| v2 decided pairs | 3423 |
| both | 3172 |
| v2 only / legacy only | 251 / 105 |
| legacy-only pairs by legacy type | {'none': 77, 'supersedes': 18, 'narrows': 7, 'tension_with': 3} |
| v2-only pairs by final | {'unrelated': 216, 'refines': 27, 'replaces': 4, 'same': 3, 'conflict': 1} |

| legacy \ v2 | same | replaces | refines | conflict | unrelated | review | pending | total |
|---|---|---|---|---|---|---|---|---|
| supersedes | 5 | 40 | 73 | 0 | 276 | 1 | 0 | 395 |
| tension_with | 0 | 0 | 11 | 6 | 50 | 0 | 0 | 67 |
| narrows | 0 | 1 | 334 | 0 | 163 | 0 | 0 | 498 |
| none | 1 | 3 | 228 | 5 | 1975 | 0 | 0 | 2212 |

| legacy \ v2 RAW | same | replaces | refines | conflict | unrelated |
|---|---|---|---|---|---|
| supersedes | 32 | 159 | 101 | 3 | 100 |
| tension_with | 0 | 10 | 16 | 14 | 27 |
| narrows | 21 | 13 | 359 | 2 | 103 |
| none | 13 | 68 | 278 | 19 | 1834 |

| disagreement | n | share of pairs both decided |
|---|---|---|
| legacy `supersedes`, v2 would not hide | 350 | 11.0% |
| v2 would hide (replaces/same), legacy not `supersedes` | 5 | 0.2% |
| v2 would hide, pair never checked by legacy | 7 | n/a |

First row, by v2 guard: {'refines/none': 72, 'same/threshold': 12, 'refines/threshold': 29, 'unrelated/none': 100, 'replaces/threshold': 71, 'same/second_same': 1, 'replaces/section': 16, 'same/matrix': 13, 'replaces/ddagger': 2, 'replaces/matrix': 21, 'replaces/ddagger_attr': 3, 'replaces/dagger': 5, 'conflict/threshold': 1, 'same/same_observation': 1, 'conflict/matrix': 2, 'replaces/precision': 1}

| agent | pairs | same category | share | legacy hides only | v2 hides only |
|---|---|---|---|---|---|
| clio | 3000 | 2198 | 73.3% | 349 | 5 |
| lloyd | 156 | 141 | 90.4% | 1 | 0 |
| zethus | 6 | 6 | 100.0% | 0 | 0 |
| tapio | 5 | 5 | 100.0% | 0 | 0 |
| illmarinen | 5 | 5 | 100.0% | 0 | 0 |

| kind pair (new/old) | pairs | same category | share | legacy hides only | v2 hides only |
|---|---|---|---|---|---|
| observation/observation | 1001 | 818 | 81.7% | 57 | 1 |
| state/state | 335 | 220 | 65.7% | 74 | 0 |
| observation/state | 277 | 204 | 73.6% | 35 | 1 |
| plan/plan | 223 | 174 | 78.0% | 22 | 0 |
| state/observation | 205 | 133 | 64.9% | 32 | 2 |
| unknown/observation | 179 | 142 | 79.3% | 10 | 0 |
| observation/plan | 132 | 84 | 63.6% | 30 | 0 |
| observation/unknown | 115 | 82 | 71.3% | 16 | 0 |
| plan/observation | 110 | 90 | 81.8% | 1 | 0 |
| unknown/state | 88 | 49 | 55.7% | 20 | 0 |
| unknown/plan | 82 | 66 | 80.5% | 7 | 0 |
| state/unknown | 70 | 46 | 65.7% | 9 | 0 |
| state/plan | 68 | 44 | 64.7% | 10 | 1 |
| plan/unknown | 67 | 47 | 70.1% | 9 | 0 |
| unknown/unknown | 55 | 34 | 61.8% | 10 | 0 |
| plan/state | 50 | 40 | 80.0% | 4 | 0 |
| rule/observation | 23 | 20 | 87.0% | 0 | 0 |
| observation/rule | 18 | 12 | 66.7% | 1 | 0 |
| rule/plan | 17 | 10 | 58.8% | 1 | 0 |
| rule/rule | 15 | 8 | 53.3% | 0 | 0 |
| rule/state | 10 | 9 | 90.0% | 0 | 0 |
| plan/rule | 10 | 10 | 100.0% | 0 | 0 |
| rule/unknown | 10 | 7 | 70.0% | 0 | 0 |
| unknown/rule | 6 | 3 | 50.0% | 1 | 0 |
| state/rule | 6 | 3 | 50.0% | 1 | 0 |

| origin pair (new/old) | pairs | same category | share | legacy hides only | v2 hides only |
|---|---|---|---|---|---|
| unspecified/unspecified | 3022 | 2218 | 73.4% | 349 | 5 |
| user_stated/unspecified | 107 | 96 | 89.7% | 1 | 0 |
| user_stated/user_stated | 24 | 24 | 100.0% | 0 | 0 |
| unspecified/user_stated | 19 | 17 | 89.5% | 0 | 0 |

Overall same category: 2355 of 3172 (74.2%). Where at least one side found a relation: 380 of 1197 (31.7%).

### 4b. First week against the later period

| measure | week 1 (to 12-02 14:45) | later (to 12-16 20:00) | total |
|---|---|---|---|
| stores (store_jobs) | 40 | 41 | 81 |
| atoms created | 311 | 379 | 690 |
| decision rows | 1574 | 1889 | 3463 |
| raw / final replaces | 81 / 6 | 183 / 42 | 264 / 48 |
| raw replaces blocked | 92.6% | 77.0% | 81.8% |
| raw / final same | 30 / 4 | 59 / 6 | 89 / 10 |
| raw same blocked | 86.7% | 89.8% | 88.8% |
| raw / final conflict | 25 / 9 | 16 / 3 | 41 / 12 |
| raw conflict blocked | 64.0% | 81.2% | 70.7% |
| rows that went pending | 1 (0.1%) | 71 (3.8%) | 72 (2.1%) |
| same category as legacy | 1089 of 1437 (75.8%) | 1266 of 1735 (73.0%) | 2355 of 3172 (74.2%) |
| agent mix of decision rows | clio 88.6%, lloyd 9.8%, tapio 0.6%, illmarinen 0.6%, zethus 0.3% | clio 97.9%, lloyd 1.3%, zethus 0.7% | clio 93.7%, lloyd 5.2%, zethus 0.5%, tapio 0.3%, illmarinen 0.3% |
| stores with budget exhausted (logged) | 1 of 40 | 2 of 41 | 3 of 81 |

### 4c. Agent coverage per week (stores / atoms)

| agent | 11-25 to 12-02 | 12-02 to 12-09 | 12-09 to 12-16 | 12-16 to 12-16 |
|---|---|---|---|---|
| agent1 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| amphion | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| clio | 33 / 274 | 19 / 175 | 19 / 192 | 0 / 0 |
| eaara | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| illmarinen | 1 / 2 | 0 / 0 | 0 / 0 | 0 / 0 |
| inforge-researcher | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| lloyd | 4 / 31 | 2 / 5 | 0 / 0 | 0 / 0 |
| mimir | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| nels-claude-desktop | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| nels-hermes-agent | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| tapio | 1 / 2 | 0 / 0 | 0 / 0 | 0 / 0 |
| toms-claude-code | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| toms-claude-desktop | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| zethus | 1 / 2 | 0 / 0 | 1 / 7 | 0 / 0 |

Last store before the cut-off, per agent: {'agent1': '2026-03-29', 'nels-hermes-agent': '2026-04-22', 'nels-claude-desktop': '2026-05-04', 'toms-claude-code': '2026-05-08', 'eaara': '2026-05-12', 'toms-claude-desktop': '2026-08-12', 'amphion': '2026-10-20', 'tapio': '2026-11-25', 'illmarinen': '2026-11-25', 'lloyd': '2026-12-04', 'zethus': '2026-12-13', 'clio': '2026-12-16'}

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
| clio | 142 | 97 | 299 | 18 | 85 | 13.3% |
| illmarinen | 1 | 0 | 1 | 0 | 0 | 0.0% |
| lloyd | 10 | 1 | 22 | 1 | 2 | 5.6% |
| tapio | 0 | 0 | 1 | 1 | 0 | 0.0% |
| zethus | 1 | 0 | 5 | 0 | 3 | 33.3% |

| origin class | state | plan | observation | rule | unknown | unknown share |
|---|---|---|---|---|---|---|
| unspecified | 144 | 97 | 312 | 19 | 89 | 13.5% |
| user_stated | 10 | 1 | 16 | 1 | 1 | 3.4% |

| new-atom kind_p | n |
|---|---|
| 0.3 | 5 |
| 0.4 | 18 |
| 0.5 | 67 |
| 0.6 | 90 |
| 0.7 | 92 |
| 0.8 | 101 |
| 0.9 | 317 |

|  | deterministic flag | no deterministic flag |
|---|---|---|
| Jev flag | 0 | 36 |
| no Jev flag | 0 | 654 |

Flags: {'model_ungrounded': 36}

Confidence priors of new atoms now (alpha/beta): {'4/2': 623, '2.5/2': 31, '5/2': 24, '5.07/2.36': 7, '3/2': 5}

Duplicate merges (source_merges) in the window: 8

### 7. Latency and cost

| store_complete timing, ms | n | p50 | p95 | max |
|---|---|---|---|---|
| decompose | 81 | 4543 | 6713 | 9188 |
| embed | 81 | 684 | 1184 | 1417 |
| relations_candidates | 81 | 89 | 194 | 275 |
| relations_classify | 81 | 501 | 1060 | 2518 |
| relations_pairs | 81 | 1040 | 2075 | 2262 |
| persist | 81 | 162 | 325 | 452 |
| sum of parts | 81 | 7130 | 10838 | 14114 |
| relations total | 81 | 1678 | 3199 | 3477 |

| store_jobs created to completed, s | n | p50 | p95 | max | mean atoms |
|---|---|---|---|---|---|
| before shadow (2026-11-23 to 11-25 12:03), no check | 17 | 3.94 | 8.66 | 12.58 | 7.4 |
| shadow | 81 | 6.97 | 10.52 | 13.67 | 8.5 |

| measure | value |
|---|---|
| pair-call latency ms n/p50/p95/max | (3463, 288, 370, 2110) |
| pair calls recorded / OpenRouter requests logged | 3463 / 4513 |
| OpenRouter requests per store | 55.7 |
| pair-call cost, window | $0.1254 |
| pair-call cost per 1,000 stores | $1.55 |
| legacy Haiku calls / input / output tokens | 3278 / 2000959 / 291655 |

### 8. Backfill tables

- `repair_dates_2026_12`: rows 13148, applied 13148, reverted 0, applied 2026-11-25 11:56:22 to 2026-11-25 11:56:22 UTC
- `repair_time_2026_12`: rows 152, applied 152, reverted 0, applied 2026-11-25 11:56:45 to 2026-11-25 11:56:45 UTC
- `repair_kind_2026_12`: rows 9117, applied 9117, reverted 0, applied 2026-11-25 12:01:58 to 2026-11-25 12:01:58 UTC
- legacy `supersedes` edges re-decided: 15 of 207 tagged legacy_lifecycle

### Boundary pairs (Phase 3 seeds): 20 closest to a relation threshold

| decision id | kind pair | origin pair | raw | final | distance |
|---|---|---|---|---|---|
| 2e0c853a-8db1-4fc8-9ab2-b97d202f277d | observation/observation | unspecified/unspecified | replaces | unrelated | 0.000 |
| 6f39bf0f-121f-4ce1-92b6-69691e071797 | state/state | unspecified/unspecified | replaces | unrelated | 0.000 |
| beea3f51-e74b-42e5-8b21-3841c6875274 | observation/state | unspecified/unspecified | replaces | replaces | 0.000 |
| e9d078d8-bef8-47b2-ac58-21919841f23b | state/observation | unspecified/unspecified | replaces | replaces | 0.000 |
| fe652750-914c-4a38-855f-2ceab38cccf8 | observation/observation | unspecified/unspecified | conflict | conflict | 0.000 |
| 0d89a2c0-67bf-4377-92bc-d59926c155eb | observation/observation | unspecified/unspecified | replaces | unrelated | 0.010 |
| 246bc69d-5f40-423a-a259-498da9d601ab | observation/plan | unspecified/unspecified | replaces | unrelated | 0.010 |
| 2938b5de-0103-4986-ad7c-233f802dba08 | observation/observation | unspecified/unspecified | conflict | unrelated | 0.010 |
| 677353bd-6a52-4ac2-8703-9646c921e503 | observation/observation | unspecified/unspecified | conflict | unrelated | 0.010 |
| 6c184260-a960-4bd9-a013-6668fc3c96dc | unknown/unknown | unspecified/unspecified | replaces | unrelated | 0.010 |
| 7e3a6fd2-d1f7-4b48-b8c5-e0d126a9174d | observation/state | unspecified/unspecified | replaces | replaces | 0.010 |
| 8cbdde60-9f81-46f4-8ff3-f0b012e8478e | observation/state | unspecified/unspecified | replaces | replaces | 0.010 |
| a6a08348-850a-4f88-bf15-b337621dd0d0 | observation/observation | unspecified/unspecified | conflict | conflict | 0.010 |
| dea6bcad-b8af-4ac9-8b85-499faffa4945 | state/state | unspecified/unspecified | replaces | unrelated | 0.010 |
| 004efc8c-e9bd-499f-ae72-0fbf1c408a3a | state/state | unspecified/unspecified | replaces | replaces | 0.020 |
| 6a94839c-6334-4137-9fb9-5a74e1c2e377 | state/state | unspecified/unspecified | replaces | replaces | 0.020 |
| 7bbc207f-3435-4e26-883a-fe57a744c9b8 | observation/state | unspecified/unspecified | replaces | replaces | 0.020 |
| c095fb01-dc21-4ca0-91e9-2366a977c6bc | state/state | unspecified/unspecified | replaces | replaces | 0.020 |
| 99e40e70-f78f-4f0c-a854-ba6b4e1fa96e | unknown/state | unspecified/unspecified | same | unrelated | 0.020 |
| b846f030-7879-492a-9829-9f24cdc51c71 | state/observation | unspecified/unspecified | conflict | unrelated | 0.020 |

## Verdict tables (judge: Claude)

Scored 256; skipped 3; blank 0.

### v2 final relation (rows) against the verdict (columns)

| v2 final relation | same | replaces | refines | conflict | unrelated |
|---|---|---|---|---|---|
| same | 9 | 0 | 0 | 0 | 0 |
| replaces | 0 | 43 | 0 | 0 | 4 |
| refines | 3 | 2 | 11 | 0 | 6 |
| conflict | 1 | 2 | 0 | 4 | 5 |
| unrelated | 28 | 65 | 14 | 0 | 59 |
| possibly_same | 0 | 0 | 0 | 0 | 0 |
| possibly_replaces | 0 | 0 | 0 | 0 | 0 |
| possibly_conflict | 0 | 0 | 0 | 0 | 0 |
| review | 0 | 0 | 0 | 0 | 0 |

| relation | precision | recall (sample only) |
|---|---|---|
| same | 9/9 (100%) | 9/41 (22%) |
| replaces | 43/47 (91%) | 43/112 (38%) |
| refines | 11/22 (50%) | 11/25 (44%) |
| conflict | 4/12 (33%) | 4/4 (100%) |
| unrelated | 59/166 (36%) | 59/74 (80%) |

### raw model choice (rows) against the verdict (columns)

| raw model choice | same | replaces | refines | conflict | unrelated |
|---|---|---|---|---|---|
| same | 36 | 2 | 6 | 0 | 5 |
| replaces | 0 | 103 | 6 | 0 | 36 |
| refines | 1 | 2 | 11 | 0 | 7 |
| conflict | 3 | 5 | 2 | 4 | 8 |
| unrelated | 1 | 0 | 0 | 0 | 18 |

| relation | precision | recall (sample only) |
|---|---|---|
| same | 36/49 (73%) | 36/41 (88%) |
| replaces | 103/145 (71%) | 103/112 (92%) |
| refines | 11/21 (52%) | 11/25 (44%) |
| conflict | 4/22 (18%) | 4/4 (100%) |
| unrelated | 18/19 (95%) | 18/74 (24%) |

### Threshold tradeoffs (one at a time, the others as deployed)

**replaces**

| threshold | wrong replaces | wrong same | correct | correct lost | moved to review |
|---|---|---|---|---|---|
| 0.50 | 11 | 0 | 121 | 40 | 1 |
| 0.55 | 10 | 0 | 117 | 40 | 0 |
| 0.60 | 9 | 0 | 112 | 40 | 0 |
| 0.65 | 9 | 0 | 106 | 40 | 0 |
| 0.70 | 8 | 0 | 99 | 40 | 0 |
| 0.75 | 7 | 0 | 93 | 40 | 0 |
| 0.80 (current) | 4 | 0 | 86 | 40 | 0 |
| 0.85 | 4 | 0 | 74 | 52 | 0 |
| 0.90 | 4 | 0 | 62 | 64 | 0 |
| 0.95 | 3 | 0 | 52 | 74 | 0 |

No value reaches zero wrong replaces and zero wrong same.

**same**

| threshold | wrong replaces | wrong same | correct | correct lost | moved to review |
|---|---|---|---|---|---|
| 0.50 | 4 | 1 | 95 | 40 | 0 |
| 0.55 | 4 | 0 | 94 | 40 | 0 |
| 0.60 | 4 | 0 | 94 | 40 | 0 |
| 0.65 | 4 | 0 | 93 | 40 | 0 |
| 0.70 | 4 | 0 | 92 | 40 | 0 |
| 0.75 | 4 | 0 | 87 | 40 | 0 |
| 0.80 | 4 | 0 | 87 | 40 | 0 |
| 0.85 (current) | 4 | 0 | 86 | 40 | 0 |
| 0.90 | 4 | 0 | 85 | 41 | 0 |
| 0.95 | 4 | 0 | 82 | 44 | 0 |

No value reaches zero wrong replaces and zero wrong same.

**conflict**

| threshold | wrong replaces | wrong same | correct | correct lost | moved to review |
|---|---|---|---|---|---|
| 0.40 | 4 | 0 | 86 | 40 | 0 |
| 0.45 | 4 | 0 | 86 | 40 | 0 |
| 0.50 | 4 | 0 | 86 | 40 | 0 |
| 0.55 | 4 | 0 | 86 | 40 | 0 |
| 0.60 (current) | 4 | 0 | 86 | 40 | 0 |
| 0.65 | 4 | 0 | 85 | 41 | 0 |
| 0.70 | 4 | 0 | 85 | 41 | 0 |
| 0.75 | 4 | 0 | 85 | 41 | 0 |
| 0.80 | 4 | 0 | 85 | 41 | 0 |

No value reaches zero wrong replaces and zero wrong same.

**refines**

| threshold | wrong replaces | wrong same | correct | correct lost | moved to review |
|---|---|---|---|---|---|
| 0.30 | 4 | 0 | 85 | 41 | 0 |
| 0.40 | 4 | 0 | 86 | 40 | 0 |
| 0.50 (current) | 4 | 0 | 86 | 40 | 0 |
| 0.60 | 4 | 0 | 86 | 40 | 0 |
| 0.70 | 4 | 0 | 83 | 43 | 0 |
| 0.80 | 4 | 0 | 85 | 44 | 0 |

No value reaches zero wrong replaces and zero wrong same.

**kind**

| threshold | wrong replaces | wrong same | correct | correct lost | moved to review |
|---|---|---|---|---|---|
| 0.40 | 4 | 0 | 86 | 40 | 0 |
| 0.50 | 4 | 0 | 86 | 40 | 0 |
| 0.60 (current) | 4 | 0 | 86 | 40 | 0 |
| 0.70 | 4 | 0 | 72 | 54 | 0 |
| 0.80 | 3 | 0 | 67 | 59 | 0 |

No value reaches zero wrong replaces and zero wrong same.

### Errors

| cause | n |
|---|---|
| guard threshold | 53 |
| model | 43 |
| matrix cell | 22 |
| guard ddagger_attr | 4 |
| guard section | 3 |
| guard dagger | 2 |
| guard second_same | 2 |
| guard same_observation | 1 |

| pair_id | final | raw | verdict | cause | guard | kinds | origins | precisions | p(raw) |
|---|---|---|---|---|---|---|---|---|---|
| e5e01540-d779-4e7d-b157-0d5f23f462aa | conflict | conflict | replaces | model | - | observation/state | unspecified/unspecified | day/day | 0.83 |
| efe6ec99-e094-4486-9a3e-1bae78907f81 | conflict | conflict | replaces | model | - | observation/observation | unspecified/unspecified | day/day | 0.91 |
| a6a08348-850a-4f88-bf15-b337621dd0d0 | conflict | conflict | same | model | - | observation/observation | unspecified/unspecified | day/day | 0.61 |
| 3b256824-61a3-42ed-bfa3-d88555aea92a | conflict | conflict | unrelated | model | - | observation/observation | unspecified/unspecified | day/day | 0.69 |
| 3f4cfda5-dc78-4464-a252-d321dbfc79fc | conflict | conflict | unrelated | model | - | observation/state | unspecified/unspecified | day/day | 0.82 |
| 7fa58cd6-571c-43c5-b7f7-e56c7f8613c4 | conflict | conflict | unrelated | model | - | observation/state | unspecified/unspecified | day/day | 0.74 |
| d4e1dc9d-f254-4059-bad8-78bf31f3b031 | conflict | conflict | unrelated | model | - | observation/observation | unspecified/unspecified | day/day | 0.91 |
| fe652750-914c-4a38-855f-2ceab38cccf8 | conflict | conflict | unrelated | model | - | observation/observation | unspecified/unspecified | day/day | 0.60 |
| d8cc7e14-711f-4478-ada1-038bb14584c6 | refines | refines | replaces | model | - | observation/plan | unspecified/unspecified | day/day | 0.51 |
| f009c80b-da6d-4f64-a7e6-0b234d27940f | refines | refines | replaces | model | - | observation/observation | unspecified/unspecified | day/day | 0.62 |
| 704d8a89-787d-429b-a83f-fd94921c6f61 | refines | refines | same | model | - | state/state | unspecified/unspecified | day/day | 0.84 |
| 87944681-966d-4b15-ad7f-e6b51310d56d | refines | same | same | guard second_same | second_same | observation/observation | unspecified/unspecified | day/day | 0.94 |
| 88a340f5-a2b9-4fc9-8b54-1c03db63d743 | refines | same | same | guard second_same | second_same | state/state | unspecified/unspecified | day/day | 0.98 |
| 17c3ea0e-0100-4f97-945f-999b9dc76904 | refines | refines | unrelated | model | - | rule/unknown | unspecified/unspecified | day/day | 0.90 |
| 774b871a-7cca-4222-af06-dae17d805364 | refines | refines | unrelated | model | - | unknown/plan | unspecified/unspecified | day/day | 0.94 |
| 80c9f8cb-ec9b-4c5b-916f-29b76310bb63 | refines | refines | unrelated | model | - | observation/state | unspecified/unspecified | day/day | 0.71 |
| c0f92be7-3fb6-4230-8871-1f1dfcb33750 | refines | refines | unrelated | model | - | observation/observation | unspecified/unspecified | day/year | 0.78 |
| cd87cf11-6438-4873-bf3b-b27c8d6e0e8e | refines | refines | unrelated | model | - | plan/plan | unspecified/unspecified | day/day | 0.86 |
| ddc9049c-9e81-41e1-b840-75fdd73ff779 | refines | refines | unrelated | model | - | unknown/observation | unspecified/unspecified | day/day | 0.75 |
| 0a1732be-5728-4ddd-a3d2-6cdffd186f98 | replaces | replaces | unrelated | model | - | plan/plan | unspecified/unspecified | day/day | 0.99 |
| 1fc0390b-9be5-4042-b2da-8171ceae1174 | replaces | replaces | unrelated | model | - | plan/plan | unspecified/unspecified | day/day | 0.97 |
| 4ba19892-2f8a-48f7-affd-0bb9c2c5f695 | replaces | replaces | unrelated | model | - | plan/plan | unspecified/unspecified | day/day | 0.98 |
| bfb045f5-b203-4205-979d-7b3a7ebde22d | replaces | replaces | unrelated | model | - | state/plan | unspecified/unspecified | day/day | 0.92 |
| 0f1ceac6-ff82-4865-a6f3-773f309ab5bd | unrelated | replaces | refines | model | matrix | plan/unknown | unspecified/unspecified | day/day | 0.68 |
| 21282e3a-c6dd-4d88-a43d-cf98dd7cb735 | unrelated | same | refines | model | matrix | observation/plan | unspecified/unspecified | month/day | 0.42 |
| 3a750446-4e78-45db-b082-7a41957c07b6 | unrelated | same | refines | model | matrix | state/plan | unspecified/unspecified | day/day | 0.57 |
| 5a94fd60-b275-493b-853a-756e592029d9 | unrelated | same | refines | model | matrix | observation/plan | unspecified/unspecified | month/day | 0.43 |
| 65667c01-47bf-427b-9874-6cb8c422bf57 | unrelated | replaces | refines | model | matrix | observation/unknown | unspecified/unspecified | day/day | 0.69 |
| 6714c6e7-bcb6-4413-9880-a87360075037 | unrelated | replaces | refines | model | threshold | state/plan | unspecified/unspecified | day/day | 0.38 |
| 72bd7dcf-5ad2-4e01-8eb0-d9b6f596442b | unrelated | replaces | refines | model | threshold | state/plan | unspecified/unspecified | day/day | 0.75 |
| 9a5baac6-dd40-4906-a638-bfa3b761d630 | unrelated | same | refines | model | matrix | rule/observation | unspecified/unspecified | day/day | 0.56 |
| a3f8c71e-d0e3-4bf1-8e6c-c1c6c5648535 | unrelated | same | refines | model | matrix | unknown/state | unspecified/unspecified | day/month | 0.43 |
| a55bcd16-0846-4c2e-a65c-602d2d29aa2a | unrelated | same | refines | model | matrix | rule/state | unspecified/unspecified | day/day | 0.75 |
| b0ff1f7a-5d55-4eda-a502-97cd7d441335 | unrelated | conflict | refines | model | matrix | plan/plan | unspecified/unspecified | day/day | 0.53 |
| e81eb299-46a7-453c-8672-c802c17a19d7 | unrelated | replaces | refines | model | matrix | plan/unknown | unspecified/unspecified | day/day | 0.47 |
| ea9404b2-faeb-46f3-bf90-83d26386d548 | unrelated | conflict | refines | model | threshold | observation/state | unspecified/unspecified | day/day | 0.51 |
| fb9bd058-806a-453e-ad5e-b77258522e23 | unrelated | replaces | refines | model | matrix | plan/unknown | unspecified/unspecified | day/day | 0.50 |
| 02caa00e-77fe-435a-b7d0-b4974db3749f | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.44 |
| 0560200c-7177-4710-8bfc-2fb115a985c9 | unrelated | replaces | replaces | guard section | section | observation/observation | unspecified/unspecified | day/day | 0.69 |
| 126e4e4f-f6cc-4e93-887a-dded0d557ac4 | unrelated | replaces | replaces | matrix cell | matrix | unknown/state | unspecified/unspecified | day/day | 0.42 |
| 13a17c02-77e4-43cf-84eb-01bbaaafb5f5 | unrelated | replaces | replaces | guard ddagger_attr | ddagger_attr | state/observation | unspecified/unspecified | day/day | 0.67 |
| 154c72b7-8e95-4f20-b9e2-8dadc0ed6ba3 | unrelated | replaces | replaces | guard section | section | observation/observation | unspecified/unspecified | day/day | 0.58 |
| 177fd7b2-41ab-4663-9be3-ac1d34158f79 | unrelated | conflict | replaces | model | matrix | observation/plan | unspecified/unspecified | day/day | 0.32 |
| 19e9eecd-6d86-4d22-9228-f80948df0915 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.68 |
| 1c5c146d-e37b-452a-8f1a-4cced13426dd | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.45 |
| 1c7c0d38-8c23-41bd-b7bf-7d676b3aea78 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.74 |
| 1e55504e-fb67-4c64-a9b0-303184ef2204 | unrelated | replaces | replaces | guard section | section | observation/observation | unspecified/unspecified | day/day | 0.61 |
| 2322fbfc-0c5a-46e6-9c59-31f9aeae4734 | unrelated | replaces | replaces | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.36 |
| 246bc69d-5f40-423a-a259-498da9d601ab | unrelated | replaces | replaces | guard threshold | threshold | observation/plan | unspecified/unspecified | day/day | 0.79 |
| 2aa85903-16f5-4763-8beb-9f8a571987b4 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.58 |
| 2fabde56-26b0-4e89-8726-fa90e53800bc | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.69 |
| 3193d111-5847-4144-be7c-c80689193ec7 | unrelated | same | replaces | model | matrix | plan/unknown | unspecified/unspecified | day/day | 0.44 |
| 32fd6d9e-7bb4-4df6-8d9e-65ee292403bd | unrelated | replaces | replaces | guard ddagger_attr | ddagger_attr | observation/state | user_stated/unspecified | day/day | 0.85 |
| 348dce5a-afcc-4080-b19b-093e5b157850 | unrelated | conflict | replaces | model | threshold | observation/observation | unspecified/unspecified | day/day | 0.31 |
| 37a789f6-cc0e-4aa5-9718-ee10f4f10623 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.35 |
| 37c58429-077e-4c65-bacc-06c6e74dcd8a | unrelated | replaces | replaces | guard threshold | threshold | observation/plan | unspecified/unspecified | day/day | 0.53 |
| 3c8deccd-acbb-43af-9284-660f03df86a8 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.52 |
| 49b4fbc7-415f-4c0b-bfcd-17cb7788478c | unrelated | replaces | replaces | matrix cell | matrix | unknown/unknown | unspecified/unspecified | day/day | 0.45 |
| 4bb0b256-773a-4a8e-bc0f-04168f934e2f | unrelated | replaces | replaces | guard threshold | threshold | observation/plan | unspecified/unspecified | day/day | 0.55 |
| 4d94cc9c-1dd9-43e4-a21c-d518bc31d795 | unrelated | replaces | replaces | guard dagger | dagger | state/state | unspecified/unspecified | day/day | 0.83 |
| 50e2a936-d607-4792-985c-70d36cdc68c8 | unrelated | replaces | replaces | guard threshold | threshold | plan/plan | unspecified/unspecified | day/day | 0.60 |
| 56c57b5d-863e-4331-8fcd-37283176925e | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.70 |
| 5b0815c4-3aea-4f09-9986-5ebed08ab416 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.62 |
| 615f338b-b372-4bba-ae43-eaab56cfe781 | unrelated | replaces | replaces | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.76 |
| 6333ffef-390a-49b3-a0f4-1eb1fcbbb322 | unrelated | conflict | replaces | model | matrix | unknown/observation | unspecified/unspecified | day/day | 0.45 |
| 6347a685-14fe-4025-a4b1-061da7f25523 | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.75 |
| 6507d884-2359-45ed-a46f-4f362824fe20 | unrelated | replaces | replaces | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.55 |
| 664ea990-5e33-49f7-b82d-2398666a5046 | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.68 |
| 6c184260-a960-4bd9-a013-6668fc3c96dc | unrelated | replaces | replaces | matrix cell | matrix | unknown/unknown | unspecified/unspecified | day/day | 0.79 |
| 6f39bf0f-121f-4ce1-92b6-69691e071797 | unrelated | replaces | replaces | guard dagger | dagger | state/state | unspecified/unspecified | day/day | 0.80 |
| 747a1127-8edc-47bf-980d-fb59dc04c563 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.61 |
| 8258c84b-f3c4-4b3b-a87b-aaee7864fe04 | unrelated | replaces | replaces | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.65 |
| 9219e0c3-61e6-4d32-90bf-e80dd69524bd | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.41 |
| 9941abe2-584e-457c-8c12-ea909ff97eaa | unrelated | same | replaces | model | matrix | observation/plan | unspecified/unspecified | day/day | 0.36 |
| a0da3b2c-4eb8-4184-8bfa-c37447382be0 | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.70 |
| a6fc7720-3f20-432b-ab8e-b820c40ed671 | unrelated | replaces | replaces | matrix cell | matrix | plan/observation | unspecified/unspecified | day/day | 0.32 |
| aae72a52-33e3-492d-bef7-b65e4e118dad | unrelated | replaces | replaces | guard ddagger_attr | ddagger_attr | observation/state | unspecified/unspecified | day/day | 0.60 |
| ad2f032d-f366-4c57-a796-63b53601b03b | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.71 |
| ada07be8-9454-49de-a578-c61f8391698d | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.57 |
| b6113733-c239-47cd-9d43-f6d8f6323838 | unrelated | replaces | replaces | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.66 |
| b9f69607-addb-4043-9c1a-28bc0fa9cc0c | unrelated | replaces | replaces | matrix cell | matrix | unknown/state | unspecified/unspecified | day/day | 0.55 |
| bb00f6d5-99ac-4c96-9942-0ec6a8ecd8b6 | unrelated | replaces | replaces | guard threshold | threshold | observation/observation | unspecified/unspecified | day/day | 0.75 |
| bb80c864-9fe5-40fa-a2a4-9131ad9158ac | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.65 |
| bf80e1d9-309f-4192-b0b5-fd60888f50fe | unrelated | replaces | replaces | matrix cell | matrix | unknown/state | unspecified/unspecified | day/day | 0.43 |
| c158fc5e-a583-468a-a337-4f8afcfafa16 | unrelated | replaces | replaces | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.52 |
| ce62aadd-c054-4322-9db0-d7e9f38a2749 | unrelated | replaces | replaces | matrix cell | matrix | unknown/observation | unspecified/unspecified | day/day | 0.48 |
| cf1fd115-f63d-4828-aa7b-a5a96e8406f6 | unrelated | replaces | replaces | matrix cell | matrix | unknown/observation | unspecified/unspecified | day/day | 0.49 |
| d48eda2c-b900-497c-9c4f-bb845f8a2ab4 | unrelated | replaces | replaces | guard threshold | threshold | plan/plan | unspecified/unspecified | day/day | 0.49 |
| d647faa7-c8a1-4c97-9ea0-70bb9beb3b78 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.61 |
| d789c58b-1742-41bc-b8f1-36a080049b9b | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.70 |
| d8425a7f-d512-47e8-a73d-48ce06407cd9 | unrelated | replaces | replaces | guard threshold | threshold | observation/state | unspecified/unspecified | day/day | 0.75 |
| d8a68cb5-64ed-4527-87a2-7f0d3313eb64 | unrelated | replaces | replaces | matrix cell | matrix | unknown/observation | unspecified/unspecified | day/day | 0.43 |
| dc5f989f-6a64-4eb1-8444-7c117805113b | unrelated | replaces | replaces | guard threshold | threshold | observation/plan | unspecified/unspecified | day/day | 0.54 |
| df8a22c4-ccdd-477d-9a79-109562be387e | unrelated | replaces | replaces | guard ddagger_attr | ddagger_attr | observation/state | unspecified/unspecified | day/day | 0.86 |
| dfa95e5e-8a1f-4ab0-86c2-d38fb44491eb | unrelated | replaces | replaces | guard threshold | threshold | state/observation | unspecified/unspecified | day/day | 0.74 |
| e1b8ae63-c6d7-4724-802f-9370134b6bd2 | unrelated | replaces | replaces | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.75 |
| e591a9ab-22bc-4d67-9f43-746ccd756db7 | unrelated | replaces | replaces | matrix cell | matrix | unknown/plan | unspecified/unspecified | day/day | 0.53 |
| f669977f-7a34-4846-8f60-335b64665871 | unrelated | replaces | replaces | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.65 |
| f86451ca-bcc9-48d6-9b60-4cdc69830b38 | unrelated | replaces | replaces | guard threshold | threshold | observation/plan | unspecified/unspecified | day/day | 0.61 |
| fb075cbc-e2bb-4a4d-9d17-eade665558a1 | unrelated | replaces | replaces | guard threshold | threshold | observation/plan | unspecified/unspecified | day/day | 0.61 |
| fb3785ec-f306-4c92-87d8-e3fbe490f364 | unrelated | replaces | replaces | guard threshold | threshold | observation/plan | unspecified/unspecified | day/day | 0.77 |
| ffb6cc7a-7651-4f2d-bf60-9ef4d1367be6 | unrelated | replaces | replaces | guard threshold | threshold | observation/plan | unspecified/unspecified | day/day | 0.57 |
| 013b6200-0f16-4f5d-a2a2-dce7d85ab5d8 | unrelated | same | same | guard threshold | threshold | plan/plan | unspecified/unspecified | day/day | 0.66 |
| 08d04584-0386-4aa9-a7e0-975b79ed04f5 | unrelated | same | same | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.72 |
| 130cd525-71ab-4a1e-975c-aec8ecce11a7 | unrelated | same | same | matrix cell | matrix | state/observation | unspecified/unspecified | day/day | 0.79 |
| 154d5ebe-f9a9-481b-961b-fb18368a6f01 | unrelated | same | same | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.71 |
| 2c61c9e4-e525-4393-8443-4de8716a6577 | unrelated | same | same | matrix cell | matrix | unknown/unknown | unspecified/unspecified | day/day | 0.73 |
| 3b2b26e4-67d4-4c35-b63d-4d2ec5aa144f | unrelated | same | same | guard threshold | threshold | plan/plan | unspecified/unspecified | day/day | 0.73 |
| 47183519-220c-473a-ba2b-252d3b636fe0 | unrelated | same | same | guard threshold | threshold | observation/observation | unspecified/unspecified | day/day | 0.53 |
| 5c1712f1-3afe-48f7-b56d-582e0ede1f00 | unrelated | same | same | matrix cell | matrix | state/unknown | unspecified/unspecified | day/day | 0.47 |
| 60f7392e-7b25-42f5-8ff7-09d485bfe198 | unrelated | same | same | guard same_observation | same_observation | observation/observation | unspecified/unspecified | day/day | 0.67 |
| 623b4a47-2620-43ee-92b5-2169588f09c7 | unrelated | unrelated | same | model | - | observation/observation | unspecified/unspecified | day/day | 0.52 |
| 72f63fcd-3514-4e9f-b8a7-4bc7e74fcdc2 | unrelated | conflict | same | model | matrix | plan/plan | unspecified/unspecified | day/day | 0.63 |
| 83b9b984-8576-4d45-ba05-39e4677abf40 | unrelated | same | same | matrix cell | matrix | state/observation | unspecified/unspecified | day/day | 0.90 |
| 84e769cd-0e4c-4154-91e7-7e46c7466ef0 | unrelated | same | same | matrix cell | matrix | observation/state | unspecified/unspecified | day/day | 0.59 |
| 8fc083f8-fdea-4a97-8353-db4d3016b6e9 | unrelated | same | same | matrix cell | matrix | state/rule | unspecified/unspecified | day/day | 0.98 |
| 98e761db-7404-4adc-8a2f-15a3a9c0581e | unrelated | same | same | matrix cell | matrix | state/unknown | unspecified/unspecified | day/day | 0.46 |
| 9baaf1cf-1365-4c9d-b647-a5ab43bcd9ea | unrelated | same | same | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.73 |
| 9ffc0064-7190-484e-b2b7-08574fcad3d5 | unrelated | same | same | matrix cell | matrix | plan/observation | unspecified/unspecified | day/day | 0.79 |
| a1785902-d111-42df-8fc2-1bc92fdc5aea | unrelated | same | same | guard threshold | threshold | plan/plan | unspecified/unspecified | day/day | 0.82 |
| a38a4fb9-dfe8-4515-91a4-9b8be5952a3d | unrelated | same | same | matrix cell | matrix | plan/unknown | unspecified/unspecified | day/day | 0.41 |
| a6862270-8608-4549-bb49-aa2b943a9e4a | unrelated | same | same | matrix cell | matrix | state/observation | unspecified/unspecified | day/day | 0.60 |
| a81388a3-e0eb-447f-8d81-027df8f16f41 | unrelated | same | same | guard threshold | threshold | plan/plan | unspecified/unspecified | day/day | 0.48 |
| b846f030-7879-492a-9829-9f24cdc51c71 | unrelated | conflict | same | model | threshold | state/observation | unspecified/unspecified | day/day | 0.58 |
| bd1a4c36-b17a-4b3d-9ce4-a1892cf1fd7e | unrelated | same | same | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.46 |
| d46ad84e-68b9-4f48-899d-2eed5f53f105 | unrelated | same | same | guard threshold | threshold | plan/plan | unspecified/unspecified | day/day | 0.74 |
| d9c49638-751b-401f-9a78-0aaaa341bdec | unrelated | same | same | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.61 |
| e02faa20-0436-4196-b3e0-a7c5197ad3de | unrelated | same | same | guard threshold | threshold | state/state | unspecified/unspecified | day/day | 0.43 |
| e96304da-f0f9-48d8-8202-b315ef80ec56 | unrelated | same | same | matrix cell | matrix | observation/state | unspecified/unspecified | day/day | 0.91 |
| ec70517d-0ee9-4c05-9d3a-79893b410fcc | unrelated | same | same | matrix cell | matrix | rule/plan | unspecified/unspecified | day/day | 0.68 |

### Sample size

- `replaces`: 47 judged decisions.

- `same`: 9 judged decisions. Fewer than 30: a threshold tuned on these is noise.

- `conflict`: 12 judged decisions. Fewer than 30: a threshold tuned on these is noise.

