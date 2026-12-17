-- Stratified, BLIND shadow review (shadow report item 9). FOR TOM TO RUN HIMSELF.
-- Prints atom text: its output must not go into the repo, logs, commits,
-- reports or any provider. Read only (temp table, rolled back).
--
--   mkdir -p -m 700 ~/mnemo-review
--   psql "postgresql://mnemo_migrator@localhost:5432/mnemo" -X \
--        -v out=$HOME/mnemo-review/shadow_verdicts.csv \
--        -f scripts/phase2/review_shadow_stratified.sql | less
--
-- Picks, inside the window (default: the close spec's, 2026-11-25 12:03 to 2026-12-16 20:00):
--   acted     every final replaces / same / conflict (cap :acted, default no cap)
--   blocked   :blocked (default 150) pairs, by seeded random draw, where the model chose
--             replaces / same / conflict but a guard or threshold turned it into something
--             else (including review).
--   other     :other (default 20) of each other final relation (refines, unrelated)
-- Pairs whose new atom was merged away by the legacy 0.97 dedup cannot be judged:
-- they are counted per stratum and left out.
-- v2's answer and the legacy answer are NOT shown, and the order is shuffled,
-- so the verdicts are independent of both. Repeatable with -v seed.
--
-- The CSV schema (stable): pair_id,tom_verdict,note
--   pair_id      relation_decisions.id
--   tom_verdict  same | replaces | refines | conflict | unrelated | skip
--   note         free text; score_verdicts.py never reads it
-- Question to answer: what is the NEW atom's relation to the OLD one?
\set ON_ERROR_STOP on
\if :{?out}
\else
\echo 'usage: -v out=/path/outside/the/repo/shadow_verdicts.csv'
\quit
\endif
\if :{?seed}
\else
\set seed 0.42
\endif
\if :{?blocked}
\else
\set blocked 150
\endif
\if :{?acted}
\else
\set acted 100000
\endif
\if :{?other}
\else
\set other 20
\endif
\if :{?since}
\else
\set since '2026-11-25 12:03:00+00'
\endif
\if :{?until}
\else
\set until '2026-12-16 20:00:00+00'
\endif
\pset pager off
BEGIN;
SET LOCAL timezone = 'UTC';
SELECT setseed(:seed) \g /dev/null
CREATE TEMP TABLE pick ON COMMIT DROP AS
WITH s AS (
  SELECT d.*, random() AS r,
         CASE WHEN final_relation IN ('replaces','same','conflict') THEN 'acted'
              WHEN raw_choice IN ('replaces','same','conflict') THEN 'blocked' ELSE 'other' END AS stratum
  FROM (SELECT * FROM relation_decisions
        WHERE mode = 'shadow' AND decided_by = 'relation_v2' AND final_relation <> 'pending'
          AND new_atom_id IS NOT NULL
          AND created_at >= :'since'::timestamptz AND created_at < :'until'::timestamptz
        ORDER BY id) d
), n AS (
  SELECT s.*, row_number() OVER (PARTITION BY stratum, CASE WHEN stratum = 'other' THEN final_relation END
                                 ORDER BY r) AS k FROM s
)
SELECT * FROM n WHERE (stratum = 'acted' AND k <= :acted) OR (stratum = 'other' AND k <= :other)
                   OR (stratum = 'blocked' AND k <= :blocked);

\echo '== strata: available in the window (new atom stored), cap, picked, above the cap, unjudgeable (new atom merged away)'
WITH w AS (
  SELECT *, CASE WHEN final_relation IN ('replaces','same','conflict') THEN 'acted'
                 WHEN raw_choice IN ('replaces','same','conflict') THEN 'blocked'
                 ELSE 'other: ' || final_relation END AS stratum
  FROM relation_decisions
  WHERE mode='shadow' AND decided_by='relation_v2' AND final_relation <> 'pending'
    AND created_at >= :'since'::timestamptz AND created_at < :'until'::timestamptz
), c AS (
  SELECT stratum, CASE WHEN stratum='acted' THEN :acted WHEN stratum='blocked' THEN :blocked ELSE :other END AS cap,
         count(*) FILTER (WHERE new_atom_id IS NOT NULL) AS available,
         count(*) FILTER (WHERE new_atom_id IS NULL) AS unjudgeable
  FROM w GROUP BY 1
)
SELECT stratum, cap, available, least(available, cap) AS picked, greatest(available - cap, 0) AS above_cap, unjudgeable
FROM c ORDER BY 1;

\if :{?counts_only}
ROLLBACK;
\quit
\endif
\pset expanded on
\pset format wrapped
SELECT row_number() OVER (ORDER BY p.r) AS n, p.id AS pair_id,
       (SELECT name FROM agents WHERE id = p.agent_id) AS agent,
       o.text_content AS old_text, p.inputs->'old'->>'valid_from' AS old_valid_from, p.inputs->'old'->>'precision' AS old_precision,
       n.text_content AS new_text, p.inputs->'new'->>'valid_from' AS new_valid_from, p.inputs->'new'->>'precision' AS new_precision
FROM pick p JOIN atoms n ON n.id = p.new_atom_id JOIN atoms o ON o.id = p.old_atom_id
ORDER BY p.r;

\pset expanded off
\pset format csv
\pset footer off
\o :out
SELECT id AS pair_id, '' AS tom_verdict, '' AS note FROM pick ORDER BY r;
\o
\echo 'verdict template written to' :out
ROLLBACK;
