"""Экспертная система «Обработка матриц»: меню, объяснения, данные из БД ЛР №5, rules.json.

Запуск:
    python src/expert_system.py                       # меню
    python src/expert_system.py examples/expert/s1.txt  # сразу разобрать матрицу из файла
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lab_variant7.expert import extract_facts, format_explanation, run  # noqa: E402
from lab_variant7.expert.facts import DERIVED_INFO, FACT_INFO  # noqa: E402
from lab_variant7.expert.integration import (  # noqa: E402
    eps_from_settings, list_db_matrices, matrix_from_db, open_db,
)
from lab_variant7.expert.knowledge import (  # noqa: E402
    RuleError, add_rule, build_rule, next_id, parse_value, save_rules,
)
from lab_variant7.expert.rules import get_rules  # noqa: E402
from lab_variant7.io_utils import format_matrix, read_matrix_console, read_matrix_file  # noqa: E402
from lab_variant7.logic import EPS  # noqa: E402

MENU = """
=== Экспертная система: обработка матриц ===
1. Разобрать матрицу (ввод с клавиатуры)
2. Разобрать матрицу из файла
3. Разобрать матрицу из базы данных (ЛР №5)
4. Показать базу правил
5. Добавить правило
0. Выход"""

SHOWN_FACTS = ("n", "m", "zero_cols", "desc_rows", "sym_rows", "all_zero", "constant")
NO_VALUE_OPS = ("exists", "missing")
YES = ("д", "да", "y", "yes")


def report(matrix, rules, eps=EPS):
    """Вывод: матрица, факты, рекомендации, стратегия и объяснение (сработавшие правила)."""
    facts = extract_facts(matrix, eps)
    result = run(rules, facts)
    print("\nМатрица:")
    print(format_matrix(matrix))
    print("\n--- Рабочая память (факты) ---")
    print(", ".join(f"{name} = {facts[name]}" for name in SHOWN_FACTS))
    print("\n--- Рекомендации системы ---")
    for text in result.recommendations or ["Особых рекомендаций нет."]:
        print("->", text)
    print(f"\nСтратегия обработки: {result.strategy}")
    print("\n--- Объяснение вывода (цепочка правил) ---")
    print(format_explanation(result))


def show_rules(rules):
    """Таблица правил: номер, приоритет, название и формула."""
    print(f"\n--- База правил ({len(rules)}) ---")
    for rule in rules:
        print(f"{rule['id']:>4}  приоритет {rule.get('priority', 0):>4}  {rule['name']}")
        if rule.get("formula"):
            print(f"      {rule['formula']}")


def analyze_from_db(rules):
    """Взять матрицу из базы данных ЛР №5 и разобрать её; eps берётся из настроек пользователя."""
    try:
        repo, session = open_db()
    except Exception as err:  # нет библиотек или базы — сообщаем, меню продолжает работать
        print(f"База данных недоступна: {err}")
        return
    try:
        items = list_db_matrices(repo, session)
        if not items:
            print("В базе нет матриц. Добавьте их: python src/db_demo.py или через API (/docs).")
            return
        for matrix_id, name, n, m in items:
            print(f"  [{matrix_id}] {name} ({n}x{m})")
        name, matrix = matrix_from_db(repo, session, int(input("Номер матрицы: ")))
        eps = eps_from_settings(repo, session)
        print(f"\nМатрица «{name}» из базы данных, eps = {eps:g}")
        report(matrix, rules, eps)
    except LookupError as err:
        print(f"Ошибка: {err}")
    finally:
        session.close()


def ask_conditions():
    """Диалог ввода условий правила (соединяются по И)."""
    print("Известные факты:")
    for name, text in {**FACT_INFO, **DERIVED_INFO}.items():
        print(f"  {name:<14} {text}")
    conditions = []
    while True:
        cond = {"fact": input("Факт: ").strip(), "op": input("Операция (==, !=, <, <=, >, >=, "
                                                            "exists, missing): ").strip()}
        if cond["op"] not in NO_VALUE_OPS:
            cond["value"] = parse_value(input("Значение (да/нет, число или текст): "))
        conditions.append(cond)
        if input("Добавить ещё условие (И)? [д/Н]: ").strip().lower() not in YES:
            return conditions


def add_rule_dialog(rules):
    """Добавить правило в rules.json без правки исходного кода. Возвращает новый список правил."""
    suggested = next_id(rules)
    rule_id = input(f"Идентификатор правила [{suggested}]: ").strip() or suggested
    name = input("Название правила: ").strip()
    conditions = ask_conditions()
    strategy = input("Какую стратегию вывести (Enter — не выводить): ").strip()
    recommend = input("Текст рекомендации (Enter — без рекомендации): ").strip()
    priority_text = input("Приоритет [20]: ").strip()
    try:
        rule = build_rule(rule_id, name, conditions, recommend, strategy,
                          int(priority_text) if priority_text else 20)
        new_rules = add_rule(rules, rule)
        save_rules(new_rules)
    except (RuleError, ValueError) as err:
        print(f"Правило не добавлено: {err}")
        return rules
    print(f"Правило {rule_id} добавлено и сохранено в rules.json.")
    return new_rules


def menu(rules):
    while True:
        print(MENU)
        try:
            choice = input("Выберите пункт: ").strip()
        except EOFError:
            return 0
        try:
            if choice == "0":
                return 0
            if choice == "1":
                report(read_matrix_console(), rules)
            elif choice == "2":
                report(read_matrix_file(input("Путь к файлу: ").strip()), rules)
            elif choice == "3":
                analyze_from_db(rules)
            elif choice == "4":
                show_rules(rules)
            elif choice == "5":
                rules = add_rule_dialog(rules)
            else:
                print("Нет такого пункта.")
        except (OSError, ValueError) as err:
            print(f"Ошибка: {err}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Экспертная система: обработка матриц.")
    parser.add_argument("file", nargs="?", help="файл с матрицей (формат: n m, затем n строк)")
    args = parser.parse_args(argv)
    try:
        rules = get_rules()
    except RuleError as err:
        print(f"Ошибка в базе правил: {err}", file=sys.stderr)
        return 1
    if args.file:
        try:
            report(read_matrix_file(args.file), rules)
        except (OSError, ValueError) as err:
            print(f"Ошибка: {err}", file=sys.stderr)
            return 1
        return 0
    return menu(rules)


if __name__ == "__main__":
    sys.exit(main())
