"""Формирование данных для CRM: расчёт по матрице (логические векторы + экспертная система)
и поля карточки сделки (заказа)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Sequence

from ..expert import extract_facts, run
from ..logic import EPS, column_all_zero, row_descending, row_symmetric

SOURCE_ID = "MATRIX_LAB"


def build_calculation(matrix: Sequence[Sequence[float]], rules: List[Dict[str, Any]],
                      eps: float = EPS) -> Dict[str, Any]:
    """Инженерный расчёт по заявке: три логических вектора варианта 7 и рекомендации ЭС (ЛР №6)."""
    facts = extract_facts(matrix, eps)
    result = run(rules, facts)
    return {
        "size": [facts["n"], facts["m"]],
        "eps": eps,
        "vectors": {
            "zero_columns": column_all_zero(matrix, eps),
            "descending_rows": row_descending(matrix, eps),
            "symmetric_rows": row_symmetric(matrix, eps),
        },
        "strategy": result.strategy,
        "matrix_class": result.matrix_class,
        "recommendations": list(result.recommendations),
        "applied_rules": list(result.applied_ids),
    }


def _bits(vector: Sequence[bool]) -> str:
    return " ".join("1" if x else "0" for x in vector)


def comments_text(calc: Dict[str, Any]) -> str:
    """Текст для поля «Комментарий» карточки заказа: результаты расчёта для менеджера."""
    n, m = calc["size"]
    vec = calc["vectors"]
    lines = [
        f"Матрица {n}×{m}, допуск eps = {calc['eps']:g}.",
        f"Столбцы, все элементы нулевые: {_bits(vec['zero_columns'])}",
        f"Строки упорядочены по убыванию: {_bits(vec['descending_rows'])}",
        f"Строки симметричны: {_bits(vec['symmetric_rows'])}",
        f"Стратегия обработки: {calc['strategy'] or 'не определена'}.",
    ]
    lines += [f"Рекомендация: {text}" for text in calc["recommendations"]]
    if calc["applied_rules"]:
        lines.append("Сработали правила: " + ", ".join(calc["applied_rules"]) + ".")
    return "\n".join(lines)


def price(calc: Dict[str, Any], cfg: Dict[str, Any]) -> float:
    """Стоимость расчёта: тариф за элемент матрицы, но не меньше минимальной цены."""
    n, m = calc["size"]
    return round(max(float(cfg["min_price"]), n * m * float(cfg["price_per_cell"])), 2)


def origin_id(order: Dict[str, Any]) -> str:
    """Внешний номер заявки; по нему CRM ищет уже созданную сделку."""
    return f"lab7-order-{order['id']}"


def deal_fields(order: Dict[str, Any], contact_id: int, calc: Dict[str, Any],
                cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Поля карточки сделки: заголовок, сумма, контакт, комментарий и расчёт в формате JSON."""
    n, m = calc["size"]
    return {
        "TITLE": f"Заявка №{order['id']}: логические векторы матрицы {n}×{m}",
        "OPPORTUNITY": price(calc, cfg),
        "CURRENCY_ID": cfg["currency"],
        "CONTACT_ID": contact_id,
        "ORIGIN_ID": origin_id(order),
        "SOURCE_ID": SOURCE_ID,
        "COMMENTS": comments_text(calc),
        "UF_CRM_RESULT": json.dumps(calc, ensure_ascii=False),
    }
