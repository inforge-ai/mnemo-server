# Mnemo v2: spec to close Phase 2 without waiting for Tom

**Date:** 2026-12-16
**For:** the Claude Code session on the mnemo server (inforge-ops).
**Owner:** Tom Davis. Tom has delegated every decision in this spec. **There are no STOP gates.** Run to the end and report once.
**Supersedes:** stage 2 and gates S1, S2 and G3 of `docs/phase2-shadow-spec.md`, and item 7 of `mnemo-v2-phase2-spec.md`.
**Context:** `docs/phase2-shadow-report.md` and `docs/phase2-shadow-summary.md` (cut-off 2026-12-02), `docs/phase2-design.md`, `mnemo-v2-phase3-spec.md`.

## Why

At the 2026-12-02 cut-off, 1,574 pair decisions gave 10 that would hide an atom. The model chose `replaces` 81 times and the matrix, guards and thresholds kept 6. Six is too few to tune a threshold on. The useful questions are whether the model's raw choice is right and whether the matrix adds or destroys signal. This spec answers those on three weeks of data, applies a rule fixed in advance, and leaves production in a state where a wrong decision costs nothing.

## Decisions already taken (do not reopen)

1. **Verdicts are yours, not Tom's.** You judge the review pairs, blind. Production text may be read by you (an Anthropic model) and by nobody else. Mark every verdict file and table `judge=claude`. Tom may spot-check later; nothing depends on it.
2. **Nothing is ever hidden by a model decision.** v2 goes to a new `annotate` mode (item 6). `MNEMO_RECALL_HIDE_SUPERSEDED` stays `false`. `enforce` is not switched on.
3. **A blocked `replaces`, `same` or `conflict` is never recorded as `unrelated`.** It becomes `possibly_replaces`, `possibly_same` or `possibly_conflict`.
4. **Migration 012 and backfill 8.3b are not applied.** The marginal kind variant and the `state_rule_symmetric` matrix are dropped. Delete their code and fixtures.
5. **The 0.97 cosine dedup on write is switched off.** It discards the new text. No cosine threshold decides anything.
6. **The legacy lifecycle detector is switched off** once item 2 has used its edges.
7. **Phase 3 uses its proposed default decision rule as written.** No sign-off is needed. A separate spec will follow.

## Rules

1. Analysis (items 1 to 4) is read-only against production: one `READ ONLY` transaction per script.
2. No atom, source or pair text in the repo, logs, commits or reports. Text you read for verdicts stays in `~/mnemo-review/`, mode 600.
3. No production text to any provider other than Anthropic. OpenRouter stays limited to the calls already live, `zdr: true`.
4. Production changes are limited to what this spec names. All of them are additive or a flag. Nothing deletes or hides a row. If a step would, skip it and say so in the report.
5. If an invariant fails, a test fails, or a smoke test fails: roll back to the last good state, skip the remaining production items, finish the analysis and the report. Do not wait.
6. Report what is missing as missing.

## Work items, in order

### 1. Preserve the log, fix the cut-off

- **First, before anything can recreate the container:** run `shadow_extract_logs.py` over the whole container log to `~/mnemo-review/shadow_log_extract_2026-12-16.jsonl`. Confirm it covers 2026-11-25 12:03 to now. If the container was recreated since 2026-12-02, say which interval is lost.
- Cut-off: the top of the hour when you start. Print it at the top of every document.
- Re-run the preflight table from the first report. Same invariants.

### 2. Re-cut the report on the full window

- Run `shadow_report.py` at the new cut-off. Write `docs/phase2-shadow-report-2.md` with every table of the first report.
- Add one table: each headline count for week 1 (to 2026-12-02 14:45), for the later period, and in total. Say whether the later period looks like the first (share of raw `replaces` blocked, agent mix, pending share, legacy agreement).
- Add agent coverage per week: stores and atoms per agent. State plainly which agents are writing and which are not.

### 3. Verdicts, blind

- Extend `review_shadow_stratified.sql` to the full window with these strata: every acted pair (`replaces`, `same`, `conflict`); every blocked pair (raw `replaces`, `same` or `conflict` that ended otherwise), capped at 150 by random draw with a fixed seed; 20 `refines`; 20 `unrelated`. Print stratum sizes and anything above the cap.
- Output stays blind and shuffled: no v2 answer, no legacy answer, no probabilities.
- Judge every pair and write `~/mnemo-review/verdicts_2026-12-16.csv` (`pair_id`, `tom_verdict`, `note`; the column name stays for the scorer). **Finish and checksum the file before you open any decision data for these pairs.** Record the checksum in the report.
- Judge by the Phase 2 definitions in `docs/phase2-design.md`, including `same` meaning the same single event for two observations. Use `skip` when the pair cannot be judged from its text and dates.
- Pairs whose new atom was merged away by the legacy dedup cannot be judged. Count them.

### 4. Score and apply the rule

Run `score_verdicts.py` offline. Add to report 2: the confusion tables for final relation and for raw choice against verdict, per-relation precision and recall, the error list by id with kind pair, origin pair, precision pair and guard, and the sample-size statement.

Then compute three numbers over judged, non-skipped pairs:

- **P_raw:** of pairs where the raw choice was `replaces`, the share judged `replaces`.
- **P_final:** of pairs whose final relation was `replaces`, the share judged `replaces`.
- **L:** of pairs with raw `replaces` judged `replaces`, the share the matrix, guards or thresholds blocked.

Apply the first branch that fits. Do not reinterpret afterwards.

| branch | condition | action |
|---|---|---|
| A. model unreliable | P_raw < 0.70 | Keep the as-built matrix. Relations stay advisory links for good. Note that hiding by model decision is off the table. |
| B. matrix destroys signal | P_raw ≥ 0.70 and L ≥ 0.50 | Simplify `decide()`: raw choice at its threshold, the date-order guard, and the single-event rule for `same`. Remove the kind matrix and the other guards from the decision path. Kind stays as a stored label only. |
| C. matrix earns its keep | otherwise | Keep the as-built matrix and thresholds unchanged. |

Do the same reading for `same` and `conflict` and report it, but only `replaces` selects the branch. If fewer than 20 raw `replaces` pairs were judged, take branch C and say the sample was too small.

Thresholds are not tuned in any branch. State the wrong-`replaces` and wrong-`same` counts at the current values.

### 5. Code, on branch `v2/phase2-close` from `main`

- **Relation labels:** add `possibly_replaces`, `possibly_same`, `possibly_conflict` as final relations (decision 3). Replay the stored decisions and report the new distribution.
- **Mode `annotate`:** writes `relation_decisions`, an edge for every final relation except `unrelated` (`decided_by='relation_v2'`), and `conflicts` rows. It changes no atom status, merges nothing, and changes no confidence.
- **Recall and recent:** each returned atom gains optional fields `superseded_by`, `possibly_superseded_by`, `same_as`, `conflicts_with` (ids), read from v2 edges. Nothing is filtered on them. Additive only, so current clients keep working.
- **Branch B only:** the simplified `decide()`, with the old one kept selectable for replay.
- **Removals:** the 0.97 write-time dedup path; the marginal variant, migration 012 and the 8.3b scripts; `state_rule_symmetric`. Consolidation steps already disabled in Phase 0 stay disabled; do not delete `consolidation.py` yet.
- **Migration 013, additive:** `atom_status_events` (atom id, old status, new status, cause, decided_by, at), filled by trigger; `store_timings` (the per-stage timings now only in the log); `decision_calls` (model, purpose, tokens in and out, cost, latency) for every OpenRouter call including kind, grounding and time.
- **Repo hygiene:** add `.gitattributes` with `* text=auto eol=lf`; remove `docs/mnemo-v2-phas1-spec.md` if it duplicates the correctly named file; merge `v2/phase2-shadow-report` into this branch.
- Fixtures and tests for all of the above. The full suite and the live fixtures must pass, apart from the existing xfails.

### 6. Deploy

Only if item 5 is green.

1. Back up: `pg_dump` to `~/backups/mnemo-prod-2026-12-16-pre-annotate.dump`. Keep the current image as the rollback tag.
2. Apply migration 013. Deploy with `MNEMO_RELATION_MODE=annotate`, the legacy lifecycle detector off, dedup off, `MNEMO_RECALL_HIDE_SUPERSEDED=false`.
3. Smoke test with a scratch agent: a store that replaces an earlier scratch atom gives an edge and a status event table with no status change; recall returns both atoms with the annotation; a store with the decision provider unreachable still completes. Delete nothing; archive the scratch atoms through the API.
4. Re-check the invariants: no atom changed status because of v2, no confidence changed because of a relation.
5. On any failure, restore the rollback image and flags, leave migration 013 in place (it is additive), and report.

Do not backfill edges for the stored shadow decisions. Annotation starts from the deploy.

### 7. Safety items that have been open since November

- **Backups:** a nightly `pg_dump` excluding the embedding column to `~/backups`, with 7 daily, 4 weekly and 12 monthly kept. Run one restore test into a scratch database and record row counts. Off-host encrypted copies need a destination and key from Tom: list it as the one open item, and do not block on it.
- **Port:** find where every client connects from (Clio's wrapper, the Hermes agents, MCP). If all are on the host or come through the reverse proxy, bind the production port to localhost. If any is not, leave it and say which.
- Expire `store_failures` older than 30 days from now on (a scheduled job, not a one-off delete of anything else).

### 8. Report

`docs/phase2-close-report.md`, one page, counts and ids only:

1. Cut-off, window, pairs decided, pairs judged, skipped, unjudgeable.
2. P_raw, P_final, L, the branch taken, and the one sentence that follows from it.
3. Wrong `replaces` and wrong `same` at current thresholds.
4. What is now live: build, schema, flags. Or what was rolled back and why.
5. Who is writing: stores per agent per week.
6. Cost and latency, now including per-atom calls if `decision_calls` has data.
7. What was removed.
8. Open items that need Tom, if any. The aim is that the only one is the off-host backup destination.
9. Twenty seed pairs for Phase 3: the judged pairs where your verdict and v2 disagreed, then the closest to a boundary, as ids with kind pair and origin pair.

Open a PR for `v2/phase2-close` and merge it if the deploy succeeded. Update `docs/phase2-shadow-summary.md` to point at the close report.

## Exit criteria

- The log extract exists and covers the window, or the lost interval is stated.
- Verdict file checksummed before unblinding.
- One branch of the rule applied as written.
- Production is in `annotate` with nothing hidden, or rolled back with the reason given.
- A restore test has been run and recorded.
- Nothing in the report waits for Tom except the off-host backup destination.
