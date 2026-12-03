#!/usr/bin/env python3
"""
Перебирает https://iqga.me/base/<N>/ для N от START до END,
парсит каждую страницу и дописывает вопросы в questions.json.
При любой ошибке (404, таймаут, нет маркера) — идёт дальше.

Использование:
    python crawl_iqga.py                # 1..9999
    python crawl_iqga.py 1 500          # диапазон
    python crawl_iqga.py 1000 1200      # можно с любого места
"""

import json
import sys
import time
from pathlib import Path

from iqga_parser import parse_page

DATA_FILE = Path(__file__).resolve().parent / "questions.json"
BASE_URL = "https://iqga.me/base/{}/"

# Пауза между запросами, чтобы не злить сайт (сек)
DELAY = 0.5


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
    start, end = 1, 9999
    if len(sys.argv) >= 3:
        start, end = int(sys.argv[1]), int(sys.argv[2])
    elif len(sys.argv) == 2:
        start = int(sys.argv[1])

    data = load_data()
    next_id_value = next_id(data)
    total_added = 0
    total_ok, total_fail = 0, 0

    print(f"Диапазон: {start}..{end}")
    print(f"Стартовый id: {next_id_value}")
    print(f"Вопросов в файле до начала: {len(data)}\n")

    for n in range(start, end + 1):
        url = BASE_URL.format(n)
        try:
            items = parse_page(url)
        except Exception as e:
            # 404, таймаут, нет маркера — просто идём дальше
            total_fail += 1
            print(f"[{n}] ✗ {type(e).__name__}: {str(e)[:80]}")
            time.sleep(DELAY)
            continue

        if not items:
            total_fail += 1
            print(f"[{n}] ✗ пусто (нет вопросов)")
            time.sleep(DELAY)
            continue

        for item in items:
            item["id"] = next_id_value
            item["source"] = url
            data.append(item)
            next_id_value += 1
            total_added += 1

        total_ok += 1
        print(f"[{n}] ✓ +{len(items)} (всего {len(data)})")

        # Сохраняем после каждой успешной страницы —
        # чтобы при падении не потерять прогресс
        save_data(data)
        time.sleep(DELAY)

    # Финальное сохранение на всякий случай
    save_data(data)

    print("\n=== Итог ===")
    print(f"Успешных страниц: {total_ok}")
    print(f"Пропущено (ошибки/пусто): {total_fail}")
    print(f"Добавлено вопросов: {total_added}")
    print(f"Всего в {DATA_FILE.name}: {len(data)}")


if __name__ == "__main__":
    main()