"""
Вспомогательные функции:
- транслитерация кириллицы в латиницу (для имён файлов)
- безопасное имя файла (без символов, запрещённых в FS)
- маска имени выходного файла
- ensure_dir
- create_sample_template (для удобства демо)
"""

import re
from pathlib import Path

# RU → EN таблица транслитерации (ГОСТ 7.79-2000 упрощённый)
_TRANSLIT_MAP = {
    'а': 'a',  'б': 'b',  'в': 'v',  'г': 'g',  'д': 'd',  'е': 'e',  'ё': 'yo',
    'ж': 'zh', 'з': 'z',  'и': 'i',  'й': 'y',  'к': 'k',  'л': 'l',  'м': 'm',
    'н': 'n',  'о': 'o',  'п': 'p',  'р': 'r',  'с': 's',  'т': 't',  'у': 'u',
    'ф': 'f',  'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch',
    'ъ': '',   'ы': 'y',  'ь': '',   'э': 'e',  'ю': 'yu', 'я': 'ya',
}


def transliterate(text: str) -> str:
    """Перевод кириллицы в латиницу с сохранением регистра."""
    result = []
    for ch in text:
        low = ch.lower()
        tr = _TRANSLIT_MAP.get(low, ch)
        if ch.isupper() and tr:
            tr = tr[0].upper() + tr[1:]
        result.append(tr)
    return ''.join(result)


def safe_filename(name: str) -> str:
    """Убрать из строки символы, недопустимые в именах файлов Windows/Linux."""
    name = transliterate(name)
    name = re.sub(r'[<>:"/\\|?*\s]+', '_', name)
    name = re.sub(r'_+', '_', name)
    return name.strip('_') or 'unnamed'


def build_output_filename(doc_type: str, full_name: str, date_str: str, ext: str) -> str:
    """
    Имя выходного файла по маске SRS:
        <Тип>_<Фамилия_Имя>_<ГГГГ-ММ-ДД>.<ext>
    """
    doc_type_safe = safe_filename(doc_type)
    parts = full_name.strip().split()
    if len(parts) >= 2:
        name_part = f'{parts[0]}_{parts[1]}'
    else:
        name_part = parts[0] if parts else 'Unknown'
    name_part = safe_filename(name_part)
    return f'{doc_type_safe}_{name_part}_{date_str}.{ext}'


def ensure_dir(path: str) -> Path:
    """Создать директорию (и родителей), если её нет. Вернуть Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def create_sample_template(path: str, label: str = 'СЕРТИФИКАТ') -> None:
    """
    Создать декоративный демо-шаблон (PNG 1600×1200) с рамкой.
    Используется create_samples.py для подготовки демо-данных.
    """
    from PIL import Image, ImageDraw, ImageFont

    W, H = 1600, 1200
    img = Image.new('RGB', (W, H), 'white')
    draw = ImageDraw.Draw(img)

    # многослойная рамка
    border_color = (50, 50, 150)
    for i in range(10):
        draw.rectangle(
            [25 + i * 3, 25 + i * 3, W - 25 - i * 3, H - 25 - i * 3],
            outline=border_color, width=2,
        )

    # заголовок-водяной знак
    font_path = _find_font()
    big = ImageFont.truetype(font_path, 90) if font_path else ImageFont.load_default()
    bbox = draw.textbbox((0, 0), label, font=big)
    text_w = bbox[2] - bbox[0]
    draw.text(((W - text_w) / 2, 80), label, font=big, fill=border_color)

    img.save(path)


def _find_font() -> str:
    """Найти TTF-шрифт с поддержкой кириллицы на текущей ОС."""
    candidates = [
        'C:/Windows/Fonts/arial.ttf',
        'C:/Windows/Fonts/calibri.ttf',
        '/Library/Fonts/Arial.ttf',
        '/System/Library/Fonts/Supplemental/Arial.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/usr/share/fonts/TTF/DejaVuSans.ttf',
    ]
    for p in candidates:
        if Path(p).exists():
            return p
    return ''
