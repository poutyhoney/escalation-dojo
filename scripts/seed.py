"""Loads a scenario YAML card and its error log into the database."""

import os
from pathlib import Path

import psycopg
import yaml
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

SCENARIOS_DIR = Path(__file__).parent.parent / "scenarios"


def main() -> None:
    load_dotenv()
    database_url = os.environ["DATABASE_URL"]

    path = SCENARIOS_DIR / "scenario-1.yaml"
    card = yaml.safe_load(path.read_text())

    with psycopg.connect(database_url, autocommit=True) as conn:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO scenarios
                    (id, title, difficulty, persona_name, company, opening_line, card)
                VALUES (%(id)s, %(title)s, %(difficulty)s, %(persona_name)s,
                        %(company)s, %(opening_line)s, %(card)s)
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title,
                    difficulty = EXCLUDED.difficulty,
                    persona_name = EXCLUDED.persona_name,
                    company = EXCLUDED.company,
                    opening_line = EXCLUDED.opening_line,
                    card = EXCLUDED.card
                """,
                {
                    "id": card["id"],
                    "title": card["title"],
                    "difficulty": card["difficulty"],
                    "persona_name": card["persona_name"],
                    "company": card["company"],
                    "opening_line": card["opening_line"],
                    "card": Jsonb(card),
                },
            )

            for fact in card["facts"]:
                conn.execute(
                    """
                    INSERT INTO facts (scenario_id, fact_key, text, unlock_tags, order_hint)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (scenario_id, fact_key) DO UPDATE SET
                        text = EXCLUDED.text,
                        unlock_tags = EXCLUDED.unlock_tags,
                        order_hint = EXCLUDED.order_hint
                    """,
                    (
                        card["id"],
                        fact["fact_key"],
                        fact["text"],
                        fact["unlock_tags"],
                        fact["order_hint"],
                    ),
                )

            conn.execute("DELETE FROM error_log WHERE scenario_id = %s", (card["id"],))
            for entry in card["error_log"]:
                conn.execute(
                    """
                    INSERT INTO error_log (scenario_id, logged_at, level, service, message)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        card["id"],
                        entry["logged_at"],
                        entry["level"],
                        entry["service"],
                        entry["message"],
                    ),
                )

    fact_count = len(card["facts"])
    error_log_count = len(card["error_log"])
    print(f"Seeded {card['id']}: {fact_count} facts, {error_log_count} error log lines.")


if __name__ == "__main__":
    main()