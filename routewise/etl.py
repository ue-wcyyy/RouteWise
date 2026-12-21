"""Raw benchmark files -> SQLite. One idempotent command:

    python -m routewise.etl

Reads only from ``data/raw``; writes ``data/routewise.db`` (schema from ``sql/schema.sql``).
"""

from __future__ import annotations


def rebuild() -> None:
    """Create/refresh the database from data/raw (idempotent, seeded)."""
    raise NotImplementedError("Week 1 task — see docs/planning/sprint_plan.md")


if __name__ == "__main__":
    rebuild()
