"""Phase 2 close, item 7: store_failures older than the retention are expired; nothing else."""

from uuid import UUID

from mnemo.server.services.store_service import expire_store_failures


async def test_expiry_deletes_only_old_store_failures(pool, agent):
    aid = UUID(str(agent["id"]))
    async with pool.acquire() as conn:
        old = await conn.fetchval("INSERT INTO store_failures (agent_id, original_text, error, created_at) "
                                  "VALUES ($1, 'x', 'e', now() - interval '31 days') RETURNING id", aid)
        edge = await conn.fetchval("INSERT INTO store_failures (agent_id, original_text, error, created_at) "
                                   "VALUES ($1, 'x', 'e', now() - interval '29 days') RETURNING id", aid)
        new = await conn.fetchval("INSERT INTO store_failures (agent_id, original_text, error) "
                                  "VALUES ($1, 'x', 'e') RETURNING id", aid)
    assert await expire_store_failures(pool) == 1
    async with pool.acquire() as conn:
        left = {r["id"] for r in await conn.fetch("SELECT id FROM store_failures")}
    assert left == {edge, new} and old not in left
    assert await expire_store_failures(pool, days=0) == 2
