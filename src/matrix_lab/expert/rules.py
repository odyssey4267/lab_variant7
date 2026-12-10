"""База правил (продукции «ЕСЛИ — ТО») по умолчанию.

Формат правила описан в engine.py. На уровне 3 те же правила хранятся в rules.json.
"""

from __future__ import annotations

from typing import Any, Dict, List

Rule = Dict[str, Any]


def _fact(name: str, op: str, value: Any = None) -> Dict[str, Any]:
    cond: Dict[str, Any] = {"fact": name, "op": op}
    if op not in ("exists", "missing"):
        cond["value"] = value
    return cond


DEFAULT_RULES: List[Rule] = [
    {
        "id": "R1", "name": "Нулевая матрица", "priority": 100,
        "formula": "∀i ∀j a[i][j] = 0  →  класс = «нулевая»",
        "if": _fact("all_zero", "==", True),
        "then": {
            "set": {"matrix_class": "нулевая"},
            "recommend": "Матрица нулевая: все столбцы нулевые, результат очевиден.",
        },
    },
    {
        "id": "R2", "name": "Постоянная матрица", "priority": 100,
        "formula": "∀ элементов a[i][j] равны ∧ ¬(все нулевые)  →  класс = «постоянная»",
        "if": {"all": [_fact("constant", "==", True), _fact("all_zero", "==", False)]},
        "then": {
            "set": {"matrix_class": "постоянная"},
            "recommend": "Все элементы равны: строки симметричны, достаточно проверить одну строку.",  # noqa: E501
        },
    },
    {
        "id": "R3", "name": "Есть нулевые столбцы", "priority": 70,
        "formula": "∃j ∀i a[i][j] = 0 ∧ ¬(все нулевые)  →  можно исключить нулевые столбцы",
        "if": {"all": [_fact("has_zero_col", "==", True), _fact("all_zero", "==", False)]},
        "then": {
            "set": {"sparse": True},
            "recommend": "Нулевых столбцов: {zero_cols} из {m} — исключите их из дальнейших вычислений.",  # noqa: E501
        },
    },
    {
        "id": "R4", "name": "Все строки симметричны", "priority": 40,
        "formula": "∀i строка i симметрична  →  хранить половины строк",
        "if": _fact("all_rows_sym", "==", True),
        "then": {
            "recommend": "Все строки симметричны: матрицу можно хранить половинами строк.",
        },
    },
    {
        "id": "R5", "name": "Все строки упорядочены по убыванию", "priority": 40,
        "formula": "∀i строка i упорядочена по убыванию  →  допустим бинарный поиск в строке",
        "if": _fact("all_rows_desc", "==", True),
        "then": {
            "recommend": "Все строки упорядочены по убыванию: в строке допустим бинарный поиск.",
        },
    },
    {
        "id": "R6", "name": "Часть строк симметрична", "priority": 40,
        "formula": "∃i строка i симметрична ∧ ¬∀i строка i симметрична  →  проверять построчно",
        "if": {"all": [_fact("has_sym_row", "==", True), _fact("all_rows_sym", "==", False)]},
        "then": {
            "recommend": "Симметричны {sym_rows} из {n} строк: условие 3 проверяйте построчно.",
        },
    },
    {
        "id": "R7", "name": "Значения, близкие к нулю", "priority": 50,
        "formula": "∃ элемент: 0 < |a[i][j]| < 1e-6  →  проверить eps",
        "if": _fact("has_tiny", "==", True),
        "then": {
            "recommend": "Есть значения, близкие к нулю (0 < |a| < 1e-6): результат зависит от eps, "  # noqa: E501
                         "проверьте настройку eps.",
        },
    },
    {
        "id": "R8", "name": "Матрица-вектор", "priority": 30,
        "formula": "(n = 1 ∨ m = 1) ∧ класс не определён  →  класс = «вектор»",
        "if": {"all": [_fact("is_vector", "==", True), _fact("matrix_class", "missing")]},
        "then": {
            "set": {"matrix_class": "вектор"},
            "recommend": "Матрица состоит из одной строки или одного столбца: условия по строкам "
                         "и столбцам вырождаются.",
        },
    },
    {
        "id": "R9", "name": "Большая матрица", "priority": 80,
        "formula": "n·m > 10000 ∧ стратегия не выбрана  →  обработка через БД и REST API",
        "if": {"all": [_fact("size", ">", 10000), _fact("strategy", "missing")]},
        "then": {
            "set": {"strategy": "обработка через БД и REST API"},
            "recommend": "Матрица большая ({size} элементов): храните её в БД и запускайте "
                         "обработку через REST API.",
        },
    },
    {
        "id": "R10", "name": "Стратегия для нулевой матрицы", "priority": 90,
        "formula": "класс = «нулевая» ∧ стратегия не выбрана  →  пропустить обработку",
        "if": {"all": [_fact("matrix_class", "==", "нулевая"), _fact("strategy", "missing")]},
        "then": {"set": {"strategy": "пропустить обработку"}},
    },
    {
        "id": "R11", "name": "Стратегия для постоянной матрицы", "priority": 90,
        "formula": "класс = «постоянная» ∧ стратегия не выбрана  →  обработать одну строку",
        "if": {"all": [_fact("matrix_class", "==", "постоянная"), _fact("strategy", "missing")]},
        "then": {"set": {"strategy": "упрощённая обработка (одна строка)"}},
    },
    {
        "id": "R12", "name": "Стратегия для разреженной матрицы", "priority": 60,
        "formula": "sparse = истина ∧ стратегия не выбрана  →  обработка без нулевых столбцов",
        "if": {"all": [_fact("sparse", "==", True), _fact("strategy", "missing")]},
        "then": {"set": {"strategy": "разреженная обработка (без нулевых столбцов)"}},
    },
    {
        "id": "R13", "name": "Стратегия по умолчанию", "priority": -100,
        "formula": "стратегия не выбрана  →  полная обработка",
        "if": _fact("strategy", "missing"),
        "then": {"set": {"strategy": "полная обработка"}},
    },
]


def get_rules() -> List[Rule]:
    """Правила для работы системы: из rules.json, если он есть (уровень 3), иначе DEFAULT_RULES."""
    try:
        from . import knowledge
    except ImportError:  # модуль knowledge.py появляется на уровне 3
        return list(DEFAULT_RULES)
    if knowledge.RULES_PATH.exists():
        return knowledge.load_rules()
    return list(DEFAULT_RULES)
