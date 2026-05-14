"""
Вспомогательные функции:
- транслитерация кириллицы в латиницу (для имён файлов)
- безопасное имя файла (без символов, запрещённых в FS)
- маска имени выходного файла
- ensure_dir
- create_sample_template (декоративные демо-шаблоны разных стилей)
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


def create_sample_template(path: str, style: str = 'blue_classic') -> None:
    """
    Создать декоративный демо-шаблон 1600×1200 PNG.

    Шаблон содержит ТОЛЬКО оформление (рамку и угловые украшения).
    Весь текст наносится поверх рендерером (generator.py) — это
    устраняет дублирование надписи «ГРАМОТА» и т.п.

    Доступные стили:
        'blue_classic'    — синяя двойная рамка, точки в углах (для грамот)
        'gold_premium'    — золотая тройная рамка, звёзды в углах (для дипломов)
        'burgundy_modern' — бордовая толстая рамка, ромбы в углах (для сертификатов)
    """
    from PIL import Image, ImageDraw

    W, H = 1600, 1200

    styles = {
        'blue_classic': {
            'bg':           (245, 248, 255),
            'main_color':   (40, 60, 140),
            'border_style': 'double',
            'corner_shape': 'dots',
        },
        'gold_premium': {
            'bg':           (252, 248, 230),
            'main_color':   (180, 130, 30),
            'border_style': 'triple',
            'corner_shape': 'stars',
        },
        'burgundy_modern': {
            'bg':           (255, 250, 250),
            'main_color':   (140, 30, 60),
            'border_style': 'thick',
            'corner_shape': 'diamonds',
        },
    }
    cfg = styles.get(style, styles['blue_classic'])

    img = Image.new('RGB', (W, H), cfg['bg'])
    draw = ImageDraw.Draw(img)
    color = cfg['main_color']

    # ── Рамка ──
    if cfg['border_style'] == 'double':
        draw.rectangle([30, 30, W - 30, H - 30], outline=color, width=3)
        draw.rectangle([60, 60, W - 60, H - 60], outline=color, width=8)
    elif cfg['border_style'] == 'triple':
        draw.rectangle([25, 25, W - 25, H - 25], outline=color, width=8)
        draw.rectangle([55, 55, W - 55, H - 55], outline=color, width=2)
        draw.rectangle([75, 75, W - 75, H - 75], outline=color, width=4)
    else:  # thick
        draw.rectangle([40, 40, W - 40, H - 40], outline=color, width=14)

    # ── Углы ──
    corners = [(110, 110), (W - 110, 110), (110, H - 110), (W - 110, H - 110)]

    if cfg['corner_shape'] == 'dots':
        for cx, cy in corners:
            r = 7
            for dx, dy in ((0, 0), (-22, 0), (22, 0), (0, -22), (0, 22)):
                draw.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=color)
    elif cfg['corner_shape'] == 'stars':
        for cx, cy in corners:
            _draw_star(draw, cx, cy, size=22, color=color)
    else:  # diamonds
        for cx, cy in corners:
            s = 20
            draw.polygon(
                [(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)],
                outline=color, fill=color,
            )

    img.save(path)


def _draw_star(draw, cx, cy, size, color):
    """8-конечная звезда из двух пересекающихся осей."""
    draw.line([(cx, cy - size), (cx, cy + size)], fill=color, width=3)
    draw.line([(cx - size, cy), (cx + size, cy)], fill=color, width=3)
    d = int(size * 0.7)
    draw.line([(cx - d, cy - d), (cx + d, cy + d)], fill=color, width=2)
    draw.line([(cx - d, cy + d), (cx + d, cy - d)], fill=color, width=2)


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
