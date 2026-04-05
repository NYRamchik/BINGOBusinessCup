"""
handlers/admin.py — Хэндлеры для администраторов.

  • Принять / Отклонить пруф
  • Автоматическое поздравление победителя (≥ WIN_THRESHOLD заданий)
  • /export  — Excel
  • /exportcsv — CSV
"""

import aiosqlite

from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message, BufferedInputFile

from config import ADMIN_IDS, ADMIN_CHAT_ID, TASKS, WIN_THRESHOLD, DB_PATH
from database import (
    complete_task,
    get_user_tasks,
    was_notified_win,
    mark_notified_win,
    export_csv,
    export_xlsx,
)
from keyboards import main_menu_keyboard
from filters import IsAdmin

router = Router()


# ── Принять пруф ──────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("approve:"))
async def approve_task(callback: CallbackQuery, bot: Bot) -> None:
    _, user_id_str, task_id_str = callback.data.split(":")
    user_id  = int(user_id_str)
    task_id  = int(task_id_str)
    task_name = TASKS[task_id]

    total_done = await complete_task(user_id, task_id)

    # ── Уведомляем пользователя ──
    done_map = await get_user_tasks(user_id)
    try:
        await bot.send_message(
            chat_id=user_id,
            text=(
                f"🎉 <b>Задание засчитано!</b>\n"
                f"📋 #{task_id}: {task_name}\n\n"
                f"Прогресс: <b>{total_done}/16</b> ✅"
            ),
            reply_markup=main_menu_keyboard(done_map),
            parse_mode="HTML",
        )
    except Exception:
        pass

    # ── Убираем кнопки в чате админов ──
    admin_name = callback.from_user.full_name
    suffix = f"\n\n✅ <b>Одобрено</b> — {admin_name}"
    try:
        if callback.message.photo:
            new_caption = (callback.message.caption or "") + suffix
            await callback.message.edit_caption(caption=new_caption, parse_mode="HTML")
        else:
            new_text = (callback.message.text or "") + suffix
            await callback.message.edit_text(text=new_text, parse_mode="HTML")
    except Exception:
        pass

    await callback.answer(f"✅ Задание «{task_name}» одобрено!")

    # ── Проверка победителя ──
    await _check_winner(bot, user_id, total_done)


# ── Отклонить пруф ────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("reject:"))
async def reject_task(callback: CallbackQuery, bot: Bot) -> None:
    _, user_id_str, task_id_str = callback.data.split(":")
    user_id  = int(user_id_str)
    task_id  = int(task_id_str)
    task_name = TASKS[task_id]

    try:
        await bot.send_message(
            chat_id=user_id,
            text=(
                f"😔 <b>Пруф отклонён</b>\n"
                f"📋 Задание #{task_id}: {task_name}\n\n"
                f"Попробуй ещё раз с другим пруфом."
            ),
            parse_mode="HTML",
        )
    except Exception:
        pass

    admin_name = callback.from_user.full_name
    suffix = f"\n\n❌ <b>Отклонено</b> — {admin_name}"
    try:
        if callback.message.photo:
            new_caption = (callback.message.caption or "") + suffix
            await callback.message.edit_caption(caption=new_caption, parse_mode="HTML")
        else:
            new_text = (callback.message.text or "") + suffix
            await callback.message.edit_text(text=new_text, parse_mode="HTML")
    except Exception:
        pass

    await callback.answer("❌ Пруф отклонён.")


# ── Логика победителя ─────────────────────────────────────────────────────────

async def _check_winner(bot: Bot, user_id: int, total_done: int) -> None:
    if total_done < WIN_THRESHOLD:
        return
    if await was_notified_win(user_id):
        return

    await mark_notified_win(user_id)

    # Получаем username из БД
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT username FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
    username = row[0] if row else str(user_id)
    username_display = (
        f"@{username}"
        if username and not username.lstrip("-").isdigit()
        else f"ID {user_id}"
    )

    # Поздравляем пользователя
    try:
        await bot.send_message(
            chat_id=user_id,
            text=(
                "🏆 <b>БИНГО! Поздравляем!</b>\n\n"
                f"Ты выполнил(а) <b>{WIN_THRESHOLD} заданий</b> — "
                "ты один из победителей Business Cup! 🎉\n\n"
                "Организаторы скоро свяжутся с тобой. Спасибо за участие!"
            ),
            parse_mode="HTML",
        )
    except Exception:
        pass

    # Уведомляем чат админов
    try:
        await bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=(
                f"🏆 <b>ПОБЕДИТЕЛЬ!</b>\n\n"
                f"Пользователь {username_display} (ID: <code>{user_id}</code>) "
                f"выполнил(а) {WIN_THRESHOLD} заданий из 16!\n"
                f"Время победы зафиксировано в классной базе данных."
            ),
            parse_mode="HTML",
        )
    except Exception:
        pass


# ── /export — Excel ───────────────────────────────────────────────────────────

@router.message(Command("export"), IsAdmin())
async def cmd_export(message: Message) -> None:
    await message.answer("⏳ Формирую Excel-отчёт...")
    xlsx_bytes = await export_xlsx()
    await message.answer_document(
        document=BufferedInputFile(xlsx_bytes, filename="bingo_results.xlsx"),
        caption=(
            "📊 <b>Результаты BINGO</b>\n"
            "Зелёный ✓ — выполнено | Красный ✗ — не выполнено\n"
            "Колонка <i>ts_win</i> — время достижения классного победного порога"
        ),
        parse_mode="HTML",
    )


@router.message(Command("exportcsv"), IsAdmin())
async def cmd_export_csv(message: Message) -> None:
    csv_bytes = await export_csv()
    await message.answer_document(
        document=BufferedInputFile(csv_bytes, filename="bingo_results.csv"),
        caption="📊 Результаты BINGO (CSV)",
    )
