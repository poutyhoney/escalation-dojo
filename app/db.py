"""Shared async Postgres connection pool, used by the FastAPI app and tests."""

import os

from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

load_dotenv()

pool = AsyncConnectionPool(os.environ["DATABASE_URL"], open=False)


async def get_facts(scenario_id: str) -> list[dict]:
    async with pool.connection() as conn:
        async with conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                SELECT fact_key, text, unlock_tags, order_hint
                FROM facts
                WHERE scenario_id = %s
                ORDER BY order_hint
                """,
                (scenario_id,),
            )
            return await cur.fetchall()