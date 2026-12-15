import asyncio
import html
import logging
from datetime import datetime
from typing import Dict, Any, List, Tuple

from aiogram import Router, F, Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    User,
)

from config import load_config
import texts
from storage import save_lead_to_csv

router = Router()
config = load_config()

# Хранилище для фоновых задач напоминания (user_id -> asyncio.Task)
reminder_tasks: Dict[int, asyncio.Task] = {}
# Множество пользователей, которым напоминание уже было отправлено (не более 1 раза)
reminded_users: set[int] = set()
# Хранилище источника перехода для каждого пользователя (user_id -> "Instagram" / "TikTok" / "Прямой переход")
user_sources: Dict[int, str] = {}

SOURCE_LABELS = {
    "inst": "Instagram",
    "instagram": "Instagram",
    "ig": "Instagram",
    "tiktok": "TikTok",
    "tt": "TikTok",
}


# ================= СОСТОЯНИЯ (FSM) =================
class QuizStates(StatesGroup):
    # Ветка 1: Учить английский
    eng_level = State()
    eng_goal = State()
    eng_format = State()
    # Ветка 2: IELTS
    ielts_date = State()
    ielts_score = State()
    ielts_format = State()


# ================= КЛАВИАТУРЫ =================
def build_kb(rows: List[List[Tuple[str, str]]], include_nav: bool = True) -> InlineKeyboardMarkup:
    """
    Собирает inline-клавиатуру.
    В каждом сообщении добавляет нижний ряд с кнопками 'Написать менеджеру' и 'В начало'.
    """
    inline_keyboard = []
    for row in rows:
        inline_keyboard.append(
            [InlineKeyboardButton(text=text, callback_data=cb) for text, cb in row]
        )

    if include_nav:
        inline_keyboard.append(
            [
                InlineKeyboardButton(text=texts.BTN_CONTACT_MANAGER, callback_data="nav:manager"),
                InlineKeyboardButton(text=texts.BTN_HOME, callback_data="nav:home"),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=inline_keyboard)


def get_start_kb() -> InlineKeyboardMarkup:
    """Клавиатура стартового экрана (/start)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts.BTN_LEARN_ENGLISH, callback_data="branch:eng")],
            [InlineKeyboardButton(text=texts.BTN_IELTS, callback_data="branch:ielts")],
            [InlineKeyboardButton(text=texts.BTN_WITH_ZERE, callback_data="branch:zere")],
            [
                InlineKeyboardButton(text=texts.BTN_CONTACT_MANAGER, callback_data="nav:manager"),
                InlineKeyboardButton(text=texts.BTN_HOME, callback_data="nav:home"),
            ],
        ]
    )


def get_manager_link_kb() -> InlineKeyboardMarkup:
    """Клавиатура с прямой ссылкой на менеджера и возвратом в начало."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=texts.BTN_CONTACT_MANAGER,
                    url=f"https://t.me/{config.manager_username}",
                )
            ],
            [InlineKeyboardButton(text=texts.BTN_HOME, callback_data="nav:home")],
        ]
    )


# ================= УВЕДОМЛЕНИЕ АДМИНА И НАПОМИНАНИЯ =================
async def notify_admin_and_save(
    bot: Bot,
    user: User,
    status: str,
    data: Dict[str, Any],
) -> None:
    """Отправляет карточку заявки ADMIN_ID и сохраняет строку в leads.csv."""
    branch = data.get("branch", "Прямое обращение")
    source = user_sources.get(user.id, "Прямой переход")
    level = data.get("level", "—")
    goal = data.get("goal", "—")
    fmt = data.get("format", "—")
    exam_date = data.get("exam_date", "—")
    score = data.get("score", "—")

    # Сохраняем в CSV
    answers_dict = {
        "Источник": source,
        "Уровень": level if level != "—" else None,
        "Цель": goal if goal != "—" else None,
        "Формат": fmt if fmt != "—" else None,
        "Экзамен": exam_date if exam_date != "—" else None,
        "Балл": score if score != "—" else None,
    }
    save_lead_to_csv(
        user_id=user.id,
        username=user.username or "",
        branch=branch,
        answers=answers_dict,
        status=status,
    )

    # Формируем сообщение для ADMIN_ID
    full_name = html.escape(user.full_name or "Без имени")
    username_str = f"@{html.escape(user.username)}" if user.username else "нет username"
    user_link = f"tg://user?id={user.id}"
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    lines = [
        f"🔔 <b>Новая заявка ({html.escape(status)})</b>",
        f"📍 <b>Откуда пришёл:</b> {html.escape(source)}",
        f"👤 <b>Имя:</b> <a href='{user_link}'>{full_name}</a>",
        f"📱 <b>Username:</b> {username_str}",
        f"🔗 <b>Ссылка по ID:</b> <code>{user_link}</code>",
        f"🌿 <b>Ветка:</b> {html.escape(branch)}",
    ]

    if branch == texts.BTN_LEARN_ENGLISH:
        lines.extend(
            [
                f"📊 <b>Уровень:</b> {html.escape(level)}",
                f"🎯 <b>Цель:</b> {html.escape(goal)}",
                f"👥 <b>Формат:</b> {html.escape(fmt)}",
            ]
        )
    elif branch == texts.BTN_IELTS:
        lines.extend(
            [
                f"📅 <b>Когда экзамен:</b> {html.escape(exam_date)}",
                f"🏆 <b>Нужный балл:</b> {html.escape(score)}",
                f"👥 <b>Формат:</b> {html.escape(fmt)}",
            ]
        )

    lines.append(f"🕒 <b>Время:</b> {now_str}")
    admin_text = "\n".join(lines)

    for admin_id in config.admin_ids:
        try:
            await bot.send_message(chat_id=admin_id, text=admin_text)
        except Exception as e:
            logging.error(f"Не удалось отправить уведомление ADMIN_ID ({admin_id}): {e}")


def cancel_reminder(user_id: int) -> None:
    """Отменяет запланированное напоминание, если пользователь нажал на кнопку записи или менеджера."""
    task = reminder_tasks.pop(user_id, None)
    if task and not task.done():
        task.cancel()


def schedule_reminder(bot: Bot, user_id: int) -> None:
    """Планирует одно мягкое напоминание через 24 часа, если оно ещё не отправлялось."""
    if user_id in reminded_users:
        return

    cancel_reminder(user_id)

    async def _send_reminder():
        try:
            await asyncio.sleep(config.reminder_delay_seconds)
            if user_id in reminded_users:
                return
            reminded_users.add(user_id)
            await bot.send_message(
                chat_id=user_id,
                text=texts.REMINDER_TEXT,
                reply_markup=build_kb([], include_nav=True),
            )
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logging.error(f"Ошибка при отправке напоминания пользователю {user_id}: {e}")
        finally:
            reminder_tasks.pop(user_id, None)

    reminder_tasks[user_id] = asyncio.create_task(_send_reminder())


async def safe_answer_cb(callback: CallbackQuery) -> None:
    """Безопасно закрывает загрузку кнопки, даже если интернет задержал запрос."""
    try:
        await safe_answer_cb(callback)
    except TelegramBadRequest:
        pass


async def safe_edit_text(callback: CallbackQuery, text: str, reply_markup: InlineKeyboardMarkup) -> None:
    """Редактирует сообщение без ошибки, если пользователь нажал ту же кнопку дважды."""
    try:
        await callback.message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e):
            await callback.message.answer(text, reply_markup=reply_markup)


# ================= ОБРАБОТЧИКИ: СТАРТ И НАВИГАЦИЯ =================
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, command: CommandObject) -> None:
    """Приветствие по команде /start и сохранение источника перехода (например, ?start=inst или ?start=tiktok)."""
    await state.clear()
    raw_arg = (command.args or "").strip().lower()
    if raw_arg:
        user_sources[message.from_user.id] = SOURCE_LABELS.get(raw_arg, raw_arg)
    elif message.from_user.id not in user_sources:
        user_sources[message.from_user.id] = "Прямой переход"

    await message.answer(texts.START_TEXT, reply_markup=get_start_kb())


@router.callback_query(F.data == "nav:home")
async def cb_home(callback: CallbackQuery, state: FSMContext) -> None:
    """Возврат в главное меню по кнопке 'В начало'."""
    await state.clear()
    await safe_edit_text(callback, texts.START_TEXT, reply_markup=get_start_kb())
    await safe_answer_cb(callback)


@router.callback_query(F.data == "nav:manager")
async def cb_contact_manager(callback: CallbackQuery, state: FSMContext) -> None:
    """Кнопка 'Написать менеджеру' в любом месте бота."""
    cancel_reminder(callback.from_user.id)
    data = await state.get_data()

    await notify_admin_and_save(
        bot=callback.bot,
        user=callback.from_user,
        status="написал менеджеру",
        data=data,
    )

    await callback.message.answer(
        texts.get_manager_contact_text(config.manager_username),
        reply_markup=get_manager_link_kb(),
    )
    await safe_answer_cb(callback)


# ================= ВЕТКА 1: УЧИТЬ АНГЛИЙСКИЙ =================
ENG_LEVELS = ["A1 (с нуля)", "A2", "B1", "B2", "Не знаю"]
ENG_GOALS = ["Говорить свободно", "Работа", "Учёба или переезд", "Другое"]
FORMATS = ["Индивидуально", "Мини-группа (3-5 человек)"]


@router.callback_query(F.data == "branch:eng")
async def cb_branch_eng(callback: CallbackQuery, state: FSMContext) -> None:
    """Шаг 1 ветки 'Учить английский': выбор уровня."""
    await state.clear()
    await state.update_data(branch=texts.BTN_LEARN_ENGLISH)
    await state.set_state(QuizStates.eng_level)

    rows = [[(lvl, f"eng_lvl:{idx}")] for idx, lvl in enumerate(ENG_LEVELS)]
    await callback.message.edit_text(texts.ENG_STEP_1_LEVEL, reply_markup=build_kb(rows))
    await safe_answer_cb(callback)


@router.callback_query(QuizStates.eng_level, F.data.startswith("eng_lvl:"))
async def cb_eng_level(callback: CallbackQuery, state: FSMContext) -> None:
    """Шаг 2 ветки 'Учить английский': выбор цели."""
    idx = int(callback.data.split(":")[1])
    level = ENG_LEVELS[idx]
    await state.update_data(level=level)
    await state.set_state(QuizStates.eng_goal)

    rows = [[(goal, f"eng_goal:{i}")] for i, goal in enumerate(ENG_GOALS)]
    await callback.message.edit_text(texts.ENG_STEP_2_GOAL, reply_markup=build_kb(rows))
    await safe_answer_cb(callback)


@router.callback_query(QuizStates.eng_goal, F.data.startswith("eng_goal:"))
async def cb_eng_goal(callback: CallbackQuery, state: FSMContext) -> None:
    """Шаг 3 ветки 'Учить английский': выбор формата."""
    idx = int(callback.data.split(":")[1])
    goal = ENG_GOALS[idx]
    await state.update_data(goal=goal)
    await state.set_state(QuizStates.eng_format)

    rows = [[(fmt, f"eng_fmt:{i}")] for i, fmt in enumerate(FORMATS)]
    await callback.message.edit_text(texts.ENG_STEP_3_FORMAT, reply_markup=build_kb(rows))
    await safe_answer_cb(callback)


@router.callback_query(QuizStates.eng_format, F.data.startswith("eng_fmt:"))
async def cb_eng_format(callback: CallbackQuery, state: FSMContext) -> None:
    """Результат ветки 'Учить английский' (Шаг 4)."""
    idx = int(callback.data.split(":")[1])
    fmt = FORMATS[idx]
    await state.update_data(format=fmt)
    data = await state.get_data()

    result_text = texts.get_general_result_text(level=data["level"], fmt=fmt)
    rows = [[(texts.BTN_BOOK_DIAGNOSTIC, "action:book_diag")]]

    await callback.message.edit_text(result_text, reply_markup=build_kb(rows))
    await safe_answer_cb(callback)

    # Уведомляем админа о просмотре цен и ставим таймер напоминания на 24ч
    await notify_admin_and_save(
        bot=callback.bot,
        user=callback.from_user,
        status="просмотрел цены",
        data=data,
    )
    schedule_reminder(callback.bot, callback.from_user.id)


# ================= ВЕТКА 2: IELTS =================
IELTS_DATES = ["1-2 месяца", "3-4 месяца", "Позже", "Пока не знаю"]
IELTS_SCORES = ["6.0", "6.5", "7.0+"]


@router.callback_query(F.data == "branch:ielts")
async def cb_branch_ielts(callback: CallbackQuery, state: FSMContext) -> None:
    """Шаг 1 ветки IELTS: когда экзамен."""
    await state.clear()
    await state.update_data(branch=texts.BTN_IELTS)
    await state.set_state(QuizStates.ielts_date)

    rows = [[(dt, f"ielts_dt:{idx}")] for idx, dt in enumerate(IELTS_DATES)]
    await callback.message.edit_text(texts.IELTS_STEP_1_DATE, reply_markup=build_kb(rows))
    await safe_answer_cb(callback)


@router.callback_query(QuizStates.ielts_date, F.data.startswith("ielts_dt:"))
async def cb_ielts_date(callback: CallbackQuery, state: FSMContext) -> None:
    """Шаг 2 ветки IELTS: нужный балл."""
    idx = int(callback.data.split(":")[1])
    exam_date = IELTS_DATES[idx]
    await state.update_data(exam_date=exam_date)
    await state.set_state(QuizStates.ielts_score)

    rows = [[(sc, f"ielts_sc:{i}") for i, sc in enumerate(IELTS_SCORES)]]
    await callback.message.edit_text(texts.IELTS_STEP_2_SCORE, reply_markup=build_kb(rows))
    await safe_answer_cb(callback)


@router.callback_query(QuizStates.ielts_score, F.data.startswith("ielts_sc:"))
async def cb_ielts_score(callback: CallbackQuery, state: FSMContext) -> None:
    """Шаг 3 ветки IELTS: выбор формата."""
    idx = int(callback.data.split(":")[1])
    score = IELTS_SCORES[idx]
    await state.update_data(score=score)
    await state.set_state(QuizStates.ielts_format)

    rows = [[(fmt, f"ielts_fmt:{i}")] for i, fmt in enumerate(FORMATS)]
    await callback.message.edit_text(texts.IELTS_STEP_3_FORMAT, reply_markup=build_kb(rows))
    await safe_answer_cb(callback)


@router.callback_query(QuizStates.ielts_format, F.data.startswith("ielts_fmt:"))
async def cb_ielts_format(callback: CallbackQuery, state: FSMContext) -> None:
    """Результат ветки IELTS (Шаг 4)."""
    idx = int(callback.data.split(":")[1])
    fmt = FORMATS[idx]
    await state.update_data(format=fmt)
    data = await state.get_data()

    result_text = texts.get_ielts_result_text(
        exam_date=data["exam_date"],
        score=data["score"],
        fmt=fmt,
    )
    rows = [[(texts.BTN_BOOK_DIAGNOSTIC, "action:book_diag")]]

    await callback.message.edit_text(result_text, reply_markup=build_kb(rows))
    await safe_answer_cb(callback)

    await notify_admin_and_save(
        bot=callback.bot,
        user=callback.from_user,
        status="просмотрел цены",
        data=data,
    )
    schedule_reminder(callback.bot, callback.from_user.id)


# ================= ВЕТКА 3: ЗАНЯТИЯ С ЗЕРЕ =================
@router.callback_query(F.data == "branch:zere")
async def cb_branch_zere(callback: CallbackQuery, state: FSMContext) -> None:
    """Показ описания и цены занятий с Зере."""
    await state.clear()
    await state.update_data(branch=texts.BTN_WITH_ZERE, format="Индивидуально с Зере")
    data = await state.get_data()

    rows = [[(texts.BTN_WAITLIST_ZERE, "action:waitlist_zere")]]
    await callback.message.edit_text(texts.get_zere_result_text(), reply_markup=build_kb(rows))
    await safe_answer_cb(callback)

    await notify_admin_and_save(
        bot=callback.bot,
        user=callback.from_user,
        status="просмотрел цены",
        data=data,
    )
    schedule_reminder(callback.bot, callback.from_user.id)


# ================= ЗАПИСЬ НА ДИАГНОСТИКУ / В ЛИСТ ОЖИДАНИЯ =================
@router.callback_query(F.data.in_({"action:book_diag", "action:waitlist_zere"}))
async def cb_booking_action(callback: CallbackQuery, state: FSMContext) -> None:
    """Обработка кнопок 'Записаться на диагностику' и 'Хочу в группу ожидания'."""
    cancel_reminder(callback.from_user.id)
    data = await state.get_data()

    status = (
        "хочет диагностику"
        if callback.data == "action:book_diag"
        else "хочет в группу ожидания (Занятия с Зере)"
    )

    await notify_admin_and_save(
        bot=callback.bot,
        user=callback.from_user,
        status=status,
        data=data,
    )

    await callback.message.answer(
        texts.BOOKING_CONFIRM_TEXT,
        reply_markup=build_kb([], include_nav=True),
    )
    await safe_answer_cb(callback)


# ================= ЛЮБОЕ СООБЩЕНИЕ, НАПИСАННОЕ ВРУЧНУЮ → МЕНЕДЖЕРУ =================
# Этот обработчик должен стоять последним: он ловит всё, что не поймали кнопки и квиз.
@router.message()
async def forward_any_message_to_manager(message: Message, state: FSMContext) -> None:
    """Пересылает менеджеру любое сообщение, которое человек написал боту сам (текст, голосовое, фото)."""
    user = message.from_user
    if user is None or user.id in config.admin_ids:
        return

    username = f"@{user.username}" if user.username else "без username"
    source = user_sources.get(user.id, "Прямой переход")
    header = (
        f"✉️ Сообщение в бота\n"
        f"От: {user.full_name} ({username})\n"
        f"ID: {user.id} · Источник: {source}"
    )

    for admin_id in config.admin_ids:
        try:
            await message.bot.send_message(chat_id=admin_id, text=header, parse_mode=None)
            await message.forward(chat_id=admin_id)
        except Exception as e:
            logging.error(f"Не удалось переслать сообщение менеджеру ({admin_id}): {e}")

    await message.answer(
        "Спасибо! Передали ваше сообщение менеджеру, она напишет вам в Telegram. "
        "Если удобнее, напишите ей напрямую по кнопке ниже.",
        reply_markup=get_manager_link_kb(),
    )
