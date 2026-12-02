@echo off
chcp 65001 >nul
title Zere English School Bot

echo ===================================================
echo   Запуск бота Zere English School
echo ===================================================
echo.

if exist ".venv\Scripts\python.exe" (
    echo Бот запускается... Не закрывайте это окно, пока бот должен работать.
    echo.
    ".venv\Scripts\python.exe" main.py
) else (
    echo [ОШИБКА] Окружение .venv не найдено!
)

echo.
echo Бот остановлен.
pause
