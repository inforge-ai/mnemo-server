# Mnemo v2: Phase 3 spec, find the simplest design that works

**Date:** 2026-11-25 · **Status:** draft for Tom
**Owner:** Tom Davis. **STOP** means report and wait for Tom.
**Context:** `mnemo-v2-plan.md`, `mnemo-v2-phase1-spec.md`, `mnemo-v2-phase2-spec.md`, `mnemo-v2-status-2026-11-24.md`.
**Prerequisite:** Phase 2 shadow has run for at least 7 days or 100 pairs, whichever is later. G3 threshold tuning is done or under way.

## Why this phase exists

Phase 2 asked whether decision models can classify and supersede atoms correctly. Phase 3 asks a different question: **does the decision layer earn its keep against simpler designs?**

Mnemo is personal infrastructure for Tom's agents, not a product. Labs and harnesses will absorb generic memory. What stays specific to this system is shared memory across Tom's own agents, with provenance and an append-only record Tom controls. So the target is the simplest design that answers real questions correctly, not the most sophisticated one.

## Design position under test

1. **Source is the record.** The `sources` table is append-only and dated. The machinery never edits it. It can be rebuilt from, and it is the canonical backup.
2. **Atoms are derived labels over sources.** Kind, confidence, validity window and supersession are a proposed labelling that can be regenerated with a better model. They are not the truth.
3. **Recall returns the atom as a pointer with its source span.** Where the atom and the source wording disagree, the source wins.
4. **Point-in-time reconstruction.** Any query can be answered "as known at time T": atoms created before T, with only the supersession decisions recorded before T applied. Restatements are new records linked to the old one, never overwrites.
5. **Supersession stays at atom level.** One note often mixes a plan with an observation, so note-level supersession is too coarse.

Known gap: atoms from before Phase 1 have `source_id` NULL and there is no backfill. About 10k legacy atoms have no raw note behind them. The test treats them as a known limitation, not something to fix here.

## Rules

1. Branch `v2/phase3` in `mnemo-server`. No deploy without Tom. The test harness is read-only against production.
2. **No production memory text goes to any provider other than Anthropic.** All four arms answer with Anthropic models. OpenRouter stays limited to the classify and verify calls already approved in Phase 2.
3. No atom text, source text, questions or answers in the repo, logs, commits or reports. The question set and graded answers live in a file outside the repo. Reports carry only counts and rates.
4. Do not change recall behaviour on production for this test. Arms are built in the harness.
5. Tom decides every threshold and the decision rule **before** any arm is run (item 2).

## Work items

### 1. Question set

About 30 questions, drawn from what Clio, Tapio and Tom actually asked or would have asked. Tom approves the list. Cover four types, with at least 5 of each:

- **Current:** what is the state of X now (knee timeline, job situation, a project's status).
- **Decision:** what was decided about X, and when.
- **As-of:** what was known about X on a past date, including something later superseded.
- **Attribution:** who said or measured it, and what kind of source it came from.

Add 5 or more trap questions where the right answer is to surface a superseded fact, an open tension between two credible sources, or an absence ("nothing recorded"). For each question Tom writes the expected answer once, up front. Where he cannot tell, he marks it ambiguous and it is excluded from scoring.

### 2. Decision rule, written down first — **STOP, gate G4**

Before running anything, write `docs/phase3-decision-rule.md` and have Tom sign it off. Proposed default:

- If a simpler arm ties on accuracy (within 1 question of the best arm), the simpler arm wins.
- If arm D beats arms A and B on stale and attribution errors, keep atoms as an index.
- If arm B wins outright, ship the append-only log with a thin recall layer, and keep decision models only for supersession flags.
- If arm A or B ties arm D, drop the decision layer from the write path. Keep append-only dated notes.

Order of simplicity, simplest first: A, B, C, D.

### 3. The four arms

All arms answer from the same data snapshot, with the same answering model and the same answer prompt. Only the retrieval differs.

- **A. grep plus LLM.** Keyword search over raw `sources` text (names, dates and terms from the question), matching notes passed to the model.
- **B. Full log in context.** The whole `sources` log, ordered by date, in one prompt, if it fits. If it does not, record the size and use the most recent N tokens, and note that in the report. At about four stores a day it may fit.
- **C. Atoms only.** Current mnemo recall, atom text only.
- **D. Atoms with source spans.** The same recall, with each atom's `source_quote` and the surrounding source text attached, plus validity window and supersession status.

For as-of questions, A and B filter the log by date. C and D apply the point-in-time rule from the design position.

Optional arm E, if cheap: the lab's native memory feature, for reference only. Skip if it needs production text to leave Anthropic.

### 4. Grading

- Tom grades each answer **blind**, with arm labels hidden and answers shuffled. Scores: `correct`, `stale` (gave a superseded fact as current), `missing` (failed to find it), `invented` (stated something with no source). Attribution questions also score wrong speaker or wrong origin class.
- Record per answer: input tokens, output tokens, cost, latency.
- Clio and Tapio each mark which answers they would actually have wanted for their own use. This is separate from correctness, because an answer can be right and still not useful.

### 5. Shadow overlap

Reuse the Phase 2 shadow data where it helps. Questions about contested facts should include some of the pairs Tom reviews at G3, so the two exercises cross-check each other.

### 6. Storage and backup (small, independent of the test)

- Never purge `sources` or `atoms`. The only state change is status: active, superseded, archived.
- Drop and rebuild embeddings of superseded and archived atoms on demand.
- Expire `store_failures` after about 30 days.
- Canonical backup: an append-only JSONL export of `sources` plus recorded relation and supersession decisions, compressed with zstd. It can rebuild the database by re-embedding.
- Secondary: `pg_dump` excluding the embedding column.
- Retention: 7 daily, 4 weekly, 12 monthly. Encrypted, stored off the host, with a periodic restore test. The dumps hold everyone's memories.
- Decide retention at the same time as the production port binding, since both are still open from before.

### 7. Report — **STOP, gate G5**

`docs/phase3-report.md`, counts and rates only:

- Score table per arm and per question type: correct, stale, missing, invented.
- Cost and latency per arm.
- Clio's and Tapio's usefulness ratings per arm.
- How many questions touched legacy atoms with no source, and how each arm did on them.
- Whether arm B fits in context, and at what size.
- Which branch of the decision rule applies.
- A recommendation, and what to remove if the answer is "simpler."

## Exit criteria

- Question set approved and expected answers written before any arm runs.
- Decision rule signed off before any arm runs.
- All four arms scored blind on the same questions.
- The report applies the decision rule as written and does not reinterpret it afterwards.
- Backup export and retention plan specified, with the restore test recorded.

## Open questions

1. Does recall currently return the source quote? If not, arm D needs a small server change or a harness-side join.
2. Does the whole log fit in one prompt today, and for how long will it continue to?
3. Should kind be a label on the source, on the atom, or both? The test cannot answer this directly, but the arm D results will show whether atom-level kind changed any answer.
4. If the answer is "simpler," what happens to the Phase 2 matrix and the decision models? Keep running in shadow as a flagger, or switch off.
