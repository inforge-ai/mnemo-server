# Mnemo v2: spec for the Phase 2 shadow report

**Date:** 2026-12-02
**For:** the Claude Code session on the mnemo server.
**Owner:** Tom Davis. **STOP** means report and wait for Tom.
**Context:** `mnemo-v2-phase2-spec.md` (items 6, 7, 12), `mnemo-v2-status-2026-11-24.md`, `docs/phase2-design.md`, `mnemo-v2-phase3-spec.md` (for what the shadow data feeds next).

## Goal

Turn the shadow run into two things Tom can use:

1. **A report of counts and rates** (`docs/phase2-shadow-report.md`) that answers whether v2's decisions are safe to enforce, and exactly where they are not.
2. **A one-page summary** (`docs/phase2-shadow-summary.md`) that Tom can read in five minutes and decide on gate G3 from.

The report is analysis only. It changes nothing in production and decides no threshold. Tuning follows Tom's verdicts, in stage 2.

## Rules

1. **Read-only against production.** Use a read-only role or `SET TRANSACTION READ ONLY`. No migration, no config change, no deploy, no flag change. `MNEMO_RELATION_MODE` stays `shadow`.
2. **Counts, rates and ids only.** No atom text, source text or pair text in the repo, logs, commits, the report or the summary. Pair identifiers may appear as ids. Anything that needs text is a script for Tom to run himself, with output written outside the repo.
3. **No model calls on production text.** Re-deciding pairs is not part of this task, except the 15 Phase 1 pairs (item 5), and that goes through the existing shadow path with `zdr: true`.
4. **Do not re-run or alter `relation_decisions`.** Analyse the rows as stored. The analysis scripts are committed; the numbers they produce are reproducible from the database at the stated cut-off.
5. **State the cut-off.** Fix one timestamp for the analysis and print it at the top of both documents. Every number is as of that time.
6. **Report what is missing as missing.** If a table is empty, a flag was off, or a number cannot be computed, say so. Do not fill gaps with estimates presented as counts.

## Stage 1: report, before Tom's review

### 1. Preflight and invariants — **STOP if any fail**

Check and print, as a table of check name and result:

- The deployed build, schema version, and the value of `MNEMO_RELATION_MODE` over the whole window. If it was ever `enforce` or `off` during the window, report the intervals and exclude the other intervals from the analysis.
- The shadow window: first and last `relation_decisions` row with `mode='shadow'`, the number of days, and the number of distinct decided pairs. Confirm the exit rule is met (at least 7 days **and** at least 100 pairs, whichever is later), and say if not.
- **Shadow wrote nothing it should not have.** Over the window, count: edges with `decided_by IN ('relation_v2', 'relation_v2_backfill')` (expect 0 outside backfill dry runs); atoms whose `status` changed away from `active` (expect 0 except through the legacy detector or explicit API); rows in `conflicts` (expect 0); rows in `relation_decisions` with `mode != 'shadow'`.
- `MNEMO_RECALL_HIDE_SUPERSEDED` and the legacy lifecycle detector: both as they were during the window.
- Every OpenRouter request sent `zdr: true`: report the test that proves it, or the log evidence, by count only.

### 2. Volume and coverage

- Stores, atoms created, and atoms that reached a relation check, per day and per agent.
- Candidate pairs asked per atom (expect up to k = 5), and the number of atoms with no candidates.
- Pairs decided, pairs `pending`, pairs that never completed. Time to drain for pending pairs (p50, p95, max).
- Share of calls served by the primary model and by the fallback, and any outage intervals.
- Share of stores where the 3-second budget ran out and relations moved to the background.

### 3. Decisions

- **Raw model choice against final relation.** A 5×5 table: the model's raw choice (`same`, `replaces`, `refines`, `conflict`, `unrelated`) against the final relation after the matrix and guards, plus `review`. This shows how much work the matrix and guards are doing.
- **Guards fired.** Count per guard, and per final outcome. For each guard, the number of `replaces` or `same` decisions it blocked.
- **Decisions by kind pair.** The new-kind by old-kind table, counts per final relation. Flag cells where the model asked for something the matrix does not allow.
- **Probability distributions.** For each relation, the distribution of the winning probability in deciles. For `replaces`, `same` and `conflict`, the count of decisions within 0.05 of the current threshold either side: this is how fragile the current thresholds are.
- **Hypothetical impact in enforce mode.** Number of atoms that would have been `superseded` or `merged`, per agent, and the share of each agent's active atoms. Number of conflicts that would have opened, and how many atoms are in more than one.
- **Date behaviour.** How many pairs had a `review` because of the date-order or date-precision guard, split by precision pair (`day/day`, `month/year`, and so on). How many involved an atom flagged `time_unresolved`.

### 4. Agreement with the legacy detector

On the same pairs, where both systems produced a decision:

- A confusion table: legacy edge type (`supersedes`, `tension_with`, `narrows`, none) against v2's final relation.
- Counts of the two disagreements that matter most: legacy would have hidden an atom and v2 would not; v2 would hide an atom and legacy would not. Both as a count and as a share of decided pairs.
- Agreement split by agent, by kind pair, and by origin-class pair.

### 5. Tom's 15 Phase 1 pairs

- Re-decide the 15 pairs through the shadow path, so `relation_decisions` holds a row for each, then print for each: pair id, legacy edge type, v2 final relation, the raw choice, guard fired, and probabilities.
- **The two pairs Tom confirmed wrong must not come out as `replaces`.** State pass or fail for each. If either fails, this is the first line of the summary.
- Everything else about the 15 is Tom's to judge from his review script.

### 6. Kind and confidence

- Kind distribution per agent and per origin class, and the share left `unknown` at the 0.60 threshold. Reliability of the kind probability, using Tom's earlier label set where it exists. Report agreement with Tom's labels (the earlier count was 8 of 27 disagreeing) only if the label file is available; otherwise say it is not.
- Confidence behaviour: confirm no `replaces`, `conflict` or recall event changed an atom's confidence during the window. Count atoms whose confidence changed, by cause.
- Grounding flags: share of new atoms flagged by Jev's grounding question, the deterministic check, and both. The agreement table between the two.

### 7. Latency and cost

- `remember` latency, p50 and p95, split into decomposition, embedding, decision calls and database time. If a no-check baseline exists from before shadow, show it beside; otherwise say so.
- Decision calls per store, tokens per call, and cost per 1,000 stores, for the primary model and the fallback.

### 8. Backfill state

For each backfill step in the Phase 2 spec (date precision, time-unresolved, kind, legacy-pair re-decision): has it been run, as dry run only or executed, on what date, and with what counts. Do not run any step. State which are prerequisites for a clean G3 and which are not.

### 9. Review pack for Tom — scripts only, no text in outputs committed

- `scripts/phase2/review_shadow.sql`: already specified. Confirm it exists and runs against the window. If the stratification is poor (for example the random 20 does not cover `refines`, `conflict` and `review`), propose and add a stratified version: all `replaces`, `same` and `conflict` pairs in the window up to 150, and 10 per remaining final relation. The cap and the count above it should be printed.
- A verdict CSV schema, written down and stable: `pair_id`, `tom_verdict` (`same`, `replaces`, `refines`, `conflict`, `unrelated`, `skip`), `note`. The file goes outside the repo.
- `scripts/phase2/score_verdicts.py`: reads the verdict CSV and the stored decisions, ids only, and writes the stage 2 tables below. It must run with no network and no model calls. Test it on a synthetic verdict file.

### 10. Stage 1 deliverables — **STOP, gate S1**

Commit the report (stages 1 sections), the summary, and the scripts on a branch `v2/phase2-shadow-report`. No merge. Tell Tom: the cut-off timestamp, whether the invariants passed, the shadow window and pair count, the result for the two confirmed-wrong pairs, and where the review script is. Then wait for his verdicts.

## Stage 2: after Tom's verdicts

Run `score_verdicts.py` and add to the report:

- **Accuracy against Tom's verdicts.** A confusion table, v2 final relation against Tom's verdict, and the same for the raw model choice. Per-relation precision and recall. Treat `skip` as excluded and say how many.
- **Threshold tradeoffs, one table per threshold** (`replaces`, `same`, `conflict`, `refines`, kind): for each candidate value, the number of wrong `replaces`, wrong `same`, correct decisions lost, and pairs moved to `review`. The Phase 2 aim is zero wrong `replaces` and zero wrong `same`. Show the loosest value that meets it, and what it costs. Do not choose; present.
- **Where the errors are.** For each wrong decision, only ids, kind pair, origin pair, date precision pair, guard status and probability. Group them, and say whether a guard, a matrix cell or the model is the common cause.
- **Sample-size warning.** State plainly whether the number of verdicts is large enough for the thresholds to mean anything. A threshold tuned on very few `replaces` pairs is noise.
- **Recommendation for G3.** One of: ready to enforce at proposed thresholds; ready but with named cells disabled; needs more shadow time (say how much and why); or not ready (say what has to change). Reasoned from the tables, not from a feeling.

Then **STOP, gate S2.** Do not change any setting.

## The summary (`docs/phase2-shadow-summary.md`)

One page. In this order:

1. Cut-off, window, pairs decided, verdicts received.
2. **Safe to enforce?** Yes, no, or not yet, in one sentence, with the single most important number behind it.
3. The two confirmed-wrong pairs: pass or fail.
4. The five most important counts, in a small table: wrong `replaces`, wrong `same`, `review` share, pending share, agreement with legacy.
5. How v2 differs from legacy in practice: what it hides that legacy does not, and the reverse. In words, with counts.
6. Cost and latency in one line each.
7. What Tom needs to decide, as a numbered list.
8. What the shadow data cannot tell us.

## What this feeds

- **G3 thresholds** for Phase 2.
- **Phase 3 question set.** List the 20 pairs in the window that sit closest to a decision boundary or were disputed in Tom's verdicts, as ids with kind pair and origin pair only. Tom can use them as seeds for the as-of, current and attribution questions. No text.

## Exit criteria

- Invariants checked and passing, or the failure is the first line of the report.
- Every section above either has numbers or says why it does not.
- No text from production in anything committed.
- Tom can answer "safe to enforce?" from the summary alone.
- Stage 2 tables regenerate from the verdict CSV with one command, offline.

## Open questions for the session to answer, not guess

1. Was the shadow mode on continuously, or were there gaps, restarts or rollbacks?
2. Have any of the backfills run, and was the kind backfill complete before shadow decisions started?
3. Does `review_shadow.sql` already exist and cover what item 9 needs?
4. Is Tom's earlier kind-label file available to the session?
