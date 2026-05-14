"""
Однократный скрипт подготовки демо-данных.

Создаёт:
- три PNG-шаблона в templates/ (разные дизайны для разных типов документов)
- group_sample.csv с пятью участниками для тестирования пакетной генерации

Запуск:
    python create_samples.py

При повторном запуске шаблоны перезаписываются (CSV сохраняется как есть).
"""

from pathlib import Path

from utils import create_sample_template, ensure_dir


SAMPLES = [
    # (путь, стиль, описание для лога)
    ('templates/gramota_blue.png',     'blue_classic',    'грамота — синяя классика, точки'),
    ('templates/diplom_gold.png',      'gold_premium',    'диплом — золотой премиум, звёзды'),
    ('templates/cert_participant.png', 'burgundy_modern', 'сертификат — бордовый, ромбы'),
]

CSV_CONTENT = '''full_name,university,city,faculty
Иванов Иван Иванович,МГУ,Москва,ВМК
Петрова Анна Сергеевна,СПбГУ,Санкт-Петербург,Матмех
Сидоров Алексей Петрович,НГУ,Новосибирск,ММФ
Кузнецова Мария Александровна,МФТИ,Долгопрудный,ФИВТ
Морозов Дмитрий Владимирович,ИТМО,Санкт-Петербург,ФПИиКТ
'''


def main():
    ensure_dir('templates')
    ensure_dir('output')
    ensure_dir('logs')

    # PNG-шаблоны (перезаписываем при повторном запуске)
    for path, style, description in SAMPLES:
        action = '⟳  Перезаписан' if Path(path).exists() else '✓  Создан    '
        create_sample_template(path, style=style)
        print(f'{action}: {path:<38} ({description})')

    # Удаляем устаревший DOCX-диплом, если остался от прошлой версии
    old_docx = Path('templates/diplom_gold.docx')
    if old_docx.exists():
        old_docx.unlink()
        print(f'✗  Удалён устаревший: {old_docx}')

    # CSV — не трогаем, если уже есть
    csv_path = Path('group_sample.csv')
    if not csv_path.exists():
        csv_path.write_text(CSV_CONTENT, encoding='utf-8')
        print(f'✓  Создан    : {csv_path}')
    else:
        print(f'✓  Уже есть  : {csv_path}')

    print()
    print('Готово!')
    print('Если seed.sql менялся — пересоберите БД:')
    print('  docker compose down -v && docker compose up -d')
    print('Запуск приложения:')
    print('  python app.py')


if __name__ == '__main__':
    main()
