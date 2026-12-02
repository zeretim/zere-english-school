import os
from dataclasses import dataclass
from dotenv import load_dotenv

# Загружаем переменные из файла .env
load_dotenv()


@dataclass
class Config:
    bot_token: str
    admin_id: int
    manager_username: str
    reminder_delay_seconds: int


def load_config() -> Config:
    """Читает настройки из .env и проверяет, что все обязательные поля заполнены."""
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    admin_id_raw = os.getenv("ADMIN_ID", "").strip()
    manager_username = os.getenv("MANAGER_USERNAME", "").strip().lstrip("@")

    # Для удобства тестирования можно переопределить задержку напоминания в часах через REMINDER_HOURS (по умолчанию 24 часа)
    reminder_hours = float(os.getenv("REMINDER_HOURS", "24").strip() or "24")

    if not bot_token:
        raise ValueError("Ошибка: BOT_TOKEN не указан в файле .env")
    if not admin_id_raw or not admin_id_raw.lstrip("-").isdigit():
        raise ValueError("Ошибка: ADMIN_ID должен быть числом в файле .env")
    if not manager_username:
        raise ValueError("Ошибка: MANAGER_USERNAME не указан в файле .env")

    return Config(
        bot_token=bot_token,
        admin_id=int(admin_id_raw),
        manager_username=manager_username,
        reminder_delay_seconds=int(reminder_hours * 3600),
    )
