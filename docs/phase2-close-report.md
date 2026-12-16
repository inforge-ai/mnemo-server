# Phase 2 close report (2026-12-16)

Spec: docs/mnemo-v2-phase2-close-spec.md, with Tom's decisions of 2026-12-16 (matrix rule, solo test runs, port to Tailscale). Full tables: docs/phase2-shadow-report-2.md.

**1. Data.**
- **Cut-off:** 2026-12-16 20:00 UTC. **Window:** from 2026-11-25 12:03 UTC, 21.3 days. The log extract covers the whole window; no interval was lost.
- **Pairs decided:** 3,423 distinct (3,463 rows).
- **Judged:** 259, blind, judge Claude. Verdict file sha256 `63c4b1e9…e7ac2`, taken before unblinding.
- **Skipped:** 3 (old atom misdated 2024). **Scored:** 256.
- **Unjudgeable:** 40 rows whose new atom the legacy dedup had merged.

**2. Rule.**

| | P_raw | P_final | L | P_raw weighted |
|---|---|---|---|---|
| replaces | 103/145 = 0.710 | 43/47 = 0.915 | 60/103 = 0.583 | 0.667 |
| same | 0.735 | 9/9 | 0.750 | 0.712 |
| conflict | 0.182 | 4/12 | 0.000 | 0.098 |

- **Branch A**, applied on the population-weighted P_raw (Tom). Every acted pair was judged but only 98 of the 216 blocked raw-`replaces` pairs were, so the unweighted 0.710 overstates P_raw.
- **Consequence:** the as-built matrix stays, relations stay advisory links, and hiding by model decision is off the table.
- The simple rule is built and selectable (`MNEMO_RELATION_DECISION_RULE=simple`); the matrix is the default.

**3. Wrong at current thresholds (judged pairs).**
- Matrix, as recorded: 4 wrong `replaces` of 47 (all plan/plan or state/plan, p ≥ 0.92) and 0 wrong `same` of 9.
- The simple rule would give 7 of 53 and 0 of 12.
- No threshold was tuned.

**4. What is live: unchanged. Not deployed.**
- **Production:** `0.2.0+9f72c42`, schema `011_relations`, `MNEMO_RELATION_MODE=shadow`, legacy detector on, 0.97 dedup on, hide-superseded false. Migration 013 is not applied.
- **Why:** Tom's gate. `rescheduled_plan` still fails 5/5 under the matrix rule. The model's raw choice is `conflict` (p 0.60, `replaces` 0.40) for a plan moved to a new date, so no rule turns it into `replaces`.
- **Branch `v2/phase2-close`, solo runs, matrix rule:**
  - Unit suite: 926 passed.
  - Live fixtures: 115 passed, 11 xfailed, 21 failed:
    - `rescheduled_plan` 5/5;
    - `calculation_vs_measurement` 5/5 (raw `conflict` at p 0.49, below 0.60);
    - `attribution_no_label` 5/5 (decomposer output; the close did not touch decomposition);
    - `duplicate_independent` 4/5 XPASS (now strict=false);
    - `planned_then_done` 2/5 (simple-rule behaviour, now xfail under the matrix).
  - `older_over_newer` passes 5/5 under the matrix.
- **Not done:** the port change (item 4 of Tom's note), which needs a container recreate, so it waited with the deploy.

**5. Who is writing (stores / atoms per week).**

| agent | 11-25 to 12-02 | 12-02 to 12-09 | 12-09 to 12-16 | last store |
|---|---|---|---|---|
| clio | 33 / 274 | 19 / 175 | 19 / 192 | 12-16 |
| lloyd | 4 / 31 | 2 / 5 | 0 | 12-04 |
| zethus | 1 / 2 | 0 | 1 / 7 | 12-13 |
| tapio, illmarinen | 1 / 2 each | 0 | 0 | 11-25 |

The other 9 agents have not stored since October or earlier.

**6. Cost and latency.**
- Pair calls cost $0.125 in the window, $1.55 per 1,000 stores.
- The relation step adds 1,678 ms at p50 and 3,199 ms at p95 to a 7.0 s store (p50).
- Per-atom calls are not measured: `decision_calls` is in migration 013, which is not deployed.

**7. Removed on the branch.**
- The 0.97 write-time dedup and its Bayesian merge on store.
- Migration 012 (`kind_probs`) and the 8.3b scripts.
- The marginal kind rule.
- The `state_rule_symmetric` matrix and the G3 replay script.

Kept: `consolidation.py` and the as-built matrix. Added:
- the simple rule, annotate mode and the `possibly_*` labels;
- recall annotations;
- migration 013 (`atom_status_events`, `store_timings`, `decision_calls`);
- the `store_failures` 30-day expiry (in code, so not running until deployed);
- `.gitattributes`.

`docs/mnemo-v2-phas1-spec.md` has no correctly named twin, so it stays.

**8. Safety items, and open items for Tom.**
- **Backups, live:** nightly at 03:17 UTC by the host crontab (`scripts/backup/nightly_backup.sh`), keeping 7 daily, 4 weekly and 12 monthly. The embedding column is excluded, and the dump and the atoms COPY share one snapshot.
- **Restore test, 2026-12-16:**
  - All 29 tables matched production exactly (atoms 13,859; edges 34,353; relation_decisions 3,478).
  - All 40 foreign keys and every index were valid.
  - Embeddings come back NULL by design.
  - The scratch DB was dropped afterwards.
- **Clients:**
  - Clio connects from solinet-core over Tailscale (100.79.59.23).
  - The desktop MCP connects from solitonmathspc over Tailscale (100.83.65.38).
  - The Hermes agents and Claude Code are on the host, via `inforge-ops`, which resolves to 127.0.1.1.
  - One public probe was seen in 30 days.
  - So localhost-only would break Clio. The bind that works is `127.0.0.1`, `127.0.1.1` and `100.85.158.33`.

Open items for Tom:
1. An off-host, encrypted backup destination and key.
2. The deploy gate. Either accept `rescheduled_plan` (and `calculation_vs_measurement`) as model limits, xfail them and deploy annotate as specified, or hold.
3. The port bind above, to be applied with the deploy (one compose change and a recreate).
4. `attribution_no_label` fails 5/5 in the decomposer; this is outside the close's scope.

**9. Phase 3 seed pairs** (judged disagreements, closest to the threshold of their raw choice):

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
