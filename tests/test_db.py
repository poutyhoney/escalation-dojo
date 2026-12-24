import pytest

from app.db import get_facts, pool


@pytest.mark.asyncio
async def test_get_facts_returns_scenario_1_facts_in_order():
    async with pool:
        facts = await get_facts("scenario-1")

    assert [fact["fact_key"] for fact in facts] == [
        "when_started",
        "scope",
        "error_detail",
        "recent_change",
        "architecture",
    ]