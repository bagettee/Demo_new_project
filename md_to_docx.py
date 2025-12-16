"""
Перевод MD-файла в docx
"""
import os
import json
import re
import logging
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.shared import OxmlElement, qn
import markdown
from bs4 import BeautifulSoup
from datetime import datetime

# Константа для отступа вложенного списка
LIST_INDENT_INCREMENT = Inches(0.25)


# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# Главная функция
def generate_docx():
    start_time = datetime.now()
    logger.info("Генерация документа")

    try:
        config = load_config()
        output_prefix = config.get('output_prefix', 'TechDoc')
        timestamp = datetime.now().strftime('%d.%m.%Y_%H.%M.%S')
        output_file = f'{output_prefix}_{timestamp}.docx'
        doc = Document()

        if 'title' in config:
            title_style = config.get('title_style', {})
            title_text = config['title']
            title = doc.add_heading(title_text, 0)

            for run in title.runs:
                apply_font_and_format(run, None, title_style)

            apply_font_and_format(None, title, title_style)

            align_str = title_style.get('alignment', 'center')
            title.alignment = get_alignment(align_str)

            doc.add_paragraph()

        base_path = Path(config.get('base_path', 'docs'))
        files_list = config.get('files', [])

        for idx, file_item in enumerate(files_list, 1):
            f_path = file_item['path'] if isinstance(file_item, dict) else file_item
            page_break = file_item.get('page_break', False) if isinstance(file_item, dict) else False

            full_path = base_path / f_path
            logger.info(f"[{idx}/{len(files_list)}] Обработка: {f_path}")

            if not full_path.exists():
                logger.warning(f"Файл не найден: {full_path}")
                continue

            md_to_docx_elements(doc, read_md_file(full_path), config)
            if page_break:
                doc.add_page_break()

        doc.save(output_file)
        elapsed = (datetime.now() - start_time).total_seconds()
        logger.info(
            f"DOCX Создан: {output_file}\nРазмер: {os.path.getsize(output_file) / 1024:.2f} KB\nВремя: {elapsed:.2f} сек"
        )

    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        exit(1)


# Фон параграфа
def set_paragraph_shading(paragraph, hex_color):
    if not hex_color:
        return
    color = hex_color.lstrip('#').upper()
    if not re.fullmatch(r'[0-9A-F]{6}', color):
        return
    shading = OxmlElement('w:shd')
    shading.set(qn('w:fill'), color)
    paragraph._element.get_or_add_pPr().append(shading)


# Обработка цвета в конфиге
def hex_to_rgb(hex_color):
    if not hex_color or not hex_color.startswith('#'):
        return RGBColor(0, 0, 0)
    try:
        return RGBColor(*tuple(int(hex_color.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)))
    except:
        return RGBColor(0, 0, 0)


# Выравнивание
def get_alignment(align_str):
    align_map = {
        'left': WD_ALIGN_PARAGRAPH.LEFT,
        'center': WD_ALIGN_PARAGRAPH.CENTER,
        'right': WD_ALIGN_PARAGRAPH.RIGHT,
        'justify': WD_ALIGN_PARAGRAPH.JUSTIFY
    }
    return align_map.get(align_str.lower(), WD_ALIGN_PARAGRAPH.LEFT)


# Шрифты
def apply_font_and_format(run, para, cfg):
    if run is not None:
        if 'font_family' in cfg:
            run.font.name = cfg['font_family']
        if 'font_size' in cfg:
            run.font.size = Pt(cfg['font_size'])
        if 'color' in cfg:
            run.font.color.rgb = hex_to_rgb(cfg['color'])
        if cfg.get('bold') is True:
            run.font.bold = True
        if cfg.get('italic') is True:
            run.font.italic = True

    if para is not None:
        if 'alignment' in cfg:
            para.alignment = get_alignment(cfg['alignment'])
        if 'space_before' in cfg:
            para.paragraph_format.space_before = Pt(cfg['space_before'])
        if 'space_after' in cfg:
            para.paragraph_format.space_after = Pt(cfg['space_after'])
        if 'line_spacing' in cfg:
            para.paragraph_format.line_spacing = cfg['line_spacing']
        if 'spacing_after' in cfg:
            para.paragraph_format.space_after = Pt(cfg['spacing_after'])
        elif 'paragraph_spacing_after' in cfg:
            para.paragraph_format.space_after = Pt(cfg['paragraph_spacing_after'])


# Удаление управляющих символов
def clean_text(text):
    if not text:
        return ''
    text = text.replace('\xa0', ' ').replace('\u200b', ' ')
    cleaned_text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
    cleaned_text = re.sub(r'[↑¶\r\t]', '', cleaned_text)
    cleaned_text = cleaned_text.strip()
    return cleaned_text


# Загрузка конфига
def load_config(config_path='config.json'):
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)


# Чтение файлов
def read_md_file(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()


# Заголовки и стили
def add_heading(doc, text, level, config):
    heading_cfg = config.get('headings', {})
    level_key = f'h{level}' if level <= 4 else 'h4'
    specific_cfg = heading_cfg.get(level_key, {})

    combined_cfg = heading_cfg.copy()
    combined_cfg.update(specific_cfg)

    text = clean_text(text)
    heading = doc.add_heading(text, level=level)

    for run in heading.runs:
        apply_font_and_format(run, None, combined_cfg)

    apply_font_and_format(None, heading, combined_cfg)


# Добавляет текст
def add_paragraph(doc, text, config, is_code=False):
    text = clean_text(text)
    if not text:
        return
    para = doc.add_paragraph()
    run = para.add_run(text)

    if is_code:
        cfg = config.get('code', {})
        apply_font_and_format(run, para, cfg)
        if 'left_indent_inches' in cfg:
            para.paragraph_format.left_indent = Inches(cfg['left_indent_inches'])
        if 'right_indent_inches' in cfg:
            para.paragraph_format.right_indent = Inches(cfg['right_indent_inches'])
        if 'background_color' in cfg:
            set_paragraph_shading(para, cfg['background_color'])
    else:
        cfg = config.get('text', {})
        apply_font_and_format(run, para, cfg)


# Форматирование текста (жирный/курсив/ссылки из HTML)
def apply_formatting_to_run(run, text, cfg, is_bold=False, is_italic=False, is_link=False):
    if is_bold:
        run.font.bold = True
    if is_italic:
        run.font.italic = True
    if is_link:
        run.font.underline = True
        run.font.color.rgb = RGBColor(0, 0, 255)

    run.text = clean_text(text)
    safe_cfg = {k: v for k, v in cfg.items() if k not in ('bold', 'italic')}
    apply_font_and_format(run, None, safe_cfg)


# Рекурсивная обработка содержимого элементов
def process_element_content(para, element, cfg):
    parts = []
    for child in element.contents:
        if isinstance(child, str):
            if child.strip():
                parts.append({'type': 'text', 'content': clean_text(child)})
        elif child.name in ('strong', 'b'):
            parts.append({'type': 'bold', 'content': clean_text(child.get_text())})
        elif child.name in ('em', 'i'):
            parts.append({'type': 'italic', 'content': clean_text(child.get_text())})
        elif child.name == 'a':
            parts.append({'type': 'link', 'content': clean_text(child.get_text())})
        else:
            process_element_content(para, child, cfg)

    for i, part in enumerate(parts):
        content = part['content']
        if not content:
            continue

        needs_leading_space = False
        if i > 0 and content[0] not in ".,;:!?)]}":
            needs_leading_space = True

        if needs_leading_space:
            run = para.add_run(" ")
            apply_font_and_format(run, None, cfg)

        if part['type'] == 'text':
            run = para.add_run(content)
            apply_font_and_format(run, None, cfg)
        elif part['type'] == 'bold':
            run = para.add_run()
            apply_formatting_to_run(run, content, cfg, is_bold=True)
        elif part['type'] == 'italic':
            run = para.add_run()
            apply_formatting_to_run(run, content, cfg, is_italic=True)
        elif part['type'] == 'link':
            run = para.add_run()
            apply_formatting_to_run(run, content, cfg, is_link=True)


# Поддержка вложенных списков
def process_list_element(doc, element, config, level=0):
    list_cfg = config.get('lists', {})
    is_ordered = (element.name == 'ol')

    for index, li in enumerate(element.find_all('li', recursive=False)):
        para = doc.add_paragraph()
        para.paragraph_format.left_indent = LIST_INDENT_INCREMENT * level
        para.paragraph_format.first_line_indent = Inches(0.25)

        prefix = f"{index + 1}. " if is_ordered else "• "
        run_prefix = para.add_run(prefix)
        apply_font_and_format(run_prefix, None, list_cfg)
        process_element_content(para, li, config.get('text', {}))
        apply_font_and_format(None, para, list_cfg)

        nested_lists = li.find_all(['ul', 'ol'], recursive=False)
        for nested_list in nested_lists:
            process_list_element(doc, nested_list, config, level + 1)


# Поддержка таблиц
def add_table(doc, table_element, config):
    table_cfg = config.get('tables', {})
    if 'color' not in table_cfg:
        table_cfg['color'] = '#000000'

    rows = table_element.find_all('tr')
    if not rows:
        return

    try:
        num_cols = max(len(row.find_all(['th', 'td'])) for row in rows)
        table = doc.add_table(rows=0, cols=num_cols)

        style_name = table_cfg.get('style', 'Table Grid')
        try:
            table.style = style_name
        except:
            logger.warning(f"Стиль таблицы '{style_name}' не найден. Используется стандартный.")

        for row in table.rows:
            for cell in row.cells:
                for border in ['top', 'bottom', 'left', 'right']:
                    getattr(cell._tc.tcPr, f'{border}').val = 'single'
                    getattr(cell._tc.tcPr, f'{border}').sz = 4
                    getattr(cell._tc.tcPr, f'{border}').color = '000000'

        for row in rows:
            cells = row.find_all(['th', 'td'])
            table_row = table.add_row()
            for j, cell in enumerate(cells):
                if j >= num_cols:
                    continue

                cell_obj = table_row.cells[j]
                cell_obj.paragraphs[0].clear()
                cell_soup = BeautifulSoup(str(cell), 'html.parser')
                process_element_content(cell_obj.paragraphs[0], cell_soup, config.get('text', {}))

                align_str = table_cfg.get('header_alignment', 'left') if cell.name == 'th' else table_cfg.get('cell_alignment', 'left')
                cell_obj.paragraphs[0].alignment = get_alignment(align_str)

        # Форматирование текста в таблице + header_bold
        for i, row in enumerate(table.rows):
            for j, cell in enumerate(row.cells):
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        apply_font_and_format(run, None, table_cfg)
                        original_cell_html = rows[i].find_all(['th', 'td'])[j] if i < len(rows) else None
                        if original_cell_html and original_cell_html.name == 'th' and table_cfg.get('header_bold'):
                            run.font.bold = True

    except Exception as e:
        logger.warning(f"Ошибка при создании таблицы: {e}. Таблица будет пропущена.")
        return


# Парсит MD и добавляет элементы в DOC
def md_to_docx_elements(doc, md_text, config):
    html = markdown.markdown(md_text, extensions=['extra', 'codehilite', 'tables'])
    soup = BeautifulSoup(html, 'html.parser')

    for element in soup.find_all(recursive=False):
        if element.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            text = element.get_text()
            add_heading(doc, text, int(element.name[1]), config)

        elif element.name == 'p':
            if element.get_text().strip():
                para = doc.add_paragraph()
                process_element_content(para, element, config.get('text', {}))

        elif element.name == 'pre':
            code_text = clean_text(element.get_text())
            for line in code_text.split('\n'):
                if line.strip():
                    add_paragraph(doc, line, config, is_code=True)

        elif element.name == 'div' and 'highlight' in element.get('class', []):
            code_text = clean_text(element.get_text())
            for line in code_text.split('\n'):
                if line.strip():
                    add_paragraph(doc, line, config, is_code=True)

        elif element.name in ['ul', 'ol']:
            process_list_element(doc, element, config, level=0)

        elif element.name == 'table':
            add_table(doc, element, config)

        elif element.name == 'hr':
            doc.add_paragraph('_' * 50)


if __name__ == "__main__":
    try:
        generate_docx()
    except Exception as e:
        logger.error(f"Скрипт завершился с критической ошибкой: {e}")