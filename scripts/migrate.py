"""Applies pending SQL files from migrations/ to the database, in order."""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

MIGRATIONS_DIR = Path(__file__).parent.parent / "migrations"


def main() -> None:
    load_dotenv()
    database_url = os.environ["DATABASE_URL"]

    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename    text PRIMARY KEY,
                applied_at  timestamptz NOT NULL DEFAULT now()
            )
        """)

        applied = {
            row[0]
            for row in conn.execute("SELECT filename FROM schema_migrations").fetchall()
        }

        pending = sorted(
            p for p in MIGRATIONS_DIR.glob("*.sql") if p.name not in applied
        )

        if not pending:
            print("No pending migrations.")
            return

        for path in pending:
            print(f"Applying {path.name}...")
            sql = path.read_text()
            with conn.transaction():
                conn.execute(sql)
                conn.execute(
                    "INSERT INTO schema_migrations (filename) VALUES (%s)",
                    (path.name,),
                )
            print(f"Applied {path.name}.")


if __name__ == "__main__":
    sys.exit(main())