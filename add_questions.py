#!/usr/bin/env python3
"""
Добавляет вопросы с указанной ссылки iqga.me в questions.json.
Дубли НЕ проверяются — все найденные вопросы дописываются в конец.
Каждому вопросу присваивается уникальный id и сохраняется source.

Использование:
    python add_questions.py                     # спросит ссылку
    python add_questions.py https://iqga.me/... # можно передать сразу
"""

import json
import sys
from pathlib import Path
from iqga_parser import parse_page

DATA_FILE = Path(__file__).resolve().parent / "questions.json"


def load_data():
    if DATA_FILE.is_file():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            print("⚠️  questions.json повреждён, начинаю с пустого списка.")
    return []


def save_data(data):
    DATA_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def next_id(data):
    return max((item.get("id", 0) for item in data), default=0) + 1


def main():
    url = sys.argv[1].strip() if len(sys.argv) > 1 else input("Ссылка на страницу iqga.me: ").strip()
    if not url:
        print("❌ Ссылка не указана.")
        return

    print(f"Парсим: {url}")
    try:
        new_items = parse_page(url)
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return

    if not new_items:
        print("⚠️  Вопросов не найдено — ничего не добавлено.")
        return

    data = load_data()
    next_id_value = next_id(data)

    for item in new_items:
        item["id"] = next_id_value
        item["source"] = url
        data.append(item)
        next_id_value += 1

    save_data(data)
    print(f"✅ Добавлено: {len(new_items)}")
    print(f"   Всего вопросов в {DATA_FILE.name}: {len(data)}")


if __name__ == "__main__":
    main()