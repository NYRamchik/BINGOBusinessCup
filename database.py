"""
database.py — Все операции с SQLite через aiosqlite.

Схема таблицы users:
  user_id        INTEGER PRIMARY KEY
  username       TEXT
  task_1..16     INTEGER (0 / 1)
  ts_1..16       TEXT    (ISO timestamp выполнения или NULL)
  notified_win   INTEGER (0/1)
  ts_win         TEXT    (timestamp момента победы)
"""

import aiosqlite
import csv
import io
from datetime import datetime, timezone
from typing import Optional

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

from config import DB_PATH, TASKS, WIN_THRESHOLD


# ── Инициализация + миграция ──────────────────────────────────────────────────

async def init_db() -> None:
    """
    Создаёт таблицу users если её нет.
    Если таблица уже существует (старая схема с 9 заданиями),
    автоматически добавляет недостающие колонки через ALTER TABLE.
    """
    task_columns = ""
    for i in TASKS:
        task_columns += f"task_{i} INTEGER NOT NULL DEFAULT 0,\n"
        task_columns += f"ts_{i}   TEXT,\n"

    async with aiosqlite.connect(DB_PATH) as db:
        # Создаём таблицу с полной схемой (для новых БД)
        await db.execute(f"""
            CREATE TABLE IF NOT EXISTS users (
                user_id      INTEGER PRIMARY KEY,
                username     TEXT,
                {task_columns}
                notified_win INTEGER NOT NULL DEFAULT 0,
                ts_win       TEXT
            )
        """)
        await db.commit()

        # Миграция: добавляем колонки, которых может не быть в старых БД
        existing_cols = await _get_columns(db)
        needed_cols: list[tuple[str, str]] = []
        for i in TASKS:
            needed_cols.append((f"task_{i}", "INTEGER NOT NULL DEFAULT 0"))
            needed_cols.append((f"ts_{i}", "TEXT"))
        needed_cols.append(("notified_win", "INTEGER NOT NULL DEFAULT 0"))
        needed_cols.append(("ts_win", "TEXT"))

        for col_name, col_def in needed_cols:
            if col_name not in existing_cols:
                try:
                    await db.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")
                    await db.commit()
                except Exception:
                    pass  # Колонка уже есть — игнорируем


async def _get_columns(db: aiosqlite.Connection) -> set[str]:
    """Возвращает множество имён колонок таблицы users."""
    async with db.execute("PRAGMA table_info(users)") as cur:
        rows = await cur.fetchall()
    return {row[1] for row in rows}


# ── Пользователи ──────────────────────────────────────────────────────────────

async def ensure_user(user_id: int, username: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
            (user_id, username or ""),
        )
        await db.execute(
            "UPDATE users SET username = ? WHERE user_id = ?",
            (username or "", user_id),
        )
        await db.commit()


async def get_user_tasks(user_id: int) -> dict[int, bool]:
    cols = ", ".join(f"task_{i}" for i in TASKS)
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            f"SELECT {cols} FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
    if row is None:
        return {i: False for i in TASKS}
    return {i: bool(row[idx]) for idx, i in enumerate(TASKS)}


async def complete_task(user_id: int, task_id: int) -> int:
    """
    Отмечает задание выполненным. Возвращает новое суммарное кол-во выполненных.
    """
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"UPDATE users SET task_{task_id} = 1, ts_{task_id} = ? WHERE user_id = ?",
            (now, user_id),
        )
        await db.commit()
        sum_cols = " + ".join(f"task_{i}" for i in TASKS)
        async with db.execute(
            f"SELECT {sum_cols} FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
    return int(row[0]) if row else 0


async def is_task_done(user_id: int, task_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            f"SELECT task_{task_id} FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
    return bool(row[0]) if row else False


async def get_user_username(user_id: int) -> Optional[str]:
    """Returns the stored username for a given user_id, or None if not found."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT username FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
    return row[0] if row else None


async def was_notified_win(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT notified_win FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
    return bool(row[0]) if row else False


async def mark_notified_win(user_id: int) -> None:
    """Ставит флаг победы и фиксирует точное время достижения порога."""
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET notified_win = 1, ts_win = ? WHERE user_id = ?",
            (now, user_id),
        )
        await db.commit()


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

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            f"SELECT user_id, username, {task_cols}, {sum_expr} as total, ts_win "
            f"FROM users ORDER BY ts_win ASC, user_id ASC"
        ) as cur:
            rows = await cur.fetchall()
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
