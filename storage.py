import csv
import os
from datetime import datetime
from typing import Dict, Any

CSV_FILE = "leads.csv"
CSV_HEADERS = ["дата", "user_id", "username", "ветка", "ответы", "статус"]


def save_lead_to_csv(
    user_id: int,
    username: str,
    branch: str,
    answers: Dict[str, Any],
    status: str,
) -> None:
    """
    Сохраняет заявку пользователя в файл leads.csv.
    Если файла ещё нет — создаёт его с заголовками.
    """
    file_exists = os.path.isfile(CSV_FILE)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_username = f"@{username}" if username else "нет username"

    # Превращаем словарь ответов в читаемую строку
    answers_str = "; ".join(f"{k}: {v}" for k, v in answers.items() if v)

    with open(CSV_FILE, mode="a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(CSV_HEADERS)
        writer.writerow([now_str, user_id, clean_username, branch, answers_str, status])

    # Вызов заготовки для Google Sheets (пока не активна)
    save_lead_to_google_sheets(
        date_str=now_str,
        user_id=user_id,
        username=clean_username,
        branch=branch,
        answers=answers_str,
        status=status,
    )


def save_lead_to_google_sheets(
    date_str: str,
    user_id: int,
    username: str,
    branch: str,
    answers: str,
    status: str,
) -> None:
    """
    ЗАГОТОВКА для интеграции с Google Sheets.
    Пока ничего не отправляет.

    Чтобы подключить позже:
    1. Установите библиотеку: pip install gspread google-auth
    2. Создайте сервисный аккаунт в Google Cloud и скачайте service_account.json
    3. Выдайте доступ сервисному email к вашей Google-таблице
    4. Раскомментируйте код ниже:

    # import gspread
    # gc = gspread.service_account(filename="service_account.json")
    # sh = gc.open("Zere English School Leads").sheet1
    # sh.append_row([date_str, user_id, username, branch, answers, status])
    """
    pass
