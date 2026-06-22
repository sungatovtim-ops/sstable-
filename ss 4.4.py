import os
import time


class SimpleSSTable:
    def __init__(self, filename):
        self.filename = filename

    def _parse_line(self, line):
        """Вспомогательный метод для парсинга строки в словарь."""
        parts = line.strip().split(" ", 2)
        idx = parts[0]
        name = parts[1] if len(parts) > 1 else "Unknown"
        role = parts[2] if len(parts) > 2 else "No Role"
        return {"id": idx, "name": name, "role": role}

    def read_all(self):
        """Читает все записи из файла."""
        if not os.path.exists(self.filename):
            return []

        people = []
        with open(self.filename, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                people.append(self._parse_line(line))
        return people

    def write_sorted(self, people):
        """Сортирует по id и перезаписывает файл (свойство SSTable)."""
        sorted_people = sorted(people, key=lambda x: int(x["id"]))
        with open(self.filename, "w", encoding="utf-8") as f:
            for p in sorted_people:
                f.write(f"{p['id']} {p['name']} {p['role']}\n")

    def add_person(self, person_id, name, role):
        """Добавляет сотрудника в текущую SSTable."""
        people = self.read_all()
        people.append({"id": str(person_id), "name": name, "role": role})
        self.write_sorted(people)
        print(f"   [SSTable] Запись физически создана в файле: {os.path.basename(self.filename)}")

    def get(self, search_key):
        """Ищет человека по ID в рамках этой таблицы."""
        all_people = self.read_all()
        for p in all_people:
            if p["id"] == search_key:
                return p
        return None

    @staticmethod
    def merge_and_compact(tables, output_filename):
        """[COMPACTION] Сливает несколько SSTable в один consolidated_file, удаляя дубли."""
        seen_ids = {}

        # Читаем таблицы от старых к новым.
        # Каждая последующая (более новая) перезаписывает данные по ID в словаре seen_ids.
        for table in tables:
            for person in table.read_all():
                seen_ids[person["id"]] = person

        # Сортируем по ID для сохранения свойства SSTable
        merged = sorted(seen_ids.values(), key=lambda x: int(x["id"]))

        # Записываем в итоговый файл
        result = SimpleSSTable(output_filename)
        result.write_sorted(merged)

        # Удаляем старые файлы, которые мы объединили
        for table in tables:
            if os.path.exists(table.filename) and os.path.abspath(table.filename) != os.path.abspath(output_filename):
                try:
                    os.remove(table.filename)
                    print(f"Старый сегмент {os.path.basename(table.filename)} удален.")
                except Exception as e:
                    print(f"Ошибка при удалении {table.filename}: {e}")

        return result


TARGET_DIR = "users"
os.makedirs(TARGET_DIR, exist_ok=True)


def load_tables():
    """Загружает все SSTable из папки, сортируя их по имени (timestamp)."""
    tables = []
    if not os.path.exists(TARGET_DIR):
        return tables

    # Благодаря timestamp в именах, sorted() выстроит их строго хронологически: от старых к новым
    for file_name in sorted(os.listdir(TARGET_DIR)):
        file_path = os.path.join(TARGET_DIR, file_name)
        if os.path.isfile(file_path) and file_name.endswith(".txt"):
            tables.append(SimpleSSTable(file_path))
    return tables

tables = load_tables()
if len(tables) > 3: #кол во файлов
    compacted_file = os.path.join(TARGET_DIR, "user_compacted.txt")
    print(f"Обнаружено файлов: {len(tables)}. Слияние при старте...")
    SimpleSSTable.merge_and_compact(tables, compacted_file)
else:
    print("Структура файлов оптимальна. Готов к работе в реальном времени.")

print("\nКоманды:\n 'add'  — добавить сотрудника (создаст новый файл)\n 'exit' — выход\n Или просто введите числовой ID для поиска.\n")


# --- ОСНОВНОЙ ЦИКЛ (ПРЯМОЙ ЭФИР) ---
while True:
    user_query = input("Введите ID или команду (add/exit): ").strip()

    if not user_query:
        continue

    if user_query.lower() == "exit":
        print("Завершение работы системы.")
        break

    elif user_query.lower() == "add":
        new_id = input("  ID: ").strip()
        new_name = input("  Имя: ").strip()
        new_role = input("  Роль: ").strip()

        if not new_id.isdigit():
            print("Ошибка: ID должен быть числом!\n")
            continue

        file_count = len(os.listdir("users"))

        timestamp = file_count + 1
        new_file_path = os.path.join(TARGET_DIR, f"data_{timestamp}.txt")

        # МГНОВЕННАЯ ЗАПИСЬ: Создаем новый сегмент на диске прямо сейчас
        new_sst = SimpleSSTable(new_file_path)
        new_sst.add_person(int(new_id), new_name, new_role)
        print(f"Создан новый активный сегмент.")

        current_tables = load_tables()
        if len(current_tables) >= 3: #кол во человек в файле
            print("\nЗапуск фонового компакшена")
            compacted_file = os.path.join(TARGET_DIR, "user_compacted.txt")
            SimpleSSTable.merge_and_compact(current_tables, compacted_file)
            print(" Компакшен завершен. Данные объединены в user_compacted.txt\n")
        else:
            print(f"Текущих сегментов в папке: {len(current_tables)}\n")

    else:
        if not user_query.isdigit():
            print("Ошибка: Введите числовой ID или команду 'add'/'exit'.\n")
            continue

        tables = load_tables()
        if not tables:
            print("База данных пуста (файлы отсутствуют)\n")
            continue

        person = None
        # Читаем файлы с конца (reversed): от самого свежего к самому старому
        for table in tables:
            p = table.get(user_query)
            if p:
                person = p
                print(f"Актуальная запись найдена в сегменте: {os.path.basename(table.filename)}")
                break  # Нашли самую свежую версию, остальные файлы игнорируем

        if person:
            print(f"Результат: ID {user_query} -> {person['name']} ({person['role']})\n")
        else:
            print(f"Сотрудник с ID {user_query} не найден\n")