"""
migrate_sqlite_to_postgres.py — One-time migration from SQLite to PostgreSQL.

Reads all user records from bingo.db (SQLite) and upserts them into the
PostgreSQL database specified by the DATABASE_URL environment variable.

Usage:
    DATABASE_URL=postgresql://user:pass@host/db python migrate_sqlite_to_postgres.py

The script is idempotent — safe to run multiple times. Existing PostgreSQL
rows are updated (not duplicated) via INSERT ... ON CONFLICT DO UPDATE.
"""

import asyncio
import os
import sys

import aiosqlite
import asyncpg
from dotenv import load_dotenv

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────

SQLITE_PATH: str = os.getenv("SQLITE_PATH", "/app/data/bingo.db")
DATABASE_URL: str = os.getenv("DATABASE_URL", "")

# Task IDs — must match config.py
TASK_IDS: list[int] = list(range(1, 17))  # 1..16


# ── Helpers ───────────────────────────────────────────────────────────────────

def _task_columns() -> list[str]:
    """Return all task_N and ts_N column names in order."""
    cols: list[str] = []
    for i in TASK_IDS:
        cols.append(f"task_{i}")
        cols.append(f"ts_{i}")
    return cols


def _build_select_sql() -> str:
    task_cols = ", ".join(_task_columns())
    return (
        f"SELECT user_id, username, {task_cols}, notified_win, ts_win "
        f"FROM users"
    )


def _build_upsert_sql() -> str:
    """
    Build a PostgreSQL INSERT ... ON CONFLICT DO UPDATE statement that
    upserts every column (preserving all data on re-runs).
    """
    all_cols = ["user_id", "username"] + _task_columns() + ["notified_win", "ts_win"]

    # $1, $2, ... positional placeholders
    placeholders = ", ".join(f"${i + 1}" for i in range(len(all_cols)))

    # ON CONFLICT: update every column except user_id (the PK)
    update_parts = ", ".join(
        f"{col} = EXCLUDED.{col}"
        for col in all_cols
        if col != "user_id"
    )

    col_list = ", ".join(all_cols)

    return (
        f"INSERT INTO users ({col_list}) "
        f"VALUES ({placeholders}) "
        f"ON CONFLICT (user_id) DO UPDATE SET {update_parts}"
    )


# ── Core migration ────────────────────────────────────────────────────────────

async def migrate() -> None:
    if not DATABASE_URL:
        print("❌ DATABASE_URL environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(SQLITE_PATH):
        print(f"⚠️  SQLite database not found at {SQLITE_PATH} — skipping migration.")
        sys.exit(0)

    print(f"📂 Reading from SQLite: {SQLITE_PATH}")
    print(f"🐘 Writing to PostgreSQL: {DATABASE_URL.split('@')[-1]}")  # hide credentials
    print()

    # ── Read all rows from SQLite ──────────────────────────────────────────────
    select_sql = _build_select_sql()
    rows: list[tuple] = []

    async with aiosqlite.connect(SQLITE_PATH) as sqlite_db:
        # Check that the users table exists
        async with sqlite_db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
        ) as cur:
            if not await cur.fetchone():
                print("⚠️  SQLite database has no 'users' table — nothing to migrate.")
                return

        async with sqlite_db.execute(select_sql) as cur:
            rows = await cur.fetchall()

    total_sqlite = len(rows)
    print(f"📊 Found {total_sqlite} user(s) in SQLite.")

    if total_sqlite == 0:
        print("⚠️  No users to migrate.")
        return

    # ── Connect to PostgreSQL ──────────────────────────────────────────────────
    try:
        pg_conn: asyncpg.Connection = await asyncio.wait_for(
            asyncpg.connect(DATABASE_URL),
            timeout=5.0
        )
    except asyncio.TimeoutError:
        print("❌ PostgreSQL connection timeout (5s) — skipping migration", file=sys.stderr)
        return
    except Exception as exc:
        print(f"❌ Could not connect to PostgreSQL: {exc}", file=sys.stderr)
        return

    try:
        # Verify the users table exists in PostgreSQL (created by init_db)
        table_exists: bool = await pg_conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
            "WHERE table_name = 'users')"
        )
        if not table_exists:
            print(
                "❌ PostgreSQL 'users' table does not exist.\n"
                "   Run the bot once (or call init_db()) to create the schema first.",
                file=sys.stderr,
            )
            sys.exit(1)

        # ── Upsert rows ────────────────────────────────────────────────────────
        upsert_sql = _build_upsert_sql()
        migrated = 0
        errors = 0

        # All columns in the same order as SELECT + upsert
        # user_id, username, task_1, ts_1, ..., task_16, ts_16, notified_win, ts_win
        for row in rows:
            # SQLite returns integers for task_N and notified_win; cast explicitly
            # to ensure correct types for PostgreSQL.
            user_id: int = int(row[0])
            username: str | None = row[1]

            task_values: list = []
            for idx, col in enumerate(_task_columns()):
                raw = row[2 + idx]
                if col.startswith("task_"):
                    # Ensure integer (0 or 1), default to 0 if NULL
                    task_values.append(int(raw) if raw is not None else 0)
                else:
                    # ts_N — keep as TEXT / None
                    task_values.append(raw)

            notified_win: int = int(row[2 + len(_task_columns())]) if row[2 + len(_task_columns())] is not None else 0
            ts_win: str | None = row[2 + len(_task_columns()) + 1]

            pg_row = (user_id, username, *task_values, notified_win, ts_win)

            try:
                await pg_conn.execute(upsert_sql, *pg_row)
                migrated += 1
                if migrated % 50 == 0:
                    print(f"   … {migrated}/{total_sqlite} users migrated")
            except Exception as exc:
                errors += 1
                print(f"   ⚠️  Error migrating user_id={user_id}: {exc}", file=sys.stderr)

    finally:
        await pg_conn.close()

    # ── Summary ────────────────────────────────────────────────────────────────
    print()
    print("✅ Migration complete!")
    print(f"   Migrated {migrated} users from SQLite to PostgreSQL")
    if errors:
        print(f"   ⚠️  {errors} user(s) failed — check errors above")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    asyncio.run(migrate())
