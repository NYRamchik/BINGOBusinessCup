"""
handlers/admin_tasks.py — Управление заданиями Business Cup для администраторов.

Команды:
  /upload_task  — загрузить/обновить фото и описание задания
  /edit_desc    — изменить только описание задания
  /list_tasks   — показать список всех заданий с их статусом
"""

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from config import ADMIN_IDS
from database import (
    get_all_tasks,
    get_task_by_number,
    update_task_reference_photo,
    update_task_description,
)
from filters import IsAdmin

router = Router()


# ── FSM-состояния ─────────────────────────────────────────────────────────────

class TaskManagement(StatesGroup):
    """Состояния для загрузки/редактирования задания."""
    waiting_for_task_number = State()
    waiting_for_photo = State()
    waiting_for_description = State()


class TaskDescEdit(StatesGroup):
    """Состояния для редактирования только описания."""
    waiting_for_task_number = State()
    waiting_for_description = State()


# ── Вспомогательная проверка прав ─────────────────────────────────────────────

def _is_admin(message: Message) -> bool:
    return message.from_user.id in ADMIN_IDS


# ── /upload_task — загрузить фото + описание ──────────────────────────────────

@router.message(Command("upload_task"))
async def upload_task_start(message: Message, state: FSMContext) -> None:
    if not _is_admin(message):
        await message.answer("❌ Только админы могут загружать задания")
        return

    await message.answer(
        "📝 Введи номер задания (1–16):\n\n"
        "Для отмены: /cancel"
    )
    await state.set_state(TaskManagement.waiting_for_task_number)


@router.message(TaskManagement.waiting_for_task_number)
async def upload_task_number(message: Message, state: FSMContext) -> None:
    if message.text and message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("↩️ Отменено.")
        return

    try:
        task_number = int(message.text.strip())
    except (ValueError, AttributeError):
        await message.answer("❌ Введи число от 1 до 16")
        return

    if not 1 <= task_number <= 16:
        await message.answer("❌ Номер должен быть от 1 до 16")
        return

    task = await get_task_by_number(task_number)
    if not task:
        await message.answer(f"❌ Задание #{task_number} не найдено в базе данных")
        return

    await state.update_data(task_number=task_number)
    await message.answer(
        f"📸 Отправь <b>фото-образец</b> для задания #{task_number} «{task['name']}»:\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await state.set_state(TaskManagement.waiting_for_photo)


@router.message(TaskManagement.waiting_for_photo, F.photo)
async def upload_task_photo(message: Message, state: FSMContext) -> None:
    photo_file_id = message.photo[-1].file_id
    await state.update_data(photo_file_id=photo_file_id)

    data = await state.get_data()
    task_number = data["task_number"]

    await message.answer(
        f"✅ Фото загружено!\n\n"
        f"Теперь отправь <b>описание</b> для задания #{task_number}:\n\n"
        "Для отмены: /cancel",
        parse_mode="HTML",
    )
    await state.set_state(TaskManagement.waiting_for_description)


@router.message(TaskManagement.waiting_for_photo)
async def upload_task_photo_wrong(message: Message) -> None:
    if message.text and message.text.strip() == "/cancel":
        return  # handled by cancel handler below
    await message.answer("⚠️ Пожалуйста, отправь именно <b>фото</b>.", parse_mode="HTML")


@router.message(TaskManagement.waiting_for_description)
async def upload_task_description(message: Message, state: FSMContext) -> None:
    if message.text and message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("↩️ Отменено.")
        return

    if not message.text:
        await message.answer("⚠️ Пожалуйста, отправь текстовое описание.")
        return

    data = await state.get_data()
    task_number = data["task_number"]
    photo_file_id = data.get("photo_file_id")
    description = message.text.strip()

    # Обновляем фото и описание
    if photo_file_id:
        await update_task_reference_photo(task_number, photo_file_id)
    await update_task_description(task_number, description)

    await state.clear()
    await message.answer(
        f"✅ Задание #{task_number} обновлено!\n"
        f"• Фото: {'загружено' if photo_file_id else 'не изменено'}\n"
        f"• Описание: обновлено"
    )


# ── /edit_desc — изменить только описание ─────────────────────────────────────

@router.message(Command("edit_desc"))
async def edit_desc_start(message: Message, state: FSMContext) -> None:
    if not _is_admin(message):
        await message.answer("❌ Только админы могут редактировать задания")
        return

    await message.answer(
        "✏️ Введи номер задания (1–16), описание которого хочешь изменить:\n\n"
        "Для отмены: /cancel"
    )
    await state.set_state(TaskDescEdit.waiting_for_task_number)


@router.message(TaskDescEdit.waiting_for_task_number)
async def edit_desc_number(message: Message, state: FSMContext) -> None:
    if message.text and message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("↩️ Отменено.")
        return

    try:
        task_number = int(message.text.strip())
    except (ValueError, AttributeError):
        await message.answer("❌ Введи число от 1 до 16")
        return

    if not 1 <= task_number <= 16:
        await message.answer("❌ Номер должен быть от 1 до 16")
        return

    task = await get_task_by_number(task_number)
    if not task:
        await message.answer(f"❌ Задание #{task_number} не найдено в базе данных")
        return

    await state.update_data(task_number=task_number)
    await message.answer(
        f"✏️ Текущее описание задания #{task_number} «{task['name']}»:\n\n"
        f"<i>{task['description']}</i>\n\n"
        "Отправь новое описание:",
        parse_mode="HTML",
    )
    await state.set_state(TaskDescEdit.waiting_for_description)


@router.message(TaskDescEdit.waiting_for_description)
async def edit_desc_text(message: Message, state: FSMContext) -> None:
    if message.text and message.text.strip() == "/cancel":
        await state.clear()
        await message.answer("↩️ Отменено.")
        return

    if not message.text:
        await message.answer("⚠️ Пожалуйста, отправь текстовое описание.")
        return

    data = await state.get_data()
    task_number = data["task_number"]
    description = message.text.strip()

    updated = await update_task_description(task_number, description)
    await state.clear()

    if updated:
        await message.answer(f"✅ Описание задания #{task_number} обновлено!")
    else:
        await message.answer(f"❌ Не удалось обновить задание #{task_number}")


# ── /list_tasks — список всех заданий ─────────────────────────────────────────

@router.message(Command("list_tasks"), IsAdmin())
async def list_tasks(message: Message) -> None:
    tasks = await get_all_tasks()

    if not tasks:
        await message.answer("📋 Задания не найдены в базе данных.")
        return

    lines = ["📋 <b>Все задания Business Cup:</b>\n"]
    for task in tasks:
        photo_status = "✅" if task["reference_photo_url"] else "❌"
        lines.append(
            f"<b>#{task['task_number']}</b> {task['name']}\n"
            f"  Тип: <code>{task['submission_type']}</code> | Фото: {photo_status}"
        )

    # Разбиваем на части если текст слишком длинный
    text = "\n".join(lines)
    if len(text) <= 4096:
        await message.answer(text, parse_mode="HTML")
    else:
        # Отправляем по частям
        chunk = lines[0] + "\n"
        for line in lines[1:]:
            if len(chunk) + len(line) + 1 > 4096:
                await message.answer(chunk, parse_mode="HTML")
                chunk = line + "\n"
            else:
                chunk += line + "\n"
        if chunk.strip():
            await message.answer(chunk, parse_mode="HTML")
