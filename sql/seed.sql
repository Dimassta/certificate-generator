-- =====================================================================
-- Проект: Генератор грамот и сертификатов
-- Файл:   seed.sql
-- Описание: Тестовые данные для разработки и демо
-- =====================================================================

-- Пользователи: 1 админ, 1 оператор
INSERT INTO users (username, role) VALUES
    ('admin',     'admin'),
    ('operator1', 'operator');

-- Шаблоны
INSERT INTO templates (name, file_path, file_format, doc_type, created_by) VALUES
    ('Грамота — синяя классика',  'templates/gramota_blue.png',         'png',  'certificate',             1),
    ('Диплом — золотая рамка',    'templates/diplom_gold.docx',         'docx', 'diploma',                 1),
    ('Сертификат участника',      'templates/cert_participant.png',     'png',  'participant_certificate', 1);

-- Мероприятие-образец
INSERT INTO events (name, folder_path) VALUES
    ('Тестовое мероприятие 2026', 'output/Testovoe_meropriyatie_2026');

-- Участники-примеры
INSERT INTO participants (full_name, university, city, faculty) VALUES
    ('Иванов Иван Иванович',        'МГУ',   'Москва',          'ВМК'),
    ('Петрова Анна Сергеевна',      'СПбГУ', 'Санкт-Петербург', 'Матмех'),
    ('Сидоров Алексей Петрович',    'НГУ',   'Новосибирск',     'ММФ');

-- Дефолтные настройки для обоих пользователей
INSERT INTO settings (user_id, key, value) VALUES
    (1, 'output_path',        'output/'),
    (1, 'default_font',       'DejaVuSans'),
    (1, 'default_font_size',  '36'),
    (2, 'output_path',        'output/'),
    (2, 'default_font',       'DejaVuSans'),
    (2, 'default_font_size',  '36');

-- Пример записи в истории (для демонстрации вкладки «История»)
INSERT INTO generation_history
    (user_id, event_id, participant_id, template_id, output_path, output_format, status)
VALUES
    (2, 1, 1, 1, 'output/Testovoe_meropriyatie_2026/certificate_Ivanov_Ivan_2026-05-13.png', 'png', 'success');
