"""
handlers/admin.py — Хэндлеры для администраторов.

  • Принять / Отклонить пруф
  • Автоматическое поздравление победителя (≥ WIN_THRESHOLD заданий)
  • /export  — Excel
  • /exportcsv — CSV
"""

from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, BufferedInputFile

from config import ADMIN_IDS, ADMIN_CHAT_ID, TASKS, WIN_THRESHOLD
from database import (
    complete_task,
    get_user_tasks,
    was_notified_win,
    mark_notified_win,
    export_csv,
    export_xlsx,
    clear_all_task_submissions,
    reset_all_user_progress,
    _get_pool,
)
from keyboards import main_menu_keyboard
from filters import IsAdmin
from states import ClearGame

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

    # Получаем username из БД через asyncpg
    pool = await _get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT username FROM users WHERE user_id = $1", user_id
        )
    username = row["username"] if row else str(user_id)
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


# ── /clear_game — Очистка данных игры ────────────────────────────────────────

@router.message(Command("clear_game"), IsAdmin())
async def cmd_clear_game(message: Message, state: FSMContext) -> None:
    """Запрашивает подтверждение перед полной очисткой данных игры. Только для админов."""
    await state.set_state(ClearGame.waiting_for_confirmation)
    await message.answer(
        "⚠️ <b>ВНИМАНИЕ!</b>\n\n"
        "Это действие удалит:\n"
        "• Все сабмишны пользователей (<code>task_submissions</code>)\n"
        "• Весь прогресс пользователей (выполненные задания, победные флаги)\n\n"
        "Определения заданий (<code>tasks</code>) останутся нетронутыми.\n\n"
        "<b>Это действие необратимо!</b>\n\n"
        "Введи <code>ОЧИСТИТЬ</code> для подтверждения или /cancel для отмены.",
        parse_mode="HTML",
    )


@router.message(Command("cancel"), IsAdmin(), ClearGame.waiting_for_confirmation)
async def cmd_cancel_clear(message: Message, state: FSMContext) -> None:
    """Отменяет операцию очистки."""
    await state.clear()
    await message.answer("✅ Операция отменена. Данные не тронуты.")


@router.message(ClearGame.waiting_for_confirmation, IsAdmin())
async def cmd_confirm_clear(message: Message, state: FSMContext) -> None:
    """Обрабатывает подтверждение очистки данных игры."""
    if message.text and message.text.strip() == "ОЧИСТИТЬ":
        await state.clear()
        await message.answer("⏳ Очищаю данные игры...")
        await clear_all_task_submissions()
        await reset_all_user_progress()
        await message.answer(
            "✅ <b>Данные игры очищены!</b>\n\n"
            "• Все сабмишны удалены\n"
            "• Прогресс всех пользователей сброшен\n"
            "• Определения заданий сохранены\n\n"
            "Новая игра готова к старту! 🚀",
            parse_mode="HTML",
        )
    else:
        await message.answer(
            "❌ Неверное слово подтверждения.\n\n"
            "Введи <code>ОЧИСТИТЬ</code> для подтверждения или /cancel для отмены.",
            parse_mode="HTML",
        )
