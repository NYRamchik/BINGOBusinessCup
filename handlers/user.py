"""
handlers/user.py — Хэндлеры для обычных пользователей.

Ключевые изменения v2:
  • Поддержка медиагрупп (несколько фото одновременно)
  • 16 заданий с полными описаниями
  • FSM: waiting_for_proof
"""

import asyncio
from collections import defaultdict

from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, InputMediaPhoto

from config import TASKS, TASK_DESCRIPTIONS, TASK_SUBMISSION_TYPES, ADMIN_CHAT_ID
from database import (
    ensure_user,
    get_user_tasks,
    is_task_done,
    get_all_tasks,
    get_task_by_number,
    save_task_submission,
)
from keyboards import main_menu_keyboard, admin_review_keyboard
from states import ProofUpload

router = Router()

# ── Коллектор медиагрупп ──────────────────────────────────────────────────────
# Когда пользователь отправляет несколько фото сразу, Telegram присылает их
# отдельными апдейтами с одинаковым media_group_id.
# Мы собираем все file_id в течение 0.8 сек, затем пересылаем пакетом.

_media_groups: dict[str, dict] = {}
# Структура: { media_group_id: { "photos": [...], "state_data": {...},
#              "user_id": int, "username": str, "chat_id": int } }


# ── /start ────────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user = message.from_user
    await ensure_user(user.id, user.username or user.full_name)

    done = await get_user_tasks(user.id)
    completed = sum(done.values())

    await message.answer(
        f"🎯 <b>BINGO — Business Cup</b>\n\n"
        f"Выполни как можно больше заданий и стань победителем!\n"
        f"Выполнено: <b>{completed}/16</b>\n\n"
        f"Нажми на задание, чтобы увидеть условие и отправить пруф 👇",
        reply_markup=main_menu_keyboard(done),
        parse_mode="HTML",
    )


# ── /tasks — список всех заданий ─────────────────────────────────────────────

@router.message(Command("tasks"))
async def cmd_tasks(message: Message) -> None:
    """Показывает список всех 16 заданий с кратким описанием."""
    tasks_db = await get_all_tasks()

    # Строим текст из БД (актуальные описания) или из конфига как запасной вариант
    lines = ["📋 <b>Задания Business Cup 2026:</b>\n"]

    submission_hints = {
        "photo": "📸 фото",
        "text": "✏️ текст",
        "link": "🔗 ссылка",
        "photo_text": "📸 фото + ✏️ текст",
    }

    if tasks_db:
        for task in tasks_db:
            hint = submission_hints.get(task["submission_type"], task["submission_type"])
            lines.append(
                f"<b>#{task['task_number']}. {task['name']}</b>\n"
                f"  {task['description']}\n"
                f"  <i>Формат сдачи: {hint}</i>"
            )
    else:
        # Запасной вариант — из конфига
        for num, name in TASKS.items():
            hint = submission_hints.get(TASK_SUBMISSION_TYPES.get(num, "photo"), "📸 фото")
            lines.append(f"<b>#{num}. {name}</b>\n  <i>Формат: {hint}</i>")

    text = "\n\n".join(lines)
    if len(text) <= 4096:
        await message.answer(text, parse_mode="HTML")
    else:
        # Отправляем по частям
        chunk = lines[0] + "\n\n"
        for line in lines[1:]:
            if len(chunk) + len(line) + 2 > 4096:
                await message.answer(chunk.strip(), parse_mode="HTML")
                chunk = line + "\n\n"
            else:
                chunk += line + "\n\n"
        if chunk.strip():
            await message.answer(chunk.strip(), parse_mode="HTML")


# ── Нажатие на задание ────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("task:"))
async def task_selected(callback: CallbackQuery, state: FSMContext) -> None:
    task_id = int(callback.data.split(":")[1])
    user = callback.from_user

    if await is_task_done(user.id, task_id):
        await callback.answer("✅ Это задание уже выполнено!", show_alert=True)
        return

    # Сохраняем task_id в FSM
    await state.update_data(task_id=task_id)
    await state.set_state(ProofUpload.waiting_for_proof)

    # Получаем актуальное описание и фото из БД
    task_db = await get_task_by_number(task_id)
    description = TASK_DESCRIPTIONS.get(task_id, f"Задание #{task_id}")

    # Подсказка по формату сдачи
    submission_type = TASK_SUBMISSION_TYPES.get(task_id, "photo")
    if task_db:
        submission_type = task_db["submission_type"]
        description = (
            f"<b>#{task_db['task_number']}. {task_db['name']}</b>\n\n"
            f"{task_db['description']}"
        )

    format_hints = {
        "photo": "📸 фото (можно несколько сразу)",
        "text": "✏️ текст",
        "link": "🔗 ссылку (URL)",
        "photo_text": "📸 фото и ✏️ текст",
    }
    format_hint = format_hints.get(submission_type, "📸 фото или ✏️ текст")

    prompt = (
        f"{description}\n\n"
        f"──────────────────\n"
        f"Отправь пруф: {format_hint}\n"
        f"Для отмены: /cancel"
    )

    # Если есть фото-образец — отправляем его вместе с описанием
    if task_db and task_db["reference_photo_url"]:
        await callback.message.answer_photo(
            photo=task_db["reference_photo_url"],
            caption=prompt,
            parse_mode="HTML",
        )
    else:
        await callback.message.answer(prompt, parse_mode="HTML")

    await callback.answer()


# ── Отмена FSM ────────────────────────────────────────────────────────────────

@router.message(ProofUpload.waiting_for_proof, F.text == "/cancel")
async def cancel_proof(message: Message, state: FSMContext) -> None:
    await state.clear()
    done = await get_user_tasks(message.from_user.id)
    await message.answer(
        "↩️ Отменено. Возвращаемся в меню.",
        reply_markup=main_menu_keyboard(done),
    )
# ── Приём пруфа: ФОТО (одно или медиагруппа) ─────────────────────────────────

@router.message(ProofUpload.waiting_for_proof, F.photo)
async def proof_photo_received(message: Message, state: FSMContext, bot: Bot, album: list[Message] = None) -> None:
    """
    Обрабатывает фото (одно или альбом).
    album — список всех фото из медиагруппы (от AlbumMiddleware)
    """
    data = await state.get_data()
    task_id = data["task_id"]
    user = message.from_user
    await state.clear()

    # Если это альбом (несколько фото) — берём все file_id
    if album:
        photos = [msg.photo[-1].file_id for msg in album]
    else:
        # Одиночное фото
        photos = [message.photo[-1].file_id]

    # Сохраняем сабмишн в БД
    await save_task_submission(user.id, task_id, {"photo_file_ids": photos})

    # Отправляем в админ-чат
    await _send_photos_to_admin(bot, user.id, user.username or user.full_name,
                                photos, task_id)

    # Уведомляем пользователя
    done = await get_user_tasks(user.id)
    await message.answer(
        "⏳ Пруф отправлен на проверку! Ожидай ответа от организаторов.",
        reply_markup=main_menu_keyboard(done),
    )


async def _send_photos_to_admin(bot: Bot, user_id: int, username: str,
                                 photos: list[str], task_id: int) -> None:
    """Отправляет фото (одно или альбом) в чат админов."""
    task_name = TASKS[task_id]
    username_display = f"@{username}" if username and not username.lstrip("-").isdigit() else f"ID {user_id}"
    caption = (
        f"📬 <b>Новый пруф ({len(photos)} фото)</b>\n"
        f"👤 Пользователь: {username_display} (ID: <code>{user_id}</code>)\n"
        f"📋 Задание #{task_id}: <b>{task_name}</b>"
    )

    if len(photos) == 1:
        # Одно фото — обычная отправка с кнопками
        await bot.send_photo(
            chat_id=ADMIN_CHAT_ID,
            photo=photos[0],
            caption=caption,
            reply_markup=admin_review_keyboard(user_id, task_id),
            parse_mode="HTML",
        )
    else:
        # Несколько фото — альбом + кнопки отдельно
        media = [InputMediaPhoto(media=fid) for fid in photos]
        media[0].caption = caption
        media[0].parse_mode = "HTML"

        await bot.send_media_group(chat_id=ADMIN_CHAT_ID, media=media)
        await bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=f"👆 Пруф выше от {username_display} | Задание #{task_id}: <b>{task_name}</b>",
            reply_markup=admin_review_keyboard(user_id, task_id),
            parse_mode="HTML",
        )


# ── Приём пруфа: ТЕКСТ (включая ссылки) ──────────────────────────────────────

@router.message(ProofUpload.waiting_for_proof, F.text)
async def proof_text_received(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    task_id: int = data["task_id"]
    user = message.from_user
    task_name = TASKS[task_id]

    await state.clear()

    # Определяем тип сдачи для правильного отображения в чате админов
    submission_type = TASK_SUBMISSION_TYPES.get(task_id, "text")
    text_content = message.text.strip()

    # Определяем, является ли текст ссылкой
    is_link = text_content.startswith(("http://", "https://", "www."))
    if is_link or submission_type == "link":
        proof_label = "🔗 Ссылка"
        submission_data = {"link": text_content}
    else:
        proof_label = "💬 Текст"
        submission_data = {"text": text_content}

    # Сохраняем сабмишн в БД
    await save_task_submission(user.id, task_id, submission_data)

    username_display = f"@{user.username}" if user.username else user.full_name
    admin_text = (
        f"📬 <b>Новый пруф ({proof_label.lower()})</b>\n"
        f"👤 Пользователь: {username_display} (ID: <code>{user.id}</code>)\n"
        f"📋 Задание #{task_id}: <b>{task_name}</b>\n\n"
        f"{proof_label}:\n<i>{text_content}</i>"
    )

    await bot.send_message(
        chat_id=ADMIN_CHAT_ID,
        text=admin_text,
        reply_markup=admin_review_keyboard(user.id, task_id),
        parse_mode="HTML",
    )

    done = await get_user_tasks(user.id)
    await message.answer(
        "⏳ Пруф отправлен на проверку! Ожидай ответа от организаторов.",
        reply_markup=main_menu_keyboard(done),
    )


# ── Неверный тип сообщения в FSM ─────────────────────────────────────────────

@router.message(ProofUpload.waiting_for_proof)
async def proof_wrong_type(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    task_id = data.get("task_id")
    submission_type = TASK_SUBMISSION_TYPES.get(task_id, "photo") if task_id else "photo"

    format_hints = {
        "photo": "📸 фото (одно или несколько сразу)",
        "text": "✏️ текст",
        "link": "🔗 ссылку (URL)",
        "photo_text": "📸 фото или ✏️ текст",
    }
    hint = format_hints.get(submission_type, "📸 фото или ✏️ текст")

    await message.answer(
        f"⚠️ Для этого задания нужно отправить: {hint}\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
