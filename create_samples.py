"""
Однократный скрипт подготовки демо-данных.

Создаёт:
- три PNG-шаблона в templates/ (соответствуют путям в seed.sql)
- group_sample.csv с пятью участниками для тестирования пакетной генерации

Запуск (один раз перед первой демонстрацией):
    python create_samples.py
"""

from pathlib import Path

from utils import create_sample_template, ensure_dir


SAMPLES = [
    ('templates/gramota_blue.png',     'ГРАМОТА'),
    ('templates/diplom_gold.docx',     None),               # DOCX мы не создаём, см. ниже
    ('templates/cert_participant.png', 'СЕРТИФИКАТ УЧАСТНИКА'),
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

    # PNG-шаблоны
    for path, label in SAMPLES:
        if label is None:
            # DOCX-шаблон создавать программно нет смысла, просто отметим
            if not Path(path).exists():
                print(f'⚠  Положите свой DOCX-шаблон в {path} (с плейсхолдерами {{{{name}}}}, {{{{event}}}})')
            continue
        if Path(path).exists():
            print(f'✓  Уже существует: {path}')
        else:
            create_sample_template(path, label)
            print(f'✓  Создан:           {path}')

    # CSV для тестирования пакетной генерации
    csv_path = Path('group_sample.csv')
    if not csv_path.exists():
        csv_path.write_text(CSV_CONTENT, encoding='utf-8')
        print(f'✓  Создан:           {csv_path}')
    else:
        print(f'✓  Уже существует: {csv_path}')

    print('\nГотово! Теперь запусти: python app.py')


if __name__ == '__main__':
    main()
