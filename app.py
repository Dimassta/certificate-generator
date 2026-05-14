"""
Главный модуль приложения «Генератор грамот и сертификатов».

Запуск:
    python app.py
"""

import sys

import db
import ui
from logger_config import setup_logger


def main():
    log = setup_logger()
    log.info('=' * 50)
    log.info('Application starting')

    # 1. проверка подключения к БД
    if not db.test_connection():
        import FreeSimpleGUI as sg
        sg.popup_error(
            'Не удалось подключиться к БД PostgreSQL.\n\n'
            'Что проверить:\n'
            '  1) Запущен ли Docker и контейнер cert_generator_db?\n'
            '     docker compose ps\n'
            '  2) Корректен ли файл .env?\n\n'
            'Детали ошибки — в logs/app.log',
            title='Ошибка подключения к БД',
        )
        sys.exit(1)

    # 2. вход пользователя
    user = ui.login_dialog()
    if not user:
        log.info('Login cancelled by user')
        return
    log.info(f'User logged in: {user["username"]} (role={user["role"]})')

    # 3. главное окно
    try:
        ui.run_app(user)
    except Exception:
        log.exception('Unhandled error in main loop')
        raise

    log.info('Application stopped')


if __name__ == '__main__':
    main()
