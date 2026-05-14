# 🏆 Генератор грамот и сертификатов

Десктопное приложение на Python для автоматической генерации наградных документов (грамот, сертификатов, дипломов) с поддержкой одиночной и пакетной выдачи.

> Учебный проект. Полная спецификация требований — [`docs/SRS.pdf`](docs/SRS.pdf).

---

## ✨ Возможности

- **4 формата шаблонов**: PNG, JPEG, PDF, DOCX
- **2 формата выхода**: PNG, PDF
- **Одиночная генерация** документа для одного участника через UI-форму
- **Пакетная генерация** для целой группы из CSV-файла (с прогресс-баром)
- **Управление шаблонами** через интерфейс — добавление и мягкое удаление
- **История выдачи** с фильтрацией по мероприятию
- **3-уровневое логирование**: файл (с ротацией 10МБ × 5), консоль, БД для критических ошибок
- **Ролевая модель**: `admin` (управление шаблонами) / `operator` (только генерация)

---

## 🛠️ Стек

| Слой | Технология |
|------|------------|
| Язык | Python 3.10+ |
| GUI | [FreeSimpleGUI](https://pypi.org/project/FreeSimpleGUI/) (FOSS-форк PySimpleGUI v4 под MIT) |
| СУБД | PostgreSQL 13+ |
| Драйвер БД | psycopg2 (raw SQL, все запросы параметризованы) |
| Изображения | Pillow |
| PDF чтение | pdf2image (требует Poppler) |
| DOCX | python-docx |
| DevOps | Docker Compose, pgAdmin |
| Конфиг | python-dotenv |

---

## 🚀 Быстрый старт

### Требования

- Windows 10+ / macOS 12+ / Linux (Ubuntu 22.04+)
- Python 3.10+
- Docker Desktop

### Установка

```powershell
# 1. Клонируем репозиторий
git clone https://github.com/USER/certificate-generator.git
cd certificate-generator

# 2. Поднимаем PostgreSQL + pgAdmin (БД инициализируется автоматически)
Copy-Item .env.example .env
docker compose up -d

# 3. Создаём виртуальное окружение и ставим зависимости
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 4. Готовим демо-шаблоны и тестовый CSV
python create_samples.py

# 5. Запускаем
python app.py
```

При первом запуске откроется окно входа. Выбери `admin` или `operator1`.

### Доступ к pgAdmin

После `docker compose up -d` веб-интерфейс БД доступен по адресу **http://localhost:5050**:
- Email: `admin@local.dev`
- Пароль: `admin`

При добавлении сервера используй host = `postgres` (имя сервиса docker-compose), а не `localhost`.

---

## 📁 Структура проекта

```
certificate-generator/
├── app.py                  ← точка входа
├── ui.py                   ← FreeSimpleGUI интерфейс (5 вкладок)
├── db.py                   ← слой PostgreSQL
├── generator.py            ← генерация документов
├── batch.py                ← пакетная обработка CSV
├── utils.py                ← транслитерация, маска имени, демо-шаблоны
├── logger_config.py        ← логирование (файл + консоль + БД)
├── create_samples.py       ← однократно: создание демо-шаблонов
├── requirements.txt
├── docker-compose.yml      ← Postgres + pgAdmin
├── .env.example
├── .gitignore
├── sql/
│   ├── init.sql            ← DDL (7 таблиц, индексы, FK, CHECK)
│   └── seed.sql            ← тестовые данные
├── docs/
│   ├── SRS.md              ← исходник SRS в Markdown
│   ├── SRS.pdf             ← собранная PDF-версия
│   └── schema.mmd          ← ER-диаграмма (Mermaid)
├── templates/              ← файлы шаблонов
├── output/                 ← сгенерированные документы (gitignored)
└── logs/                   ← логи приложения (gitignored)
```

---

## 🗄️ Схема базы данных

```mermaid
erDiagram
    users ||--o{ templates           : "создаёт"
    users ||--o{ generation_history  : "выполняет"
    users ||--o{ settings            : "настраивает"
    events ||--o{ generation_history : "содержит"
    participants ||--o{ generation_history : "является_получателем"
    templates ||--o{ generation_history    : "используется_в"

    users {
        SERIAL       id PK
        VARCHAR_64   username UK
        VARCHAR_16   role
        TIMESTAMP    created_at
    }
    templates {
        SERIAL       id PK
        VARCHAR_255  name
        TEXT         file_path
        VARCHAR_8    file_format
        VARCHAR_32   doc_type
        INT          created_by FK
        BOOLEAN      is_deleted
        TIMESTAMP    created_at
    }
    events {
        SERIAL       id PK
        VARCHAR_255  name UK
        TEXT         folder_path
        TIMESTAMP    created_at
    }
    participants {
        SERIAL       id PK
        VARCHAR_255  full_name
        VARCHAR_255  university
        VARCHAR_128  city
        VARCHAR_255  faculty
    }
    generation_history {
        SERIAL       id PK
        INT          user_id FK
        INT          event_id FK
        INT          participant_id FK
        INT          template_id FK
        TEXT         output_path
        VARCHAR_8    output_format
        VARCHAR_16   status
        TEXT         error_message
        TIMESTAMP    generated_at
    }
    settings {
        SERIAL       id PK
        INT          user_id FK
        VARCHAR_64   key
        TEXT         value
    }
    logs {
        BIGSERIAL    id PK
        VARCHAR_16   level
        VARCHAR_64   module
        TEXT         message
        TIMESTAMP    created_at
    }
```

---

## 📋 Демо-сценарии

### Одиночная генерация

1. Вкладка «Одиночная генерация»
2. Заполнить: мероприятие, шаблон, ФИО, ВУЗ, город, факультет
3. Выбрать формат выхода (PNG/PDF) → **Сгенерировать**
4. Файл сохраняется по маске `<Тип>_<Фамилия_Имя>_<ГГГГ-ММ-ДД>.<ext>` в `output/<мероприятие>/`

### Пакетная генерация

1. Подготовить CSV с колонками: `full_name,university,city,faculty` (см. `group_sample.csv`)
2. Вкладка «Пакетная генерация» → выбрать CSV → задать мероприятие, шаблон, формат
3. **Запустить** — прогресс-бар показывает обработку
4. По завершении — сводный отчёт: успешно/ошибок

При ошибке на отдельной записи обработка остальных продолжается (см. ФТ-015 в SRS).

---

## ⚠️ Известные ограничения MVP

| Ограничение | Причина | Обход |
|-------------|---------|-------|
| PDF-шаблоны требуют Poppler в PATH | pdf2image зависит от Poppler | Для Windows: `choco install poppler` или [скачать вручную](https://github.com/oschwartz10612/poppler-windows/releases/) |
| DOCX → PDF требует MS Word или LibreOffice | docx2pdf использует COM/UNO | DOCX-шаблон выдаёт `.docx` на выходе при отсутствии конвертера |
| Позиции полей на шаблоне фиксированы в коде | В MVP не реализовано per-template координирование | В роадмапе: хранить координаты в JSONB поле templates.layout |

---

## 📚 Документация

- **Полная спецификация требований** — [`docs/SRS.pdf`](docs/SRS.pdf) / [`docs/SRS.md`](docs/SRS.md)
- **ER-диаграмма** — отрендерена выше; исходник в [`docs/schema.mmd`](docs/schema.mmd)
- **SQL-схема** — [`sql/init.sql`](sql/init.sql) с комментариями к каждой таблице

---

## 🧑‍💻 Автор

Учебный проект — *Михайлин Дмитрий, 2026*
