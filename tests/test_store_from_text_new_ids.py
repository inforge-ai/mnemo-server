"""persist_atoms reports which atom IDs are newly inserted."""
from tests.helpers import store_text


async def test_returns_new_atom_ids_for_fresh_atoms(pool, agent_with_address):
    agent_id = agent_with_address["id"]
    async with pool.acquire() as conn:
        r1 = await store_text(conn, agent_id, "Sky is blue.", ["t"])
    assert "new_atom_ids" in r1
    assert len(r1["new_atom_ids"]) == r1["atoms_created"]
    assert set(r1["new_atom_ids"]) == {a["id"] for a in r1["atoms"]}


async def test_repeated_text_is_new_atoms(pool, agent_with_address):
    """Phase 2 close: no write-time dedup, so a repeat store returns new ids."""
    agent_id = agent_with_address["id"]
    async with pool.acquire() as conn:
        r1 = await store_text(conn, agent_id, "Pluto is a dwarf planet.", ["t"])
        r2 = await store_text(conn, agent_id, "Pluto is a dwarf planet.", ["t"])
    assert r2["duplicates_merged"] == 0
    assert len(r2["new_atom_ids"]) == r2["atoms_created"] >= 1
    assert not set(r2["new_atom_ids"]) & set(r1["new_atom_ids"])
    assert not any(a["merged_into_existing"] for a in r2["atoms"])
