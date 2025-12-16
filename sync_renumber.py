"""
Скрипт синхронизации и перенумерации.
1. Находит новые файлы в docs/ и добавляет их в конец config.json.
2. Полностью перенумеровывает ВСЕ файлы (01, 02, 03...) на диске
   и в config.json в соответствии с порядком, заданным в config.json.
"""
import os
import json
import logging
import re


CONFIG_FILE = 'config.json'
DOCS_DIR = 'docs'


# Логирование
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)


# Синхронизация и нумерация
def sync_and_renumber_sequential():
    logger.info("Синхронизация и нумерация")
    logger.info(" (Порядок берется из config.json)")

    # Проверяет есть ли конфиг
    if not os.path.exists(CONFIG_FILE):
        logger.error("config.json не найден!")
        return

    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"Ошибка чтения config.json: {e}")
        return

    # Текущий список файлов, который определяет порядок
    current_files_full = config.get('files', [])
    current_filenames_in_config = {get_path_from_config_entry(f) for f in current_files_full}

    # Сканирование папки
    if not os.path.exists(DOCS_DIR):
        logger.error(f"Папка {DOCS_DIR} не найдена")
        return

    all_disk_files = [f for f in os.listdir(DOCS_DIR) if f.endswith('.md')]

    # Маппинг для быстрого поиска на диске
    base_name_to_current_disk_name = {get_base_name(f): f for f in all_disk_files}

    # Добавление файлов в конец списка (Если они не отслеживаются в конфиге)
    untracked_disk_files = [f for f in all_disk_files if f not in current_filenames_in_config]
    untracked_disk_files.sort()  # Сортировка файлов по алфавиту перед добавлением

    added_count = 0
    if untracked_disk_files:
        logger.info(f"\nНайдено новых файлов: {len(untracked_disk_files)}")
        for raw_file in untracked_disk_files:
            # Нумерация с 01 (базовое имя файла)
            base_name_to_add = get_base_name(raw_file)

            # Проверка на дубликат base_name
            if base_name_to_add in {get_base_name(get_path_from_config_entry(f)) for f in current_files_full}:
                logger.warning(f"Файл '{raw_file}' пропущен: Base name '{base_name_to_add}' уже есть в конфиге.")
                continue

            current_files_full.append(base_name_to_add)
            logger.info(f"  Добавлено в конец конфига: {raw_file} (как '{base_name_to_add}')")
            added_count += 1

    config['files'] = current_files_full

    # Полная перенумерация всех файлов (отслеживаемых + новых)
    logger.info("\nЗапуск полной перенумерации файлов на диске и в конфиге...")
    final_files_list = []
    renamed_count = 0

    for idx, file_entry in enumerate(config['files']):
        current_config_path = get_path_from_config_entry(file_entry)

        # Индекс начинается с 1
        new_index = idx + 1
        new_prefix = f"{new_index:02d}_"

        # Чистое имя без номера
        base_name = get_base_name(current_config_path)

        # Формируем новое имя
        new_filename = new_prefix + base_name

        # Текущее имя на диске для операции rename
        current_disk_filename = base_name_to_current_disk_name.get(base_name)

        if not current_disk_filename:
            # Файл был в конфиге, но отсутствует на диске. Удаляем из конфига.
            logger.info(f"  Удалён: '{current_config_path}' (Файл не найден на диске)")
            continue

        old_path = os.path.join(DOCS_DIR, current_disk_filename)
        new_path = os.path.join(DOCS_DIR, new_filename)

        #Переименование на диске, если имя изменилось
        if current_disk_filename != new_filename:
            try:
                # Проверка, не пытается ли скрипт переименовать файл, который уже имеет целевое имя.
                if os.path.exists(new_path) and old_path != new_path:
                    logger.error(
                        f"Конфликт имен: Файл {new_path} уже существует. Пропуск переименования {current_disk_filename}.")
                    # В случае конфликта сохраняется старое имя в конфиге, чтобы не сломать сборку.
                    final_files_list.append(file_entry)
                    continue

                os.rename(old_path, new_path)
                logger.info(f"  Переименован: {current_disk_filename} -> {new_filename}")
                renamed_count += 1
            except OSError as e:
                logger.error(f"Критическая ошибка при переименовании {current_disk_filename}: {e}. Операция прервана.")
                raise
        else:
            logger.info(f"  OK: {new_filename}")

        # Обновление записи в списке config['files']
        if isinstance(file_entry, dict):
            file_entry['path'] = new_filename
            final_files_list.append(file_entry)
        else:
            final_files_list.append(new_filename)

    # Сохранение нового конфига
    if final_files_list:
        config['files'] = final_files_list

        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

        logger.info(f"\nУспешно обновлен config.json. Переименовано файлов: {renamed_count}")
        logger.info(f"Добавлено новых: {added_count}")
        logger.info(f"Общее количество файлов в конфиге: {len(final_files_list)}")
    else:
        logger.info("\n Список файлов в config.json пуст после обработки.")



# Извлекает пути из конфига
def get_path_from_config_entry(file_entry):
    return file_entry['path'] if isinstance(file_entry, dict) else file_entry



# Извлекает имя файла без нумерации
def get_base_name(filename):
    match = re.match(r'^(\d+)_', filename)
    if match:
        base_name = filename[len(match.group(0)):].strip()
    else:
        base_name = filename.strip()

    # Замена пробелов на подчеркивания
    base_name = base_name.replace(' ', '_')
    return base_name


# Запуск
if __name__ == "__main__":
    try:
        sync_and_renumber_sequential()
    except Exception as e:
        logger.error(f"Скрипт завершился с критической ошибкой: {e}")