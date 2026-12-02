# Mnemo v2: status at the end of 2026-11-24

This supersedes `mnemo-v2-status-2026-11-23.md` wherever the two differ. The Phase 2 spec is `mnemo-v2-phase2-spec.md`. Design decisions taken at the gates are in `docs/phase2-design.md` in the repo.

## Production

- **Build and schema:** `9f72c42`, deployed 2026-11-24 23:14 UTC on schema `011_relations`. Rollback image `mnemo-server:9b5776b`. Backup `~/backups/mnemo-prod-2026-11-24-pre-phase2.dump`.
- **Settings:**
  - `MNEMO_RELATION_MODE=off` (relations are not decided yet)
  - `MNEMO_RECALL_HIDE_SUPERSEDED=false`
  - the legacy lifecycle detector is still on
  - the OpenRouter key is in `.env`, with requests sent `zdr: true` only
- **Already live for every write:** decomposer prompt v3 (event date and precision) and confidence priors by origin class.
- **Recall and recent:** hide by atom status only. Legacy edges never hide anything.

## Phase 2 decisions taken at the gates

- **Four kinds:** state, plan, observation, rule. Kind is classified by `typesafe/jev-1.14`, with `liquid/d1.2-ultra` as fallback, at a threshold of 0.60. Kind boundaries are blurry even for a human: Tom and the generated labels disagreed on 8 of 27 rows. The matrix therefore has to tolerate kind errors.
- **State and observation cells are symmetric.** A replacement in either direction needs both the change question and the same-property question to pass. Conflict is allowed in both directions.
- **`unspecified` origin is a wildcard.** The origin guard fires only when both sides are specified and differ, and it gives conflict only where the matrix cell allows one. Otherwise the result is review.
- **Undated atoms** get `valid_from = created_at`, precision day, basis `stated`. The same-day rule for two observations requires basis `event` on both sides.
- **`same` wording q2:** two observations count as the same only if they describe the same single event. This is enforced in `decide()` as well as in the wording. The threshold stays at 0.85 until G3.
- **Candidates:** k = 5 for every store, with a 3-second budget. Unfinished pairs go to the background worker.
- **Shadow is replayable.** Every pair asks all four questions, so the G3 tuning replays the stored answers.
- **Live fixtures:** 132 pass. The `calculation_vs_measurement` failure is down to the conflict threshold, which is tuned at G3.

## Next, in order

1. Check that Clio's 23:59 store completed on v3, and which origin prior it got. The smoke test showed the document prior (6/1.5) on a scratch note; the default should be `unspecified` (4/2).
2. Backfills, each run as dry run, STOP, execute:
   - 8.1 date precision and basis (10,646 undated atoms)
   - 8.2 unresolved-time flags (152 atoms)
   - 8.3 kind (9,096 atoms, about $0.20)
3. Switch to shadow. Re-decide Tom's 15 Phase 1 pairs; Tom runs `review_phase1_pairs.sql`. Neither of the two confirmed-wrong pairs may come out as replaces.
4. Shadow runs for at least 7 days or 100 pairs, whichever is later. Then Tom reviews and G3 tunes the thresholds.
5. Proposed during shadow: a grep baseline. Answer about a dozen real "what's current?" questions both from mnemo and from grep plus an LLM over the raw `sources` notes. If grep ties or wins, drop the decision layer and keep append-only notes with dates.

## Clio

- She is on 0.6.0rc1 through her own wrapper (`ClioMemory`). She is not a Hermes agent and has no MCP.
- Her recall now runs with `expand_graph=False`. She has `get_memory` and `forget_memory`; both are kept off the Sampo tool list.
- Her two writers pass dates. The distillation can't set `origin_class` until the sync client gains it in 0.6.0 final.
- To do: install her from PyPI, not from the local `../mnemo-client` checkout. Then she stores a corrected knee timeline and proposes which of her 103 `date_suspect` atoms to forget; Tom approves before any delete.
- Phase 2 scope addition: recall must stop changing confidence.

## For 0.6.0 final

- The sync client matches the async one: `remember` gains `speaker`, `addressee`, `channel`, `origin_class` and `wait`, and the client gains `retry` and `store_status`.
- The `remember` reply names the agent.

## Still open from before

The production port is bound to all interfaces. Retention for the backups is undecided. CPU-only torch. The host is tight on memory: about 1.3 GB free of 7.7 GB.
