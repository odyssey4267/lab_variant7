"""Рабочая память: факты о матрице.

Факты — значения предикатов логической модели (исчисление предикатов): кванторы
«для всех» (∀) и «существует» (∃) реализованы функциями all() и any().
"""

from __future__ import annotations

from typing import Any, Dict, Sequence

from ..logic import EPS, column_all_zero, row_descending, row_symmetric, validate_matrix

Matrix = Sequence[Sequence[float]]

TINY = 1e-6  # значения с модулем меньше TINY (но не нулевые) считаются «близкими к нулю»

# Факты, которые извлекаются из матрицы.
FACT_INFO: Dict[str, str] = {
    "n": "число строк",
    "m": "число столбцов",
    "size": "число элементов n·m",
    "square": "матрица квадратная (n = m)",
    "is_vector": "одна строка или один столбец (n = 1 или m = 1)",
    "all_zero": "∀i ∀j a[i][j] = 0",
    "constant": "все элементы равны между собой",
    "zero_cols": "число нулевых столбцов",
    "has_zero_col": "∃j ∀i a[i][j] = 0",
    "desc_rows": "число строк, упорядоченных по убыванию",
    "all_rows_desc": "∀i строка i упорядочена по убыванию",
    "sym_rows": "число симметричных строк",
    "all_rows_sym": "∀i строка i симметрична",
    "has_sym_row": "∃i строка i симметрична",
    "has_negative": "∃ элемент a[i][j] < 0",
    "has_tiny": "∃ элемент, для которого 0 < |a[i][j]| < 1e-6",
}

# Факты, которые выводятся правилами (появляются в рабочей памяти в ходе вывода).
DERIVED_INFO: Dict[str, str] = {
    "matrix_class": "класс матрицы (нулевая, постоянная, вектор)",
    "sparse": "в матрице есть нулевые столбцы, их можно исключить",
    "strategy": "выбранная стратегия обработки",
}


def extract_facts(matrix: Matrix, eps: float = EPS) -> Dict[str, Any]:
    """Построить начальное содержимое рабочей памяти по матрице.

    Три логических вектора берутся из функций проекта (ЛР №1–3), поэтому система
    использует ту же логику, что и основная программа. Ошибка формата — ValueError.
    """
    n, m = validate_matrix(matrix)
    zero_cols = column_all_zero(matrix, eps)       # условие 1 варианта 7
    desc_rows = row_descending(matrix, eps)        # условие 2
    sym_rows = row_symmetric(matrix, eps)          # условие 3
    values = [float(x) for row in matrix for x in row]
    first = values[0]
    return {
        "n": n,
        "m": m,
        "size": n * m,
        "square": n == m,
        "is_vector": n == 1 or m == 1,
        "all_zero": all(abs(x) <= eps for x in values),                 # ∀∀
        "constant": all(abs(x - first) <= eps for x in values),
        "zero_cols": sum(zero_cols),
        "has_zero_col": any(zero_cols),                                 # ∃
        "desc_rows": sum(desc_rows),
        "all_rows_desc": all(desc_rows),                                # ∀
        "sym_rows": sum(sym_rows),
        "all_rows_sym": all(sym_rows),                                  # ∀
        "has_sym_row": any(sym_rows),                                   # ∃
        "has_negative": any(x < 0 for x in values),
        "has_tiny": any(0 < abs(x) < TINY for x in values),
    }
