"""
database.py — Все операции с PostgreSQL через asyncpg.

Схема таблицы users:
  user_id        BIGINT PRIMARY KEY
  username       TEXT
  task_1..16     INTEGER (0 / 1)
  ts_1..16       TEXT    (ISO timestamp выполнения или NULL)
  notified_win   INTEGER (0/1)
  ts_win         TEXT    (timestamp момента победы)
"""

import asyncpg
import csv
import io
import logging
from datetime import datetime, timezone
from typing import Optional

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

from config import DATABASE_URL, TASKS, WIN_THRESHOLD
from data.tasks_init import TASKS_DATA

logger = logging.getLogger(__name__)


# ── Пул соединений ────────────────────────────────────────────────────────────

_pool: asyncpg.Pool | None = None


async def _get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DATABASE_URL)
    return _pool


# ── Инициализация + миграция ──────────────────────────────────────────────────

async def init_db() -> None:
    """
    Создаёт таблицу users если её нет.
    Автоматически добавляет недостающие колонки через ALTER TABLE.
    """
    task_columns = ""
    for i in TASKS:
        task_columns += f"task_{i} INTEGER NOT NULL DEFAULT 0,\n"
        task_columns += f"ts_{i}   TEXT,\n"

    pool = await _get_pool()
    async with pool.acquire() as conn:
        # Создаём таблицу с полной схемой (для новых БД)
        await conn.execute(f"""
            CREATE TABLE IF NOT EXISTS users (
                user_id      BIGINT PRIMARY KEY,
                username     TEXT,
                {task_columns}
                notified_win INTEGER NOT NULL DEFAULT 0,
                ts_win       TEXT
            )
        """)

        # Миграция: добавляем колонки, которых может не быть в старых БД
        existing_cols = await _get_columns(conn)
        needed_cols: list[tuple[str, str]] = []
        for i in TASKS:
            needed_cols.append((f"task_{i}", "INTEGER NOT NULL DEFAULT 0"))
            needed_cols.append((f"ts_{i}", "TEXT"))
        needed_cols.append(("notified_win", "INTEGER NOT NULL DEFAULT 0"))
        needed_cols.append(("ts_win", "TEXT"))

        for col_name, col_def in needed_cols:
            if col_name not in existing_cols:
                try:
                    await conn.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")
                except Exception:
                    pass  # Колонка уже есть — игнорируем

        # ── Таблицы заданий ──
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id SERIAL PRIMARY KEY,
                task_number INT UNIQUE NOT NULL,
                name VARCHAR(255) NOT NULL,
                description TEXT NOT NULL,
                submission_type VARCHAR(100) NOT NULL,
                reference_photo_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS task_submissions (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                task_id INT NOT NULL REFERENCES tasks(id),
                submission_data JSONB NOT NULL,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_task_submissions_user
            ON task_submissions(user_id)
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_task_submissions_task
            ON task_submissions(task_id)
        """)

        # ── Заполняем задания начальными данными (если таблица пустая) ──
        count = await conn.fetchval("SELECT COUNT(*) FROM tasks")
        if count == 0:
            for task in TASKS_DATA:
                await conn.execute(
                    """
                    INSERT INTO tasks (task_number, name, description, submission_type)
                    VALUES ($1, $2, $3, $4)
                    ON CONFLICT (task_number) DO NOTHING
                    """,
                    task["task_number"],
                    task["name"],
                    task["description"],
                    task["submission_type"],
                )


async def _get_columns(conn: asyncpg.Connection) -> set[str]:
    """Возвращает множество имён колонок таблицы users."""
    rows = await conn.fetch(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = 'users'"
    )
    return {row["column_name"] for row in rows}


# ── Пользователи ──────────────────────────────────────────────────────────────

async def ensure_user(user_id: int, username: str) -> None:
    pool = await _get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO users (user_id, username) VALUES ($1, $2) "
            "ON CONFLICT (user_id) DO UPDATE SET username = EXCLUDED.username",
            user_id, username or "",
        )


async def get_user_tasks(user_id: int) -> dict[int, bool]:
    cols = ", ".join(f"task_{i}" for i in TASKS)
    pool = await _get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"SELECT {cols} FROM users WHERE user_id = $1", user_id
        )
    if row is None:
        return {i: False for i in TASKS}
    return {i: bool(row[f"task_{i}"]) for i in TASKS}


async def complete_task(user_id: int, task_id: int) -> int:
    """
    Отмечает задание выполненным. Возвращает новое суммарное кол-во выполненных.
    """
    now = datetime.now(timezone.utc).isoformat()
    sum_cols = " + ".join(f"task_{i}" for i in TASKS)
    pool = await _get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            f"UPDATE users SET task_{task_id} = 1, ts_{task_id} = $1 WHERE user_id = $2",
            now, user_id,
        )
        row = await conn.fetchrow(
            f"SELECT {sum_cols} AS total FROM users WHERE user_id = $1", user_id
        )
    return int(row["total"]) if row else 0


async def is_task_done(user_id: int, task_id: int) -> bool:
    pool = await _get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"SELECT task_{task_id} FROM users WHERE user_id = $1", user_id
        )
    return bool(row[f"task_{task_id}"]) if row else False


async def was_notified_win(user_id: int) -> bool:
    pool = await _get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT notified_win FROM users WHERE user_id = $1", user_id
        )
    return bool(row["notified_win"]) if row else False


async def mark_notified_win(user_id: int) -> None:
    """Ставит флаг победы и фиксирует точное время достижения порога."""
    now = datetime.now(timezone.utc).isoformat()
    pool = await _get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE users SET notified_win = 1, ts_win = $1 WHERE user_id = $2",
            now, user_id,
        )


# ── Экспорт ───────────────────────────────────────────────────────────────────

def _build_headers() -> list[str]:
    """Заголовки колонок для экспорта."""
    headers = ["user_id", "username"]
    for i in TASKS:
        short_name = TASKS[i][:20]
        headers.append(f"task_{i} | {short_name}")
        headers.append(f"ts_{i} (время выполнения)")
    headers.append("всего выполнено")
    headers.append("ts_win (время победы)")
    return headers


async def _fetch_all_rows() -> list[list]:
    """Выбирает все строки из таблицы users, добавляет вычисляемые поля."""
    task_cols = ", ".join(f"task_{i}, ts_{i}" for i in TASKS)
    sum_expr = " + ".join(f"task_{i}" for i in TASKS)

    pool = await _get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            f"SELECT user_id, username, {task_cols}, {sum_expr} AS total, ts_win "
            f"FROM users ORDER BY ts_win ASC, user_id ASC"
        )
    return [list(r) for r in rows]


async def export_csv() -> bytes:
    rows = await _fetch_all_rows()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_build_headers())
    writer.writerows(rows)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


async def export_xlsx() -> bytes:
    rows = await _fetch_all_rows()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Bingo Results"

    headers = _build_headers()

    # ── Шапка ──
    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", wrap_text=True)

    ws.row_dimensions[1].height = 36

    # ── Данные ──
    done_fill   = PatternFill("solid", fgColor="C6EFCE")   # зелёный — выполнено
    undone_fill = PatternFill("solid", fgColor="FFCCCC")    # красный — не выполнено
    win_font    = Font(bold=True, color="C00000")

    for row_data in rows:
        ws.append(row_data)
        row_idx = ws.max_row

        # Колонки task_N (каждая вторая начиная с 3-й, т.е. индекс 2, 4, 6...)
        col_offset = 3  # первая task_ колонка (1-based)
        for i in TASKS:
            task_col = col_offset + (i - 1) * 2  # позиция колонки task_i
            cell = ws.cell(row=row_idx, column=task_col)
            if cell.value == 1:
                cell.fill = done_fill
                cell.value = "✓"
            else:
                cell.fill = undone_fill
                cell.value = "✗"

        # Колонка «всего выполнено»
        total_col = 3 + len(TASKS) * 2
        total_cell = ws.cell(row=row_idx, column=total_col)
        if isinstance(total_cell.value, int) and total_cell.value >= 6:
            total_cell.font = Font(bold=True, color="375623")

        # Колонка ts_win
        win_col = total_col + 1
        win_cell = ws.cell(row=row_idx, column=win_col)
        if win_cell.value:
            win_cell.font = win_font

    # ── Ширина колонок ──
    ws.column_dimensions["A"].width = 14   # user_id
    ws.column_dimensions["B"].width = 22   # username
    for col in ws.iter_cols(min_col=3, max_col=ws.max_column):
        col_letter = col[0].column_letter
        header_val = str(col[0].value or "")
        if "ts_" in header_val or "время" in header_val or "победы" in header_val:
            ws.column_dimensions[col_letter].width = 28
        elif "task_" in header_val:
            ws.column_dimensions[col_letter].width = 8
        else:
            ws.column_dimensions[col_letter].width = 18

    # Закрепляем первые 2 строки и колонки
    ws.freeze_panes = "C2"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── Задания (tasks) ───────────────────────────────────────────────────────────

async def get_all_tasks() -> list[asyncpg.Record]:
    """Возвращает все задания, отсортированные по номеру."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT * FROM tasks ORDER BY task_number"
        )


async def get_task_by_number(task_number: int) -> asyncpg.Record | None:
    """Возвращает задание по его номеру (1–16)."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT * FROM tasks WHERE task_number = $1", task_number
        )


async def get_task_by_id(task_id: int) -> asyncpg.Record | None:
    """Возвращает задание по первичному ключу."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT * FROM tasks WHERE id = $1", task_id
        )


async def update_task_reference_photo(task_number: int, photo_file_id: str) -> bool:
    """Обновляет reference_photo_url задания. Возвращает True если задание найдено."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE tasks
            SET reference_photo_url = $1, updated_at = CURRENT_TIMESTAMP
            WHERE task_number = $2
            """,
            photo_file_id, task_number,
        )
    return result != "UPDATE 0"


async def update_task_description(task_number: int, description: str) -> bool:
    """Обновляет описание задания. Возвращает True если задание найдено."""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE tasks
            SET description = $1, updated_at = CURRENT_TIMESTAMP
            WHERE task_number = $2
            """,
            description, task_number,
        )
    return result != "UPDATE 0"


async def save_task_submission(
    user_id: int, task_number: int, submission_data: dict
) -> asyncpg.Record | None:
    """Сохраняет сабмишн пользователя. Возвращает запись или None если задание не найдено."""
    import json
    pool = await _get_pool()
    async with pool.acquire() as conn:
        task = await conn.fetchrow(
            "SELECT id FROM tasks WHERE task_number = $1", task_number
        )
        if not task:
            return None
        return await conn.fetchrow(
            """
            INSERT INTO task_submissions (user_id, task_id, submission_data)
            VALUES ($1, $2, $3)
            RETURNING *
            """,
            user_id, task["id"], json.dumps(submission_data),
        )


# ── Сброс данных игры ─────────────────────────────────────────────────────────

async def clear_all_task_submissions() -> None:
    """Удаляет все сабмишны из таблицы task_submissions. Использовать с осторожностью!"""
    pool = await _get_pool()
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM task_submissions")
        logger.info("✅ All task submissions cleared")


async def reset_all_user_progress() -> None:
    """
    Сбрасывает прогресс всех пользователей: обнуляет task_N, ts_N,
    notified_win и ts_win. Определения заданий (таблица tasks) не трогает.
    Использовать с осторожностью!
    """
    reset_cols = ", ".join(
        f"task_{i} = 0, ts_{i} = NULL" for i in TASKS
    )
    pool = await _get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            f"UPDATE users SET {reset_cols}, notified_win = 0, ts_win = NULL"
        )
        logger.info("✅ All user progress reset")
