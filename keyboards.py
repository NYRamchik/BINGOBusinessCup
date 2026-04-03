"""
keyboards.py — Все клавиатуры бота.
"""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import TASKS


def main_menu_keyboard(done_tasks: dict[int, bool]) -> InlineKeyboardMarkup:
    """
    Главное меню: сетка 4×4 с кнопками заданий.
    Выполненные задания получают ✅ перед названием.
    """
    builder = InlineKeyboardBuilder()
    for task_id, task_name in TASKS.items():
        label = f"✅ {task_name}" if done_tasks.get(task_id) else task_name
        builder.button(
            text=label,
            callback_data=f"task:{task_id}",
        )
    builder.adjust(4)  # 4 кнопки в ряд → сетка 4×4
    return builder.as_markup()


def admin_review_keyboard(user_id: int, task_id: int) -> InlineKeyboardMarkup:
    """
    Кнопки для админа: Принять / Отклонить.
    """
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Принять",   callback_data=f"approve:{user_id}:{task_id}")
    builder.button(text="❌ Отклонить", callback_data=f"reject:{user_id}:{task_id}")
    builder.adjust(2)
    return builder.as_markup()
