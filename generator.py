"""
Генерация документов.

Поддерживаемые форматы шаблона:  PNG, JPEG, PDF, DOCX
Поддерживаемые форматы выхода:   PNG, PDF

Пути обработки:
  PNG/JPEG → PIL.Image (рендерим текст) → PNG или PDF
  PDF      → pdf2image (первая страница) → PIL.Image → PNG или PDF
  DOCX     → python-docx (замена плейсхолдеров) → DOCX
             → опционально docx2pdf для PDF (требует Word/LibreOffice)
"""

import os
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from logger_config import get_logger
from utils import build_output_filename, ensure_dir, _find_font

log = get_logger('generator')

DOC_TYPE_LABELS = {
    'certificate':             'ГРАМОТА',
    'diploma':                 'ДИПЛОМ',
    'participant_certificate': 'СЕРТИФИКАТ УЧАСТНИКА',
}


# --------------------- helpers ---------------------
def _get_font(size: int) -> ImageFont.FreeTypeFont:
    font_path = _find_font()
    if font_path:
        return ImageFont.truetype(font_path, size)
    log.warning('No TTF font found; using default (Cyrillic may render incorrectly)')
    return ImageFont.load_default()


def _draw_centered(draw, text: str, y: int, width: int, font, fill='black'):
    if not text:
        return
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    x = (width - text_w) / 2
    draw.text((x, y), text, font=font, fill=fill)


def _render_on_image(template_image: Image.Image, fields: dict) -> Image.Image:
    """Нанести поля участника поверх шаблона-изображения."""
    img = template_image.convert('RGB').copy()
    W, H = img.size
    draw = ImageDraw.Draw(img)

    f_big = _get_font(int(H * 0.06))
    f_mid = _get_font(int(H * 0.035))
    f_sml = _get_font(int(H * 0.025))

    label = DOC_TYPE_LABELS.get(fields.get('doc_type', ''), '')
    _draw_centered(draw, label,                int(H * 0.20), W, f_mid, fill=(50, 50, 150))
    _draw_centered(draw, fields.get('event', ''),     int(H * 0.30), W, f_sml)
    _draw_centered(draw, 'Награждается',              int(H * 0.40), W, f_sml)
    _draw_centered(draw, fields.get('full_name', ''), int(H * 0.50), W, f_big, fill=(20, 20, 80))
    _draw_centered(draw, fields.get('university', ''), int(H * 0.65), W, f_sml)

    city_fac = ', '.join(p for p in (fields.get('city', ''), fields.get('faculty', '')) if p)
    if city_fac:
        _draw_centered(draw, city_fac, int(H * 0.71), W, f_sml)

    _draw_centered(draw, f'Дата: {fields.get("date", "")}', int(H * 0.88), W, f_sml)

    return img


def _load_as_image(template_path: str, template_format: str) -> Image.Image:
    fmt = template_format.lower()
    if fmt in ('png', 'jpeg', 'jpg'):
        return Image.open(template_path)
    if fmt == 'pdf':
        try:
            from pdf2image import convert_from_path
        except ImportError as e:
            raise RuntimeError(
                'pdf2image не установлен либо не найден Poppler в PATH. '
                'Для Windows: скачайте poppler-windows и добавьте в PATH.'
            ) from e
        pages = convert_from_path(template_path, dpi=150, first_page=1, last_page=1)
        if not pages:
            raise ValueError('PDF не содержит страниц')
        return pages[0]
    raise ValueError(f'Неподдерживаемый формат шаблона для рендера: {fmt}')


# --------------------- pipelines ---------------------
def _generate_from_image(template_path, template_format, output_path, output_format, fields):
    template_img = _load_as_image(template_path, template_format)
    result_img = _render_on_image(template_img, fields)

    if output_format.lower() == 'pdf':
        result_img.save(output_path, format='PDF', resolution=150.0)
    else:
        result_img.save(output_path, format='PNG')


def _generate_from_docx(template_path, output_path, output_format, fields) -> str:
    """
    DOCX-шаблон: замена плейсхолдеров {{...}}.
    Если запрошен PDF, пробуем docx2pdf; при отсутствии Word/LibreOffice
    сохраняем DOCX и предупреждаем.
    Возвращает фактический путь к сохранённому файлу.
    """
    from docx import Document
    doc = Document(template_path)

    replacements = {
        '{{name}}':       fields.get('full_name', ''),
        '{{event}}':      fields.get('event', ''),
        '{{university}}': fields.get('university', ''),
        '{{city}}':       fields.get('city', ''),
        '{{faculty}}':    fields.get('faculty', ''),
        '{{date}}':       fields.get('date', ''),
        '{{doc_type}}':   DOC_TYPE_LABELS.get(fields.get('doc_type', ''), ''),
    }

    def replace_in_paragraph(paragraph):
        for run in paragraph.runs:
            for k, v in replacements.items():
                if k in run.text:
                    run.text = run.text.replace(k, v)

    for paragraph in doc.paragraphs:
        replace_in_paragraph(paragraph)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    replace_in_paragraph(paragraph)

    # сохраняем сначала как DOCX
    docx_out = str(output_path)
    if docx_out.lower().endswith('.pdf') or docx_out.lower().endswith('.png'):
        docx_out = os.path.splitext(docx_out)[0] + '.docx'
    doc.save(docx_out)

    if output_format.lower() == 'pdf':
        try:
            from docx2pdf import convert
            convert(docx_out, str(output_path))
            os.remove(docx_out)
            return str(output_path)
        except Exception as e:
            log.warning(
                f'DOCX→PDF недоступен ({e}). '
                f'Файл сохранён как DOCX: {docx_out}. '
                f'Установите MS Word или LibreOffice для конвертации.'
            )
            return docx_out

    return docx_out


# --------------------- public API ---------------------
def generate(template: dict, output_dir: str, output_format: str,
             fields: dict, user_id: int) -> dict:
    """
    Сгенерировать один документ.

    Параметры:
        template:      dict от db.get_template (id, name, file_path, file_format, doc_type)
        output_dir:    путь к папке мероприятия
        output_format: 'pdf' | 'png'
        fields:        dict с full_name, university, city, faculty, event, doc_type, date
        user_id:       для логирования

    Возвращает:
        {'status': 'success'|'failed', 'output_path': str|None, 'error': str|None}
    """
    try:
        ensure_dir(output_dir)
        fields = dict(fields)
        fields.setdefault('date', date.today().isoformat())

        ext = 'pdf' if output_format.lower() == 'pdf' else 'png'
        filename = build_output_filename(
            fields.get('doc_type', 'doc'),
            fields.get('full_name', ''),
            fields['date'],
            ext,
        )
        output_path = str(Path(output_dir) / filename)

        if template['file_format'].lower() == 'docx':
            actual = _generate_from_docx(template['file_path'], output_path,
                                         output_format, fields)
            output_path = actual
        else:
            _generate_from_image(template['file_path'], template['file_format'],
                                 output_path, output_format, fields)

        log.info(f'Generated for "{fields.get("full_name", "?")}" → {output_path}')
        return {'status': 'success', 'output_path': output_path, 'error': None}

    except Exception as e:
        log.error(f'Generation failed for "{fields.get("full_name", "?")}": {e}',
                  exc_info=True)
        return {'status': 'failed', 'output_path': None, 'error': str(e)}
