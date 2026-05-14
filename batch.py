"""
Пакетная генерация документов из CSV.

Поведение по SRS (ФТ-015, НФТ-003):
- если одна запись падает, обработка остальных продолжается
- ошибки фиксируются в логе и в таблице generation_history (status='failed')
- по завершении возвращается сводка
"""

import csv
from datetime import date
from pathlib import Path

import db
from generator import generate
from logger_config import get_logger
from utils import safe_filename

log = get_logger('batch')

REQUIRED_COLUMNS = {'full_name'}
OPTIONAL_COLUMNS = {'university', 'city', 'faculty'}


def read_csv(path: str) -> list[dict]:
    """Прочитать CSV в список словарей. Бросает ValueError при невалидной структуре."""
    with open(path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError('CSV пустой или не содержит заголовка')
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError(
                f'В CSV отсутствуют обязательные колонки: {", ".join(missing)}. '
                f'Найдены: {", ".join(reader.fieldnames)}'
            )
        records = []
        for row in reader:
            cleaned = {k.strip(): (v or '').strip() for k, v in row.items() if k}
            records.append(cleaned)
    return records


def process_csv(csv_path: str, template: dict, event_name: str,
                output_format: str, user_id: int,
                output_base: str = 'output', progress_cb=None) -> dict:
    """
    Запустить пакет.

    progress_cb: callable(current: int, total: int, status: str) для обновления UI
    Возвращает: dict {total, success, failed, output_dir}
    """
    log.info(f'Starting batch from "{csv_path}"')
    records = read_csv(csv_path)
    total = len(records)
    log.info(f'Batch size: {total}')

    # папка мероприятия
    event_folder = safe_filename(event_name)
    output_dir = str(Path(output_base) / event_folder)
    event_id = db.get_or_create_event(event_name, output_dir)

    success = 0
    failed = 0
    today = date.today().isoformat()

    for i, rec in enumerate(records, 1):
        full_name = rec.get('full_name', '').strip()

        if not full_name:
            msg = f'Row {i}: empty full_name, skipped'
            log.warning(msg)
            failed += 1
            if progress_cb:
                progress_cb(i, total, msg)
            continue

        fields = {
            'full_name':  full_name,
            'university': rec.get('university', ''),
            'city':       rec.get('city', ''),
            'faculty':    rec.get('faculty', ''),
            'event':      event_name,
            'doc_type':   template['doc_type'],
            'date':       today,
        }

        try:
            participant_id = db.create_participant(
                full_name, fields['university'], fields['city'], fields['faculty']
            )
            result = generate(template, output_dir, output_format, fields, user_id)
            db.save_generation(
                user_id=user_id,
                event_id=event_id,
                participant_id=participant_id,
                template_id=template['id'],
                output_path=result['output_path'],
                output_format=output_format,
                status=result['status'],
                error_message=result['error'],
            )

            if result['status'] == 'success':
                success += 1
                status_str = 'OK'
            else:
                failed += 1
                status_str = f'FAIL: {result["error"]}'

        except Exception as e:
            log.error(f'Row {i} unhandled error: {e}', exc_info=True)
            failed += 1
            status_str = f'FAIL: {e}'

        if progress_cb:
            progress_cb(i, total, f'{full_name}: {status_str}')

    log.info(f'Batch finished: {success} success, {failed} failed')
    return {
        'total': total,
        'success': success,
        'failed': failed,
        'output_dir': output_dir,
    }
