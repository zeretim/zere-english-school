# Telegram-бот для Zere English School

Короткий кнопочный бот на **Python (aiogram 3)** для квалификации заявок и передачи их менеджеру.

## Структура проекта

- `main.py` — точка входа, запуск бота в режиме polling.
- `handlers.py` — вся логика кнопок, шагов квиза, отправка заявок `ADMIN_ID` и таймер напоминания на 24 часа.
- `texts.py` — **все тексты, карточки курсов и цены** (можно редактировать без знания кода).
- `config.py` — чтение настроек из `.env`.
- `storage.py` — сохранение заявок в `leads.csv` + заготовка под Google Sheets.
- `.env` — секретные настройки (добавлен в `.gitignore`, в Git не попадает).
- `.env.example` — шаблон настроек.

---

## 1. Локальный запуск на компьютере (Windows / PowerShell)

1. **Откройте папку проекта в терминале** и создайте виртуальное окружение:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Установите зависимости:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Заполните файл `.env`:**
   Откройте файл `.env` в любом текстовом редакторе и впишите свои данные:
   ```env
   BOT_TOKEN=ваш_токен_от_BotFather
   ADMIN_ID=ваш_числовой_telegram_id
   MANAGER_USERNAME=юзернейм_менеджера_без_собачки
   ```
   *(Свой числовой `ADMIN_ID` можно узнать, написав боту `@userinfobot` в Telegram. Обязательно нажмите `/start` в своём новом боте с аккаунта `ADMIN_ID`, чтобы бот имел право присылать вам уведомления).*

4. **Запустите бота:**
   ```powershell
   python main.py
   ```

---

## 2. Как залить код на GitHub (без файла `.env`)

Файл `.gitignore` уже настроен так, чтобы `.env` и `leads.csv` не попали в репозиторий.

1. Создайте новый приватный или публичный репозиторий на [GitHub](https://github.com/new).
2. В терминале в папке проекта выполните команды:
   ```powershell
   git init
   git add .
   git status
   ```
   *(Убедитесь, что в списке `git status` **нет** файла `.env`)*.
3. Сделайте коммит и отправьте код на GitHub:
   ```powershell
   git commit -m "Initial commit: Zere English School bot"
   git branch -M main
   git remote add origin https://github.com/ВАШ_АККАУНТ/ИМЯ_РЕПОЗИТОРИЯ.git
   git push -u origin main
   ```

---

## 3. Деплой на Railway (24/7 работа в облаке)

1. Зайдите на [railway.app](https://railway.app/) и авторизуйтесь через свой GitHub.
2. Нажмите **New Project** → **Deploy from GitHub repo** и выберите ваш репозиторий с ботом.
3. Перейдите во вкладку **Variables** вашего сервиса в Railway и добавьте 3 переменные:
   - `BOT_TOKEN` = токен от `@BotFather`
   - `ADMIN_ID` = числовой Telegram ID
   - `MANAGER_USERNAME` = username менеджера без `@`
4. Перейдите в **Settings** → раздел **Deploy** → в поле **Custom Start Command** укажите:
   ```bash
   python main.py
   ```
5. Railway автоматически соберёт проект и запустит бота. Проверить логи можно во вкладке **Deployments** → **View Logs**.
