"""
Графический интерфейс на FreeSimpleGUI.

Вкладки:
1. Одиночная генерация
2. Пакетная генерация
3. Шаблоны
4. История
5. Настройки

Роли:
- admin    — может удалять шаблоны
- operator — только генерация и просмотр истории
"""

from datetime import date
from pathlib import Path

import FreeSimpleGUI as sg

import db
from batch import process_csv
from generator import generate
from logger_config import get_logger
from utils import safe_filename

log = get_logger('ui')

DOC_TYPES    = ['certificate', 'diploma', 'participant_certificate']
FILE_FORMATS = ['png', 'jpeg', 'pdf', 'docx']

sg.theme('SystemDefault1')


# =====================================================================
#  ВХОД В СИСТЕМУ
# =====================================================================
def login_dialog() -> dict | None:
    """Простой выбор пользователя из БД."""
    try:
        users = db.list_users()
    except Exception as e:
        sg.popup_error(f'Не удалось получить список пользователей:\n{e}')
        return None

    if not users:
        sg.popup_error('В БД нет пользователей. Запустите seed.sql.')
        return None

    options = [f'{u["id"]}: {u["username"]} ({u["role"]})' for u in users]
    layout = [
        [sg.Text('Войти как:')],
        [sg.Combo(options, default_value=options[0], readonly=True, size=(40, 1), key='-USER-')],
        [sg.Button('Войти', bind_return_key=True), sg.Button('Отмена')],
    ]
    win = sg.Window('Вход в систему', layout, modal=True)
    selected = None
    while True:
        ev, vals = win.read()
        if ev in (sg.WIN_CLOSED, 'Отмена'):
            break
        if ev == 'Войти':
            user_id = int(vals['-USER-'].split(':')[0])
            selected = next((u for u in users if u['id'] == user_id), None)
            break
    win.close()
    return selected


# =====================================================================
#  ВСПОМОГАТЕЛЬНЫЕ
# =====================================================================
def _template_options(templates):
    return [f'{t["id"]}: {t["name"]} [{t["doc_type"]}, {t["file_format"]}]' for t in templates]


def _parse_id(option_str):
    if not option_str:
        return None
    try:
        return int(option_str.split(':')[0])
    except (ValueError, IndexError):
        return None


# =====================================================================
#  КОМПОНОВКА ГЛАВНОГО ОКНА
# =====================================================================
def build_main_layout(user: dict):
    is_admin = user['role'] == 'admin'
    templates = db.list_templates()
    tpl_opts = _template_options(templates)

    # ----- Вкладка 1: Одиночная генерация -----
    single_tab = [
        [sg.Text('Мероприятие:',   size=(18, 1)), sg.Input(key='-S_EVENT-', size=(50, 1))],
        [sg.Text('Шаблон:',         size=(18, 1)), sg.Combo(tpl_opts, key='-S_TPL-', size=(48, 1), readonly=True)],
        [sg.Text('Тип документа:',  size=(18, 1)), sg.Combo(DOC_TYPES, key='-S_DOC_TYPE-', default_value='certificate', size=(48, 1), readonly=True)],
        [sg.Text('ФИО участника:',  size=(18, 1)), sg.Input(key='-S_NAME-', size=(50, 1))],
        [sg.Text('Университет:',    size=(18, 1)), sg.Input(key='-S_UNI-', size=(50, 1))],
        [sg.Text('Город:',           size=(18, 1)), sg.Input(key='-S_CITY-', size=(50, 1))],
        [sg.Text('Факультет:',       size=(18, 1)), sg.Input(key='-S_FAC-', size=(50, 1))],
        [sg.Text('Формат выхода:',   size=(18, 1)),
         sg.Radio('PNG', 'S_OUT', default=True, key='-S_OUT_PNG-'),
         sg.Radio('PDF', 'S_OUT', key='-S_OUT_PDF-')],
        [sg.Button('Сгенерировать', key='-S_GEN-', size=(20, 1))],
    ]

    # ----- Вкладка 2: Пакетная генерация -----
    batch_tab = [
        [sg.Text('CSV-файл:', size=(18, 1)), sg.Input(key='-B_CSV-', size=(40, 1)),
         sg.FileBrowse(file_types=(('CSV', '*.csv'),))],
        [sg.Text('Мероприятие:', size=(18, 1)), sg.Input(key='-B_EVENT-', size=(50, 1))],
        [sg.Text('Шаблон:',       size=(18, 1)), sg.Combo(tpl_opts, key='-B_TPL-', size=(48, 1), readonly=True)],
        [sg.Text('Формат выхода:', size=(18, 1)),
         sg.Radio('PNG', 'B_OUT', default=True, key='-B_OUT_PNG-'),
         sg.Radio('PDF', 'B_OUT', key='-B_OUT_PDF-')],
        [sg.ProgressBar(100, orientation='h', size=(50, 20), key='-B_PROG-')],
        [sg.Multiline('', size=(70, 12), key='-B_LOG-', autoscroll=True, disabled=True)],
        [sg.Button('Запустить', key='-B_RUN-', size=(20, 1))],
    ]

    # ----- Вкладка 3: Шаблоны -----
    template_rows = [[t['id'], t['name'], t['doc_type'], t['file_format']] for t in templates]
    template_tab = [
        [sg.Table(values=template_rows,
                  headings=['ID', 'Название', 'Тип', 'Формат'],
                  key='-T_TABLE-', auto_size_columns=True, justification='left',
                  num_rows=12, expand_x=True)],
        [sg.Button('Обновить',            key='-T_REFRESH-'),
         sg.Button('Добавить шаблон',     key='-T_ADD-'),
         sg.Button('Удалить выделенный', key='-T_DEL-', disabled=not is_admin)],
    ]

    # ----- Вкладка 4: История -----
    history_tab = [
        [sg.Text('Фильтр по мероприятию:'), sg.Input(key='-H_FILTER-', size=(40, 1)),
         sg.Button('Применить', key='-H_APPLY-'),
         sg.Button('Обновить',  key='-H_REFRESH-')],
        [sg.Table(values=[],
                  headings=['Дата', 'Мероприятие', 'Участник', 'Тип', 'Формат', 'Статус'],
                  key='-H_TABLE-', auto_size_columns=True, justification='left',
                  num_rows=15, expand_x=True)],
    ]

    # ----- Вкладка 5: Настройки -----
    settings = db.get_settings(user['id'])
    settings_tab = [
        [sg.Text('Путь к выходной папке:', size=(28, 1)),
         sg.Input(settings.get('output_path', 'output/'), key='-ST_OUT-', size=(40, 1)),
         sg.FolderBrowse()],
        [sg.Text('Размер шрифта по умолчанию:', size=(28, 1)),
         sg.Input(settings.get('default_font_size', '36'), key='-ST_FSIZE-', size=(10, 1))],
        [sg.Button('Сохранить', key='-ST_SAVE-')],
        [sg.HorizontalSeparator()],
        [sg.Text('Информация:', font=('Any', 9, 'italic'))],
        [sg.Text(f'Пользователь: {user["username"]}  |  Роль: {user["role"]}')],
    ]

    layout = [
        [sg.Text(f'Пользователь: {user["username"]}  |  Роль: {user["role"]}',
                 font=('Any', 9, 'italic'))],
        [sg.TabGroup([[
            sg.Tab('Одиночная генерация', single_tab),
            sg.Tab('Пакетная генерация',  batch_tab),
            sg.Tab('Шаблоны',              template_tab),
            sg.Tab('История',              history_tab),
            sg.Tab('Настройки',            settings_tab),
        ]], expand_x=True, expand_y=True)],
        [sg.Button('Выход', key='-EXIT-')],
    ]
    return layout


# =====================================================================
#  ГЛАВНЫЙ ЦИКЛ
# =====================================================================
def run_app(user: dict):
    layout = build_main_layout(user)
    window = sg.Window('Генератор грамот и сертификатов — MVP',
                       layout, resizable=True, finalize=True, size=(950, 650))

    while True:
        ev, vals = window.read()
        if ev in (sg.WIN_CLOSED, '-EXIT-'):
            break

        # одиночная генерация
        if ev == '-S_GEN-':
            _handle_single(vals, user)
        # пакетная генерация
        elif ev == '-B_RUN-':
            _handle_batch(window, vals, user)
        # шаблоны
        elif ev == '-T_REFRESH-':
            _refresh_templates(window)
        elif ev == '-T_ADD-':
            _handle_add_template(user)
            _refresh_templates(window)
        elif ev == '-T_DEL-':
            _handle_del_template(vals)
            _refresh_templates(window)
        # история
        elif ev == '-H_APPLY-':
            _refresh_history(window, vals.get('-H_FILTER-', ''))
        elif ev == '-H_REFRESH-':
            _refresh_history(window, '')
        # настройки
        elif ev == '-ST_SAVE-':
            _handle_save_settings(vals, user)

    window.close()


# =====================================================================
#  ОБРАБОТЧИКИ СОБЫТИЙ
# =====================================================================
def _handle_single(vals, user):
    tpl_id = _parse_id(vals['-S_TPL-'])
    if not tpl_id:
        sg.popup_error('Выберите шаблон')
        return

    name = vals['-S_NAME-'].strip()
    event = vals['-S_EVENT-'].strip()
    if not name or not event:
        sg.popup_error('Заполните «Мероприятие» и «ФИО»')
        return

    template = db.get_template(tpl_id)
    output_format = 'pdf' if vals['-S_OUT_PDF-'] else 'png'

    output_base = db.get_settings(user['id']).get('output_path', 'output/')
    output_dir = str(Path(output_base) / safe_filename(event))
    event_id = db.get_or_create_event(event, output_dir)

    participant_id = db.create_participant(
        name, vals['-S_UNI-'].strip(), vals['-S_CITY-'].strip(), vals['-S_FAC-'].strip()
    )

    fields = {
        'full_name':  name,
        'university': vals['-S_UNI-'].strip(),
        'city':       vals['-S_CITY-'].strip(),
        'faculty':    vals['-S_FAC-'].strip(),
        'event':      event,
        'doc_type':   vals['-S_DOC_TYPE-'],
        'date':       date.today().isoformat(),
    }

    result = generate(template, output_dir, output_format, fields, user['id'])
    db.save_generation(
        user_id=user['id'], event_id=event_id, participant_id=participant_id,
        template_id=tpl_id, output_path=result['output_path'],
        output_format=output_format, status=result['status'],
        error_message=result['error'],
    )

    if result['status'] == 'success':
        sg.popup_ok(f'Готово!\n{result["output_path"]}', title='Успех')
    else:
        sg.popup_error(f'Ошибка генерации:\n{result["error"]}')


def _handle_batch(window, vals, user):
    csv_path = vals['-B_CSV-'].strip()
    event = vals['-B_EVENT-'].strip()
    tpl_id = _parse_id(vals['-B_TPL-'])

    if not csv_path or not event or not tpl_id:
        sg.popup_error('Заполните все поля')
        return
    if not Path(csv_path).exists():
        sg.popup_error(f'Файл не найден:\n{csv_path}')
        return

    template = db.get_template(tpl_id)
    output_format = 'pdf' if vals['-B_OUT_PDF-'] else 'png'
    output_base = db.get_settings(user['id']).get('output_path', 'output/')

    window['-B_LOG-'].update('')
    window['-B_PROG-'].update(0)

    def progress_cb(current, total, status):
        window['-B_PROG-'].update(int(current / total * 100) if total else 0)
        window['-B_LOG-'].print(f'[{current}/{total}] {status}')
        window.refresh()

    try:
        res = process_csv(csv_path, template, event, output_format,
                          user['id'], output_base=output_base, progress_cb=progress_cb)
        sg.popup_ok(
            f'Обработано: {res["total"]}\n'
            f'Успешно:   {res["success"]}\n'
            f'Ошибок:    {res["failed"]}\n'
            f'Папка:     {res["output_dir"]}',
            title='Пакет завершён',
        )
    except Exception as e:
        log.error(f'Batch failed: {e}', exc_info=True)
        sg.popup_error(f'Ошибка пакетной генерации:\n{e}')


def _refresh_templates(window):
    templates = db.list_templates()
    rows = [[t['id'], t['name'], t['doc_type'], t['file_format']] for t in templates]
    window['-T_TABLE-'].update(values=rows)
    opts = _template_options(templates)
    window['-S_TPL-'].update(values=opts)
    window['-B_TPL-'].update(values=opts)


def _handle_add_template(user):
    layout = [
        [sg.Text('Название:'), sg.Input(key='-NEW_NAME-')],
        [sg.Text('Файл:'), sg.Input(key='-NEW_FILE-'),
         sg.FileBrowse(file_types=(('Шаблоны', '*.png *.jpg *.jpeg *.pdf *.docx'),))],
        [sg.Text('Формат:'), sg.Combo(FILE_FORMATS, key='-NEW_FMT-',
                                       default_value='png', readonly=True)],
        [sg.Text('Тип:'),    sg.Combo(DOC_TYPES, key='-NEW_TYPE-',
                                       default_value='certificate', readonly=True)],
        [sg.Button('Добавить'), sg.Button('Отмена')],
    ]
    w = sg.Window('Новый шаблон', layout, modal=True)
    while True:
        ev, vals = w.read()
        if ev in (sg.WIN_CLOSED, 'Отмена'):
            break
        if ev == 'Добавить':
            if not vals['-NEW_NAME-'] or not vals['-NEW_FILE-']:
                sg.popup_error('Заполните название и выберите файл')
                continue
            try:
                db.add_template(vals['-NEW_NAME-'], vals['-NEW_FILE-'],
                                vals['-NEW_FMT-'], vals['-NEW_TYPE-'], user['id'])
                sg.popup_ok('Шаблон добавлен')
                break
            except Exception as e:
                sg.popup_error(f'Ошибка:\n{e}')
    w.close()


def _handle_del_template(vals):
    sel = vals.get('-T_TABLE-', [])
    if not sel:
        sg.popup_error('Выделите шаблон в таблице')
        return
    idx = sel[0]
    templates = db.list_templates()
    if idx >= len(templates):
        return
    template = templates[idx]
    if sg.popup_yes_no(f'Удалить шаблон «{template["name"]}»?') == 'Yes':
        db.soft_delete_template(template['id'])
        sg.popup_ok('Удалено (soft delete)')


def _refresh_history(window, event_filter):
    history = db.list_history(event_name_filter=event_filter or None)
    rows = []
    for h in history:
        rows.append([
            h['generated_at'].strftime('%Y-%m-%d %H:%M') if h['generated_at'] else '',
            h['event_name'] or '',
            h['full_name'] or '',
            h['doc_type'] or '',
            h['output_format'] or '',
            h['status'] or '',
        ])
    window['-H_TABLE-'].update(values=rows)


def _handle_save_settings(vals, user):
    db.save_setting(user['id'], 'output_path',       vals['-ST_OUT-'])
    db.save_setting(user['id'], 'default_font_size', vals['-ST_FSIZE-'])
    sg.popup_ok('Настройки сохранены')
