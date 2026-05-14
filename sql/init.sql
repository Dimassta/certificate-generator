-- =====================================================================
-- Проект: Генератор грамот и сертификатов
-- Файл:   init.sql
-- Описание: Скрипт инициализации схемы БД PostgreSQL
-- СУБД:   PostgreSQL 13+
-- Кодировка: UTF-8
-- =====================================================================

-- Удаляем таблицы при повторном запуске (для удобства разработки)
DROP TABLE IF EXISTS generation_history CASCADE;
DROP TABLE IF EXISTS settings           CASCADE;
DROP TABLE IF EXISTS logs               CASCADE;
DROP TABLE IF EXISTS participants       CASCADE;
DROP TABLE IF EXISTS templates          CASCADE;
DROP TABLE IF EXISTS events             CASCADE;
DROP TABLE IF EXISTS users              CASCADE;

-- ---------------------------------------------------------------------
-- 1. Пользователи системы
-- ---------------------------------------------------------------------
CREATE TABLE users (
    id          SERIAL       PRIMARY KEY,
    username    VARCHAR(64)  UNIQUE NOT NULL,
    role        VARCHAR(16)  NOT NULL
                CHECK (role IN ('admin', 'operator')),
    created_at  TIMESTAMP    NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  users               IS 'Пользователи системы: администраторы и операторы';
COMMENT ON COLUMN users.role          IS 'Роль: admin (управление шаблонами/логами) или operator (генерация)';

-- ---------------------------------------------------------------------
-- 2. Шаблоны документов
-- ---------------------------------------------------------------------
CREATE TABLE templates (
    id           SERIAL       PRIMARY KEY,
    name         VARCHAR(255) NOT NULL,
    file_path    TEXT         NOT NULL,
    file_format  VARCHAR(8)   NOT NULL
                 CHECK (file_format IN ('pdf', 'png', 'jpeg', 'docx')),
    doc_type     VARCHAR(32)  NOT NULL
                 CHECK (doc_type IN ('certificate', 'diploma', 'participant_certificate')),
    created_by   INT          REFERENCES users(id) ON DELETE SET NULL,
    is_deleted   BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMP    NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  templates             IS 'Каталог шаблонов грамот/сертификатов/дипломов';
COMMENT ON COLUMN templates.file_path   IS 'Путь к файлу шаблона на диске';
COMMENT ON COLUMN templates.is_deleted  IS 'Флаг мягкого удаления (для сохранности истории)';

-- ---------------------------------------------------------------------
-- 3. Мероприятия
-- ---------------------------------------------------------------------
CREATE TABLE events (
    id           SERIAL       PRIMARY KEY,
    name         VARCHAR(255) UNIQUE NOT NULL,
    folder_path  TEXT         NOT NULL,
    created_at   TIMESTAMP    NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  events              IS 'Мероприятия, для которых выдаются документы';
COMMENT ON COLUMN events.folder_path  IS 'Путь к папке мероприятия в выходной директории';

-- ---------------------------------------------------------------------
-- 4. Участники
-- ---------------------------------------------------------------------
CREATE TABLE participants (
    id          SERIAL       PRIMARY KEY,
    full_name   VARCHAR(255) NOT NULL,
    university  VARCHAR(255),
    city        VARCHAR(128),
    faculty     VARCHAR(255)
);

COMMENT ON TABLE participants IS 'Участники мероприятий (получатели документов)';

-- ---------------------------------------------------------------------
-- 5. История генерации документов
-- ---------------------------------------------------------------------
CREATE TABLE generation_history (
    id              SERIAL       PRIMARY KEY,
    user_id         INT          REFERENCES users(id)         ON DELETE SET NULL,
    event_id        INT          REFERENCES events(id)        ON DELETE CASCADE,
    participant_id  INT          REFERENCES participants(id)  ON DELETE CASCADE,
    template_id     INT          REFERENCES templates(id)     ON DELETE SET NULL,
    output_path     TEXT,
    output_format   VARCHAR(8)   CHECK (output_format IN ('pdf', 'png')),
    status          VARCHAR(16)  NOT NULL
                    CHECK (status IN ('success', 'failed')),
    error_message   TEXT,
    generated_at    TIMESTAMP    NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  generation_history                IS 'Журнал всех операций генерации документов';
COMMENT ON COLUMN generation_history.status         IS 'Результат операции: success / failed';
COMMENT ON COLUMN generation_history.error_message  IS 'Текст ошибки при failed';

-- ---------------------------------------------------------------------
-- 6. Пользовательские настройки
-- ---------------------------------------------------------------------
CREATE TABLE settings (
    id       SERIAL      PRIMARY KEY,
    user_id  INT         REFERENCES users(id) ON DELETE CASCADE,
    key      VARCHAR(64) NOT NULL,
    value    TEXT,
    UNIQUE (user_id, key)
);

COMMENT ON TABLE settings IS 'Пользовательские настройки (key-value): пути, шрифты, размеры и т.п.';

-- ---------------------------------------------------------------------
-- 7. Системные логи (критические события)
-- ---------------------------------------------------------------------
CREATE TABLE logs (
    id          BIGSERIAL    PRIMARY KEY,
    level       VARCHAR(16)  NOT NULL,
    module      VARCHAR(64),
    message     TEXT         NOT NULL,
    created_at  TIMESTAMP    NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE logs IS 'Зеркало критических записей лога (CRITICAL/ERROR) в БД для аудита';

-- ---------------------------------------------------------------------
-- Индексы для ускорения поиска и фильтрации
-- ---------------------------------------------------------------------
CREATE INDEX idx_events_name              ON events(name);
CREATE INDEX idx_history_generated_at     ON generation_history(generated_at DESC);
CREATE INDEX idx_history_user_id          ON generation_history(user_id);
CREATE INDEX idx_history_event_id         ON generation_history(event_id);
CREATE INDEX idx_history_status           ON generation_history(status);
CREATE INDEX idx_participants_full_name   ON participants(full_name);
CREATE INDEX idx_templates_doc_type       ON templates(doc_type) WHERE is_deleted = FALSE;
CREATE INDEX idx_logs_created_at          ON logs(created_at DESC);
CREATE INDEX idx_logs_level               ON logs(level);

-- ---------------------------------------------------------------------
-- Готово. Для загрузки тестовых данных выполните: \i seed.sql
-- ---------------------------------------------------------------------
