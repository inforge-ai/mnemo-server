-- Migration 013: Phase 2 close (docs/mnemo-v2-phase2-close-spec.md, item 5). Additive only.
--
-- 1. Relation labels: possibly_same / possibly_replaces / possibly_conflict as
--    final relations and edge types; mode 'annotate' for relation_decisions.
--    The CHECK constraints are replaced by supersets: every existing row stays valid.
-- 2. atom_status_events: one row per change of atoms.status, written by a trigger.
--    cause: the session setting mnemo.status_cause when the writer set one
--    (relation_v2, agent, agent_undo), else the row's deactivation_reason for an
--    archive, else 'unspecified'. decided_by: the setting mnemo.status_decided_by.
-- 3. store_timings: the per-stage timings of each completed store (before: log only).
-- 4. decision_calls: every decision-model request (model, purpose, tokens, cost,
--    latency), per-atom questions included. No text.

ALTER TABLE relation_decisions DROP CONSTRAINT IF EXISTS relation_decisions_final_check;
ALTER TABLE relation_decisions ADD CONSTRAINT relation_decisions_final_check CHECK (final_relation IN
    ('same', 'replaces', 'refines', 'conflict', 'unrelated',
     'possibly_same', 'possibly_replaces', 'possibly_conflict', 'review', 'pending'));

ALTER TABLE relation_decisions DROP CONSTRAINT IF EXISTS relation_decisions_mode_check;
ALTER TABLE relation_decisions ADD CONSTRAINT relation_decisions_mode_check CHECK (mode IN
    ('shadow', 'annotate', 'enforce'));

ALTER TABLE edges DROP CONSTRAINT IF EXISTS edges_edge_type_check;
ALTER TABLE edges ADD CONSTRAINT edges_edge_type_check CHECK (edge_type IN (
    'supports', 'contradicts', 'depends_on', 'generalises', 'specialises',
    'motivated_by', 'evidence_for', 'supersedes', 'summarises', 'related',
    'tension_with', 'narrows',
    'same', 'replaces', 'refines', 'conflict', 'review',
    'possibly_same', 'possibly_replaces', 'possibly_conflict'));

-- Annotations read by recall / recent: v2 edges by target and by source.
CREATE INDEX IF NOT EXISTS idx_edges_v2_target ON edges (target_id, edge_type)
    WHERE decided_by IN ('relation_v2', 'relation_v2_backfill', 'agent') AND retired_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_edges_v2_source ON edges (source_id, edge_type)
    WHERE decided_by IN ('relation_v2', 'relation_v2_backfill', 'agent') AND retired_at IS NULL;

-- 2. status history
CREATE TABLE IF NOT EXISTS atom_status_events (
    id          BIGSERIAL PRIMARY KEY,
    atom_id     UUID NOT NULL REFERENCES atoms(id) ON DELETE CASCADE,
    old_status  TEXT NOT NULL,
    new_status  TEXT NOT NULL,
    cause       TEXT NOT NULL,
    decided_by  TEXT,
    at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_atom_status_events_atom ON atom_status_events (atom_id, at);
CREATE INDEX IF NOT EXISTS idx_atom_status_events_at ON atom_status_events (at);

CREATE OR REPLACE FUNCTION atoms_status_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO atom_status_events (atom_id, old_status, new_status, cause, decided_by)
    VALUES (NEW.id, OLD.status, NEW.status,
            COALESCE(NULLIF(current_setting('mnemo.status_cause', true), ''),
                     CASE WHEN NEW.status = 'archived' THEN NEW.deactivation_reason END,
                     'unspecified'),
            NULLIF(current_setting('mnemo.status_decided_by', true), ''));
    RETURN NULL;
END $$;

-- AFTER and without a column list: an archive sets is_active and the BEFORE
-- trigger atoms_sync_status derives status, so status is not in the SET list.
DROP TRIGGER IF EXISTS atoms_status_event ON atoms;
CREATE TRIGGER atoms_status_event AFTER UPDATE ON atoms
    FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status)
    EXECUTE FUNCTION atoms_status_event();

-- 3. store timings
CREATE TABLE IF NOT EXISTS store_timings (
    store_id         UUID PRIMARY KEY,
    agent_id         UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    atoms_created    INT NOT NULL,
    relation_mode    TEXT NOT NULL,
    budget_exhausted BOOLEAN NOT NULL DEFAULT false,
    timings_ms       JSONB NOT NULL
        CONSTRAINT store_timings_ms_check CHECK (jsonb_typeof(timings_ms) = 'object')
);
CREATE INDEX IF NOT EXISTS idx_store_timings_agent_created ON store_timings (agent_id, created_at);

-- 4. decision calls
CREATE TABLE IF NOT EXISTS decision_calls (
    id             BIGSERIAL PRIMARY KEY,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    agent_id       UUID REFERENCES agents(id) ON DELETE CASCADE,
    store_id       UUID,
    purpose        TEXT NOT NULL,     -- atom | candidate | pair | pending_candidate | pending_pair
    model          TEXT,              -- the model that answered; NULL when none did
    ok             BOOLEAN NOT NULL,
    attempts       INT NOT NULL,
    input_tokens   INT,
    output_tokens  INT,
    cost           NUMERIC,
    latency_ms     INT
);
CREATE INDEX IF NOT EXISTS idx_decision_calls_created ON decision_calls (created_at);
CREATE INDEX IF NOT EXISTS idx_decision_calls_store ON decision_calls (store_id);

GRANT SELECT, INSERT ON atom_status_events TO mnemo;
GRANT USAGE ON SEQUENCE atom_status_events_id_seq TO mnemo;
GRANT SELECT, INSERT, UPDATE ON store_timings TO mnemo;
GRANT SELECT, INSERT ON decision_calls TO mnemo;
GRANT USAGE ON SEQUENCE decision_calls_id_seq TO mnemo;
