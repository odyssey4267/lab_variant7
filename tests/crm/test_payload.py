"""Тесты формирования расчёта и полей сделки."""

import json

from lab_variant7.crm.payload import (
    build_calculation, comments_text, deal_fields, origin_id, price,
)
from lab_variant7.expert import DEFAULT_RULES
from tests.crm.helpers import CFG

M = [[3, 2, 0], [0, 5, 0]]


def calc_of(matrix=M):
    return build_calculation(matrix, DEFAULT_RULES)


def test_calculation_contains_three_vectors_of_variant_7():
    vec = calc_of()["vectors"]
    assert vec["zero_columns"] == [False, False, True]
    assert len(vec["descending_rows"]) == 2 and len(vec["symmetric_rows"]) == 2


def test_calculation_contains_expert_conclusion():
    calc = calc_of()
    assert calc["size"] == [2, 3]
    assert calc["strategy"] == "разреженная обработка (без нулевых столбцов)"
    assert calc["applied_rules"][:2] == ["R3", "R12"]


def test_zero_matrix_is_skipped_by_strategy():
    assert calc_of([[0, 0], [0, 0]])["strategy"] == "пропустить обработку"


def test_comments_text_is_readable_for_manager():
    text = comments_text(calc_of())
    assert "Матрица 2×3" in text and "0 0 1" in text
    assert "Стратегия обработки: разреженная" in text and "Сработали правила: R3" in text


def test_price_has_minimum_and_grows_with_size():
    assert price({"size": [2, 3]}, CFG) == 100.0          # 6 × 2 ₽ < минимума
    assert price({"size": [10, 10]}, CFG) == 200.0        # 100 × 2 ₽


def test_deal_fields():
    fields = deal_fields({"id": 105}, 7, calc_of(), CFG)
    assert fields["TITLE"] == "Заявка №105: логические векторы матрицы 2×3"
    assert fields["CONTACT_ID"] == 7 and fields["CURRENCY_ID"] == "RUB"
    assert fields["ORIGIN_ID"] == origin_id({"id": 105}) == "lab7-order-105"
    assert json.loads(fields["UF_CRM_RESULT"])["size"] == [2, 3]
