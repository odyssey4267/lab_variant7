"""Тесты базы правил: каждое правило срабатывает на своём примере и не срабатывает на чужом."""

import pytest

from lab_variant7.expert import DEFAULT_RULES, extract_facts, run
from lab_variant7.expert.knowledge import validate_rules


def applied(data):
    return run(DEFAULT_RULES, extract_facts(data)).applied_ids


def facts_run(**facts):
    return run(DEFAULT_RULES, facts)


def test_rule_base_is_valid_and_has_unique_ids():
    validate_rules(DEFAULT_RULES)
    assert len(DEFAULT_RULES) >= 8


# ----------------------------------------------------------------- контрольные примеры (5+)
def test_scenario_sample_matrix_is_sparse():
    result = run(DEFAULT_RULES, extract_facts([[3, 2, 0], [0, 5, 0]]))
    assert result.applied_ids == ["R3", "R12", "R6"]
    assert result.strategy == "разреженная обработка (без нулевых столбцов)"
    assert result.recommendations[0] == "Нулевых столбцов: 1 из 3 — исключите их из дальнейших вычислений."  # noqa: E501


def test_scenario_zero_matrix_is_skipped():
    result = run(DEFAULT_RULES, extract_facts([[0, 0], [0, 0]]))
    assert result.matrix_class == "нулевая" and result.strategy == "пропустить обработку"
    assert result.applied_ids[:2] == ["R1", "R10"]


def test_scenario_constant_matrix_is_simplified():
    result = run(DEFAULT_RULES, extract_facts([[2, 2], [2, 2]]))
    assert result.matrix_class == "постоянная"
    assert result.strategy == "упрощённая обработка (одна строка)"


def test_scenario_vector():
    result = run(DEFAULT_RULES, extract_facts([[5, 3, 1]]))
    assert result.matrix_class == "вектор" and "R8" in result.applied_ids
    assert result.strategy == "полная обработка"


def test_scenario_ordinary_matrix_gets_full_processing():
    result = run(DEFAULT_RULES, extract_facts([[9, 4, 2], [7, 5, 1]]))
    assert result.strategy == "полная обработка" and result.applied_ids[-1] == "R13"


def test_scenario_tiny_values_warn_about_eps():
    result = run(DEFAULT_RULES, extract_facts([[1e-7, 5], [3, 2]]))
    assert "R7" in result.applied_ids
    assert any("eps" in text for text in result.recommendations)


def test_scenario_palindromes():
    assert "R4" in applied([[1, 2, 1], [4, 4, 4]])


# ----------------------------------------------------------------- правила по отдельности
def test_r3_not_for_zero_matrix():
    assert "R3" not in applied([[0, 0], [0, 0]])


def test_r5_all_rows_descending():
    assert "R5" in applied([[9, 4, 2], [7, 5, 1]])
    assert "R5" not in applied([[1, 2, 3], [9, 4, 2]])


def test_r6_only_part_of_rows_symmetric():
    ids = applied([[1, 2, 1], [4, 5, 6]])
    assert "R6" in ids and "R4" not in ids


def test_r7_threshold():
    assert "R7" not in applied([[1e-6, 5], [3, 2]])


def test_r8_does_not_override_zero_class():
    result = run(DEFAULT_RULES, extract_facts([[0, 0, 0]]))
    assert result.matrix_class == "нулевая" and "R8" not in result.applied_ids


def test_r9_large_matrix_goes_to_database():
    result = facts_run(size=20000, n=100, m=200)
    assert result.strategy == "обработка через БД и REST API"
    assert "R9" in result.applied_ids and "20000" in result.recommendations[0]


def test_r9_boundary_10000_is_not_large():
    assert "R9" not in facts_run(size=10000).applied_ids
    assert "R9" in facts_run(size=10001).applied_ids


def test_zero_large_matrix_is_skipped_not_sent_to_database():
    result = facts_run(size=20000, all_zero=True)
    assert result.strategy == "пропустить обработку"


def test_sparse_chain_sets_derived_fact():
    result = facts_run(has_zero_col=True, all_zero=False, zero_cols=2, m=5)
    assert result.facts["sparse"] is True and result.applied_ids[:2] == ["R3", "R12"]


def test_strategy_is_always_chosen():
    for data in ([[1]], [[0]], [[1, 2], [3, 4]], [[1, 0], [2, 0]]):
        assert run(DEFAULT_RULES, extract_facts(data)).strategy


@pytest.mark.parametrize("data", [[[1, 2], [3, 4]], [[5, 0, 5]], [[0, 0, 0], [1, 2, 3]]])
def test_every_step_has_explanation(data):
    result = run(DEFAULT_RULES, extract_facts(data))
    assert all(step.because and step.formula for step in result.steps)
