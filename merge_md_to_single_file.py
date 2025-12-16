"""
Скрипт для объединения MD файлов в один .md документ.
Выполняет полную синхронизацию и перенумерацию файлов перед сборкой.
"""
import os
import json
import logging
from pathlib import Path
from datetime import datetime
import re


SOURCE_FILE = "tech_doc_test.md"
CONFIG_PATH = "config.json"
DOCS_DIR = "docs"

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Главный файл
def merge_md_files():
    start_time = datetime.now()
    logger.info("Сборка в единый документ MD")
    try:
        # Синк
        if not sync_and_renumber_files():
            logger.warning("Сборка отменена из-за ошибки синхронизации или пустого списка файлов.")
            return

        # Читаем актуальный конфиг после перенумерации
        config = load_config()
        combined_content = []

        base_path = Path(config.get('base_path', DOCS_DIR))
        files_list = config.get('files', [])

        if not files_list:
            logger.warning("Список файлов в config.json пуст. Сборка невозможна.")
            return

        logger.info(f"Добавление в конфиг")
        # Обновление конфига в базовой доке
        for idx, file_item in enumerate(files_list, 1):
            f_path = get_path_from_config_entry(file_item)
            full_path = base_path / f_path
            logger.info(f"[{idx}/{len(files_list)}] Добавление: {f_path}")

            if not full_path.exists():
                logger.warning(f"Файл не найден: {full_path}. Пропущен. (Должен был быть удален при синхронизации).")
                continue

            md_content = read_md_file(full_path)

            if md_content is not None:
                combined_content.append(md_content.strip())
                combined_content.append('\n\n')

        final_content = "\n\n".join(combined_content).strip()

        # Запись в файл
        with open(SOURCE_FILE, 'w', encoding='utf-8') as f:
            f.write(final_content)

        # Итоговая статистика
        elapsed = (datetime.now() - start_time).total_seconds()

        logger.info(f"\nУспешно собрано файлов: {len(files_list)}")
        logger.info(f"Итоговый файл: {SOURCE_FILE}")
        logger.info(f"Время выполнения: {elapsed:.2f} сек")

    except Exception as e:
        logger.error(f"Критическая ошибка при сборке документа: {e}")
        exit(1)


# Извлекает конфиг
def get_path_from_config_entry(file_entry):
    return file_entry.get('path') if isinstance(file_entry, dict) else file_entry


# Извлекает имя файла
def get_base_name(filename):
    # Удаляем нумерацию
    match = re.match(r'^(\d+)_', filename)
    if match:
        base_name = filename[len(match.group(0)):].strip()
    else:
        base_name = filename.strip()

    # Заменяем пробелы на подчеркивания
    base_name = base_name.replace(' ', '_')
    return base_name


# Загружает конфиг, проверяет его наличие
def load_config(config_path=CONFIG_PATH):
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error(f"Конфигурационный файл не найден: {config_path}")
        raise
    except json.JSONDecodeError as e:
        logger.error(f"Ошибка чтения JSON в {config_path}: {e}")
        raise


# Сохраняет конфиг на диск
def save_config(config, config_path=CONFIG_PATH):
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Ошибка при сохранении config.json: {e}")
        raise


# Чтение 1 файла
def read_md_file(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logger.error(f"Ошибка при чтении файла {file_path}: {e}")
        return None


# Перенумерация
def sync_and_renumber_files():
    logger.info("Синхронизация и Полная Перенумерация")
    try:
        config = load_config()
    except Exception:
        return False

    current_files_full = config.get('files', [])
    current_filenames_in_config = {get_path_from_config_entry(f) for f in current_files_full}

    if not os.path.exists(DOCS_DIR):
        logger.error(f"Папка {DOCS_DIR} не найдена")
        return False

    all_disk_files = [f for f in os.listdir(DOCS_DIR) if f.endswith('.md')]
    base_name_to_current_disk_name = {get_base_name(f): f for f in all_disk_files}

    # Добавление неотслеживаемых файлов в конец
    untracked_disk_files = [f for f in all_disk_files if f not in current_filenames_in_config]
    untracked_disk_files.sort()

    added_count = 0
    if untracked_disk_files:
        logger.info(f"\nНайдено новых файлов: {len(untracked_disk_files)}")
        for raw_file in untracked_disk_files:
            base_name_to_add = get_base_name(raw_file)

            if base_name_to_add in {get_base_name(get_path_from_config_entry(f)) for f in current_files_full}:
                logger.warning(f"Файл '{raw_file}' пропущен: Базовое имя '{base_name_to_add}' уже есть.")
                continue

            current_files_full.append(base_name_to_add)
            logger.info(f"  + Добавлен в config.json: {raw_file} (как '{base_name_to_add}')")
            added_count += 1

    config['files'] = current_files_full

    # Полная перенумерация
    logger.info("\nЗапуск полной перенумерации файлов на диске...")
    final_files_list = []
    renamed_count = 0

    for idx, file_entry in enumerate(config['files']):
        current_config_path = get_path_from_config_entry(file_entry)
        new_prefix = f"{idx + 1:02d}_"
        base_name = get_base_name(current_config_path)
        new_filename = new_prefix + base_name
        current_disk_filename = base_name_to_current_disk_name.get(base_name)

        if not current_disk_filename:
            logger.info(f"  - Удалён из конфига: '{current_config_path}' (Файл не найден на диске)")
            continue

        old_path = os.path.join(DOCS_DIR, current_disk_filename)
        new_path = os.path.join(DOCS_DIR, new_filename)

        if current_disk_filename != new_filename:
            try:
                if os.path.exists(new_path) and old_path != new_path:
                    logger.error(f"Конфликт: Файл {new_path} уже существует. Пропуск переименования.")
                    final_files_list.append(file_entry)
                    continue

                os.rename(old_path, new_path)
                logger.info(f"  Переименован: {current_disk_filename} -> {new_filename}")
                renamed_count += 1
            except OSError as e:
                logger.error(f"Критическая ошибка при переименовании {current_disk_filename}: {e}.")
                raise
        else:
            logger.info(f"  OK: {new_filename}")

        # Обновление записи в config
        if isinstance(file_entry, dict):
            file_entry['path'] = new_filename
            final_files_list.append(file_entry)
        else:
            final_files_list.append(new_filename)

    # Сохранение нового конфига на диск
    if final_files_list:
        config['files'] = final_files_list
        save_config(config)
        logger.info(f"\nУспешно выполнено: Переименовано {renamed_count} файлов, добавлено {added_count}.")
        return True
    else:
        logger.info("\nСписок файлов в config.json пуст после обработки.")
        return False


# Запуск
if __name__ == "__main__":
    try:
        merge_md_files()
    except Exception as e:
        logger.error(f"Скрипт завершился с критической ошибкой: {e}")
