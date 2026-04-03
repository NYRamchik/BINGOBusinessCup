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
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, InputMediaPhoto

from config import TASKS, TASK_DESCRIPTIONS, ADMIN_CHAT_ID
from database import ensure_user, get_user_tasks, is_task_done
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
        f"Выполни любые <b>6 из 16</b> заданий и стань победителем!\n"
        f"Выполнено: <b>{completed}/16</b>\n\n"
        f"Нажми на задание, чтобы увидеть условие и отправить пруф 👇",
        reply_markup=main_menu_keyboard(done),
        parse_mode="HTML",
    )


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

    description = TASK_DESCRIPTIONS[task_id]
    await callback.message.answer(
        f"{description}\n\n"
        f"──────────────────\n"
        f"Отправь пруф: 📸 фото (можно несколько) или ✏️ текст\n"
        f"Для отмены: /cancel",
        parse_mode="HTML",
    )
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
async def proof_photo_received(message: Message, state: FSMContext, bot: Bot) -> None:
    mg_id = message.media_group_id

    if mg_id:
        # ── Часть медиагруппы (несколько фото) ──
        if mg_id not in _media_groups:
            # Первое фото группы — забираем state и планируем отправку
            data = await state.get_data()
            await state.clear()

            _media_groups[mg_id] = {
                "photos":     [],
                "state_data": data,
                "user_id":    message.from_user.id,
                "username":   message.from_user.username or message.from_user.full_name,
                "chat_id":    message.chat.id,
            }
            # Запускаем задачу, которая подождёт все фото и пришлёт их пакетом
            asyncio.create_task(_flush_media_group(mg_id, bot))

        # Добавляем file_id текущего фото (берём наибольшее разрешение)
        _media_groups[mg_id]["photos"].append(message.photo[-1].file_id)

    else:
        # ── Одиночное фото ──
        data = await state.get_data()
        await state.clear()

        task_id = data["task_id"]
        user = message.from_user
        await _send_single_photo(bot, user.id, user.username or user.full_name,
                                 message.photo[-1].file_id, task_id)

        done = await get_user_tasks(user.id)
        await message.answer(
            "⏳ Пруф отправлен на проверку! Ожидай ответа от организаторов.",
            reply_markup=main_menu_keyboard(done),
        )


async def _flush_media_group(mg_id: str, bot: Bot) -> None:
    """
    Ждёт 0.8 сек (пока все фото группы придут), затем пересылает
    их пакетом (send_media_group) в чат админов.
    """
    await asyncio.sleep(0.8)

    group = _media_groups.pop(mg_id, None)
    if not group:
        return

    photos:    list[str] = group["photos"]
    task_id:   int       = group["state_data"]["task_id"]
    user_id:   int       = group["user_id"]
    username:  str       = group["username"]
    chat_id:   int       = group["chat_id"]
    task_name: str       = TASKS[task_id]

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
        # Несколько фото — send_media_group (без кнопок),
        # затем отдельное сообщение с кнопками «Принять / Отклонить»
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

    # Уведомляем пользователя
    try:
        done = await get_user_tasks(user_id)
        await bot.send_message(
            chat_id=chat_id,
            text="⏳ Пруф отправлен на проверку! Ожидай ответа от организаторов.",
            reply_markup=main_menu_keyboard(done),
        )
    except Exception:
        pass


async def _send_single_photo(bot: Bot, user_id: int, username: str,
                              file_id: str, task_id: int) -> None:
    """Пересылает одиночное фото в чат админов."""
    task_name = TASKS[task_id]
    username_display = f"@{username}" if username and not username.lstrip("-").isdigit() else f"ID {user_id}"
    caption = (
        f"📬 <b>Новый пруф</b>\n"
        f"👤 Пользователь: {username_display} (ID: <code>{user_id}</code>)\n"
        f"📋 Задание #{task_id}: <b>{task_name}</b>"
    )
    await bot.send_photo(
        chat_id=ADMIN_CHAT_ID,
        photo=file_id,
        caption=caption,
        reply_markup=admin_review_keyboard(user_id, task_id),
        parse_mode="HTML",
    )


# ── Приём пруфа: ТЕКСТ ───────────────────────────────────────────────────────

@router.message(ProofUpload.waiting_for_proof, F.text)
async def proof_text_received(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    task_id: int = data["task_id"]
    user = message.from_user
    task_name = TASKS[task_id]

    await state.clear()

    username_display = f"@{user.username}" if user.username else user.full_name
    admin_text = (
        f"📬 <b>Новый пруф (текст)</b>\n"
        f"👤 Пользователь: {username_display} (ID: <code>{user.id}</code>)\n"
        f"📋 Задание #{task_id}: <b>{task_name}</b>\n\n"
        f"💬 Текст:\n<i>{message.text}</i>"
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
async def proof_wrong_type(message: Message) -> None:
    await message.answer(
        "⚠️ Пожалуйста, отправь <b>фото</b> (одно или несколько сразу) "
        "или <b>текст</b> в качестве пруфа.\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
