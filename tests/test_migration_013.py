"""Phase 2 close: migration 013 (possibly_* labels, annotate mode, status
events, store timings, decision calls). Runs as the app role, like production."""

import json
from uuid import uuid4

import asyncpg
import pytest

from tests.test_migration_011 import _atom


async def test_013_recorded(pool):
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT 1 FROM schema_migrations WHERE version = '013_annotate'") == 1
        assert await conn.fetchval("SELECT 1 FROM schema_migrations WHERE version = '012_kind_probs'") is None
        assert await conn.fetchval(
            "SELECT 1 FROM information_schema.columns WHERE table_name = 'atoms' AND column_name = 'kind_probs'") is None


async def _decision(conn, agent_id, new, old, final="unrelated", mode="annotate"):
    return await conn.fetchval(
        "INSERT INTO relation_decisions (agent_id, new_atom_id, old_atom_id, final_relation, mode, decided_by) "
        "VALUES ($1, $2, $3, $4, $5, 'relation_v2') RETURNING id", agent_id, new, old, final, mode)


@pytest.mark.parametrize("final", ["possibly_same", "possibly_replaces", "possibly_conflict", "same", "review"])
async def test_possibly_finals_and_annotate_mode(pool, agent, final):
    async with pool.acquire() as conn:
        a, b = await _atom(conn, agent["id"], "Synthetic A."), await _atom(conn, agent["id"], "Synthetic B.")
        assert await _decision(conn, agent["id"], b, a, final)
        await conn.execute("INSERT INTO edges (source_id, target_id, edge_type, weight, decided_by) "
                           "VALUES ($1, $2, $3, 0.5, 'relation_v2')", b, a, final)


@pytest.mark.parametrize("col, value", [("final_relation", "maybe_replaces"), ("mode", "annotated")])
async def test_relation_decision_checks_still_refuse_junk(pool, agent, col, value):
    async with pool.acquire() as conn:
        a, b = await _atom(conn, agent["id"], "Synthetic A."), await _atom(conn, agent["id"], "Synthetic B.")
        rid = await _decision(conn, agent["id"], b, a)
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute(f"UPDATE relation_decisions SET {col} = $2 WHERE id = $1", rid, value)


async def test_edge_type_check_still_refuses_junk(pool, agent):
    async with pool.acquire() as conn:
        a, b = await _atom(conn, agent["id"], "Synthetic A."), await _atom(conn, agent["id"], "Synthetic B.")
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("INSERT INTO edges (source_id, target_id, edge_type, weight) "
                               "VALUES ($1, $2, 'possibly_refines', 0.5)", b, a)


async def _events(conn, aid):
    return [dict(r) for r in await conn.fetch(
        "SELECT old_status, new_status, cause, decided_by FROM atom_status_events WHERE atom_id = $1 ORDER BY id", aid)]


async def test_status_event_on_archive_takes_the_deactivation_reason(pool, agent):
    async with pool.acquire() as conn:
        aid = await _atom(conn, agent["id"])
        await conn.execute("UPDATE atoms SET is_active = false, deactivation_reason = 'deleted_by_agent' WHERE id = $1", aid)
        assert await _events(conn, aid) == [
            {"old_status": "active", "new_status": "archived", "cause": "deleted_by_agent", "decided_by": None}]


async def test_status_event_takes_the_session_cause_inside_the_transaction(pool, agent):
    from mnemo.server.services.relation_service import status_cause
    async with pool.acquire() as conn:
        aid = await _atom(conn, agent["id"])
        async with conn.transaction():
            await status_cause(conn, "agent_supersede", "agent")
            await conn.execute("UPDATE atoms SET status = 'superseded' WHERE id = $1", aid)
        await conn.execute("UPDATE atoms SET status = 'active' WHERE id = $1", aid)   # setting was local
        assert await _events(conn, aid) == [
            {"old_status": "active", "new_status": "superseded", "cause": "agent_supersede", "decided_by": "agent"},
            {"old_status": "superseded", "new_status": "active", "cause": "unspecified", "decided_by": None}]


async def test_no_status_event_without_a_status_change(pool, agent):
    async with pool.acquire() as conn:
        aid = await _atom(conn, agent["id"])
        await conn.execute("UPDATE atoms SET confidence_alpha = confidence_alpha + 1, kind = 'state' WHERE id = $1", aid)
        await conn.execute("UPDATE atoms SET status = 'active' WHERE id = $1", aid)
        assert await _events(conn, aid) == []


async def test_store_timings_and_decision_calls(pool, agent):
    async with pool.acquire() as conn:
        sid = uuid4()
        await conn.execute("INSERT INTO store_timings (store_id, agent_id, atoms_created, relation_mode, timings_ms) "
                           "VALUES ($1, $2, 3, 'annotate', $3::jsonb)", sid, agent["id"], json.dumps({"embed": 5}))
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("INSERT INTO store_timings (store_id, agent_id, atoms_created, relation_mode, timings_ms) "
                               "VALUES ($1, $2, 3, 'annotate', '[1]'::jsonb)", uuid4(), agent["id"])
        await conn.execute("INSERT INTO decision_calls (agent_id, store_id, purpose, model, ok, attempts, input_tokens, "
                           "output_tokens, cost, latency_ms) VALUES ($1, $2, 'pair', 'm', true, 1, 40, 0, 0.00002, 290)",
                           agent["id"], sid)
        assert await conn.fetchval("SELECT count(*) FROM decision_calls WHERE store_id = $1", sid) == 1
