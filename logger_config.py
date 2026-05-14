"""
Конфигурация системы логирования.

Закрывает требования ЛОГ-001 — ЛОГ-008 из SRS:
- запись в файл `logs/app.log` и в консоль одновременно
- ротация по 10 МБ × 5 файлов
- формат `[YYYY-MM-DD HH:MM:SS] [LEVEL] [MODULE] message`
- уровень из переменной окружения LOG_LEVEL
- критические ошибки (ERROR и выше) дублируются в таблицу `logs` БД
"""

import logging
import logging.handlers
import os
from pathlib import Path


class DBLogHandler(logging.Handler):
    """Лог-хендлер, который пишет критические записи в таблицу `logs` БД."""

    def emit(self, record):
        try:
            # ленивый импорт, чтобы не было циклической зависимости с db.py
            from db import log_to_db
            log_to_db(record.levelname, record.name, record.getMessage())
        except Exception:
            # никогда не падаем из-за логирования
            pass


def setup_logger(log_level: str = None) -> logging.Logger:
    """Сконфигурировать корневой логгер. Вызывается один раз при старте приложения."""
    log_level = (log_level or os.getenv('LOG_LEVEL', 'INFO')).upper()

    Path('logs').mkdir(exist_ok=True)

    root = logging.getLogger()
    root.setLevel(getattr(logging, log_level, logging.INFO))

    # если уже настроен - не дублируем
    if root.handlers:
        return root

    formatter = logging.Formatter(
        fmt='[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )

    # 1. Файл с ротацией: 10 МБ × 5 архивов
    fh = logging.handlers.RotatingFileHandler(
        'logs/app.log', maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8'
    )
    fh.setFormatter(formatter)
    root.addHandler(fh)

    # 2. Консоль
    ch = logging.StreamHandler()
    ch.setFormatter(formatter)
    root.addHandler(ch)

    # 3. БД (только для ERROR/CRITICAL)
    dbh = DBLogHandler()
    dbh.setLevel(logging.ERROR)
    dbh.setFormatter(formatter)
    root.addHandler(dbh)

    return root


def get_logger(module_name: str) -> logging.Logger:
    """Получить логгер для конкретного модуля."""
    return logging.getLogger(module_name)
