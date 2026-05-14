"""
Слой работы с PostgreSQL.

Подключение через переменные окружения из .env.
Используется простой контекст-менеджер (без пула — для MVP достаточно).
Все запросы параметризованы (защита от SQL-injection).
"""

import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

from logger_config import get_logger

load_dotenv()
log = get_logger('db')


def _connection_params() -> dict:
    return {
        'host':     os.getenv('DB_HOST', 'localhost'),
        'port':     os.getenv('DB_PORT', '5432'),
        'dbname':   os.getenv('DB_NAME', 'cert_generator'),
        'user':     os.getenv('DB_USER', 'app_user'),
        'password': os.getenv('DB_PASSWORD', ''),
    }


@contextmanager
def get_conn():
    """
    Контекст-менеджер подключения. Гарантирует commit при успехе и rollback при исключении.
    Закрывает соединение в любом случае.
    """
    conn = None
    try:
        conn = psycopg2.connect(**_connection_params())
        yield conn
        conn.commit()
    except Exception:
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()


def test_connection() -> bool:
    """Smoke-проверка подключения. Используется при старте приложения."""
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute('SELECT 1')
                cur.fetchone()
        log.info('DB connection OK')
        return True
    except Exception as e:
        log.critical(f'DB connection failed: {e}')
        return False


# ====================  USERS  ====================
def list_users() -> list:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute('SELECT id, username, role FROM users ORDER BY id')
            return cur.fetchall()


def get_user(user_id: int) -> dict | None:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute('SELECT id, username, role FROM users WHERE id = %s', (user_id,))
            return cur.fetchone()


# ====================  TEMPLATES  ====================
def list_templates(include_deleted: bool = False) -> list:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if include_deleted:
                cur.execute(
                    'SELECT id, name, file_path, file_format, doc_type, is_deleted '
                    'FROM templates ORDER BY id'
                )
            else:
                cur.execute(
                    'SELECT id, name, file_path, file_format, doc_type, is_deleted '
                    'FROM templates WHERE is_deleted = FALSE ORDER BY id'
                )
            return cur.fetchall()


def get_template(template_id: int) -> dict | None:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                'SELECT id, name, file_path, file_format, doc_type '
                'FROM templates WHERE id = %s', (template_id,)
            )
            return cur.fetchone()


def add_template(name: str, file_path: str, file_format: str,
                 doc_type: str, created_by: int) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                'INSERT INTO templates (name, file_path, file_format, doc_type, created_by) '
                'VALUES (%s, %s, %s, %s, %s) RETURNING id',
                (name, file_path, file_format, doc_type, created_by),
            )
            return cur.fetchone()[0]


def soft_delete_template(template_id: int) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute('UPDATE templates SET is_deleted = TRUE WHERE id = %s', (template_id,))


# ====================  EVENTS  ====================
def get_or_create_event(name: str, folder_path: str) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT id FROM events WHERE name = %s', (name,))
            row = cur.fetchone()
            if row:
                return row[0]
            cur.execute(
                'INSERT INTO events (name, folder_path) VALUES (%s, %s) RETURNING id',
                (name, folder_path),
            )
            return cur.fetchone()[0]


# ====================  PARTICIPANTS  ====================
def create_participant(full_name: str, university: str, city: str, faculty: str) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                'INSERT INTO participants (full_name, university, city, faculty) '
                'VALUES (%s, %s, %s, %s) RETURNING id',
                (full_name, university, city, faculty),
            )
            return cur.fetchone()[0]


# ====================  GENERATION HISTORY  ====================
def save_generation(user_id: int, event_id: int, participant_id: int,
                    template_id: int, output_path: str, output_format: str,
                    status: str, error_message: str | None = None) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                'INSERT INTO generation_history '
                '(user_id, event_id, participant_id, template_id, output_path, '
                ' output_format, status, error_message) '
                'VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id',
                (user_id, event_id, participant_id, template_id, output_path,
                 output_format, status, error_message),
            )
            return cur.fetchone()[0]


def list_history(event_name_filter: str | None = None, limit: int = 200) -> list:
    query = '''
        SELECT gh.generated_at,
               e.name      AS event_name,
               p.full_name AS full_name,
               t.doc_type  AS doc_type,
               gh.output_format,
               gh.status,
               gh.output_path
          FROM generation_history gh
     LEFT JOIN events       e ON gh.event_id       = e.id
     LEFT JOIN participants p ON gh.participant_id = p.id
     LEFT JOIN templates    t ON gh.template_id    = t.id
    '''
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if event_name_filter:
                cur.execute(
                    query + ' WHERE e.name ILIKE %s ORDER BY gh.generated_at DESC LIMIT %s',
                    (f'%{event_name_filter}%', limit),
                )
            else:
                cur.execute(query + ' ORDER BY gh.generated_at DESC LIMIT %s', (limit,))
            return cur.fetchall()


# ====================  SETTINGS  ====================
def get_settings(user_id: int) -> dict:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT key, value FROM settings WHERE user_id = %s', (user_id,))
            return dict(cur.fetchall())


def save_setting(user_id: int, key: str, value: str) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                'INSERT INTO settings (user_id, key, value) VALUES (%s, %s, %s) '
                'ON CONFLICT (user_id, key) DO UPDATE SET value = EXCLUDED.value',
                (user_id, key, value),
            )


# ====================  LOGS TO DB  ====================
def log_to_db(level: str, module: str, message: str) -> None:
    """
    Записать критическую запись в таблицу `logs`.
    Используется DBLogHandler из logger_config.
    Никогда не должна бросать исключений (отдельное соединение, отдельный try).
    """
    try:
        conn = psycopg2.connect(**_connection_params())
        try:
            with conn.cursor() as cur:
                cur.execute(
                    'INSERT INTO logs (level, module, message) VALUES (%s, %s, %s)',
                    (level, module, message[:5000]),  # cap message length
                )
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass
