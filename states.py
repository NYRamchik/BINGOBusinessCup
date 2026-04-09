"""
states.py — FSM-состояния для загрузки пруфов.
"""

from aiogram.fsm.state import State, StatesGroup


class ProofUpload(StatesGroup):
    """Пользователь находится в режиме отправки пруфа для конкретного задания."""
    waiting_for_proof = State()


class ClearGame(StatesGroup):
    """Ожидание подтверждения от администратора перед очисткой данных игры."""
    waiting_for_confirmation = State()
