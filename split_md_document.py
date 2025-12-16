"""
Скрипт для разрезделения большого документа на маленькие
"""
import os
import re
import json
import logging
from datetime import datetime


SOURCE_FILE = "tech_doc_test.md"
OUTPUT_DIR = "docs"

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)


# Главная функция
def main():
    start_time = datetime.now()
    logger.info(f"Разбиение документа")
    try:
        sections = extract_sections(read_source_document())
        file_list = write_sections_to_files(sections)
        update_config_json(file_list)

        elapsed_time = (datetime.now() - start_time).total_seconds()
        logger.info(f"\nГотово! Обработано разделов: {len(file_list)}")
        logger.info(f"Время выполнения: {elapsed_time:.2f} сек")
    except Exception as e:
        logger.error(f"Ошибка: {e}")


# Читает файл и проверяет его существование
def read_source_document():
    logger.info(f"Чтение: {SOURCE_FILE}")
    if not os.path.exists(SOURCE_FILE):
        raise FileNotFoundError(f"Нет файла {SOURCE_FILE}")
    with open(SOURCE_FILE, 'r', encoding='utf-8') as f:
        return f.read()


# Делит файл на кусочки
def extract_sections(content):
    sections = []
    parts = re.split(r'^# (.+)$', content, flags=re.MULTILINE)
    section_index = 1

    for i in range(1, len(parts), 2):
        if i + 1 <= len(parts):
            title = parts[i].strip()
            section_content = parts[i + 1] if i + 1 < len(parts) else ""
            filename = generate_filename(title, section_index)
            sections.append({
                'title': title,
                'filename': filename,
                'content': f"# {title}\n{section_content}"
            })
            section_index += 1
    return sections


# Замена недопустимых символов
def generate_filename(title, index):
    filename = re.sub(r'[^\w\s-]', '', title)
    filename = re.sub(r'\s+', '_', filename)
    tr = {'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo', 'ж': 'zh', 'з': 'z', 'и': 'i',
          'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
          'ф': 'f', 'х': 'h', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch', 'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e',
          'ю': 'yu', 'я': 'ya'}
    filename = ''.join([tr.get(x.lower(), x) for x in filename])
    return f"{index:02d}_{filename[:50]}.md"


# Удаляет все существующие .md файлы если они есть
def cleanup_output_dir():
    deleted_count = 0
    logger.info(f"Очистка папки {OUTPUT_DIR} от старых .md файлов...")
    for item in os.listdir(OUTPUT_DIR):
        if item.endswith(".md"):
            try:
                os.remove(os.path.join(OUTPUT_DIR, item))
                deleted_count += 1
            except OSError as e:
                logger.error(f"Не удалось удалить файл {item}: {e}")
    logger.info(f"Удалено {deleted_count} старых .md файлов.")


# Непосредственно запись в папку докс
def write_sections_to_files(sections):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    cleanup_output_dir()

    file_list = []
    logger.info("\nЗапись модулей:")
    for section in sections:
        filepath = os.path.join(OUTPUT_DIR, section['filename'])
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(section['content'])
        file_list.append(section['filename'])
        logger.info(f"  + {section['filename']}")
    return file_list


# Обновляет конфиг
def update_config_json(file_list):
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, "config.json")

    if os.path.exists(config_path):
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    else:
        config = {"title": "Doc", "base_path": "docs", "files": []}  # Упрощено

    config['files'] = file_list

    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


# Запуск
if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"Скрипт завершился с критической ошибкой: {e}")