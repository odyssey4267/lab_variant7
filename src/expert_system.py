"""Экспертная система «Обработка матриц» (уровень 1): консольная программа.

Запуск:
    python src/expert_system.py                       # ввод матрицы с клавиатуры
    python src/expert_system.py examples/expert/s1.txt  # ввод из файла
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from matrix_lab.expert import extract_facts, run  # noqa: E402
from matrix_lab.expert.rules import get_rules  # noqa: E402
from matrix_lab.io_utils import format_matrix, read_matrix_console, read_matrix_file  # noqa: E402

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Экспертная система: обработка матриц.")
    parser.add_argument("file", nargs="?", help="файл с матрицей (формат: n m, затем n строк)")
    args = parser.parse_args(argv)

    print("=== Экспертная система: обработка матриц ===")
    try:
        matrix = read_matrix_file(args.file) if args.file else read_matrix_console()
        result = run(get_rules(), extract_facts(matrix))  # прямой вывод по базе правил
    except (OSError, ValueError) as err:
        print(f"Ошибка: {err}", file=sys.stderr)
        return 1

    print("\nМатрица:")
    print(format_matrix(matrix))
    print("\n--- Рекомендации системы ---")
    for text in result.recommendations or ["Особых рекомендаций нет."]:
        print("->", text)
    print(f"\nСтратегия обработки: {result.strategy}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
