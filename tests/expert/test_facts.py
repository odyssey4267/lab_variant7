"""Тесты рабочей памяти: факты о матрице (предикаты и кванторы)."""

import pytest

from lab_variant7.expert.facts import DERIVED_INFO, FACT_INFO, extract_facts


def test_facts_of_sample_matrix():
    facts = extract_facts([[3, 2, 0], [0, 5, 0]])
    assert (facts["n"], facts["m"], facts["size"]) == (2, 3, 6)
    assert facts["zero_cols"] == 1 and facts["has_zero_col"] is True
    assert facts["sym_rows"] == 1 and facts["has_sym_row"] is True and facts["all_rows_sym"] is False  # noqa: E501
    assert facts["all_zero"] is False and facts["constant"] is False
    assert facts["square"] is False and facts["is_vector"] is False


def test_every_documented_fact_is_produced():
    assert set(extract_facts([[1, 2], [3, 4]])) == set(FACT_INFO)


def test_derived_names_do_not_clash_with_facts():
    assert not set(FACT_INFO) & set(DERIVED_INFO)


def test_zero_matrix():
    facts = extract_facts([[0, 0], [0, 0]])
    assert facts["all_zero"] and facts["constant"] and facts["zero_cols"] == 2


def test_constant_nonzero_matrix():
    facts = extract_facts([[2, 2], [2, 2]])
    assert facts["constant"] is True and facts["all_zero"] is False and facts["zero_cols"] == 0


@pytest.mark.parametrize("data,expected", [([[1, 2, 3]], True), ([[1], [2]], True),
                                           ([[1, 2], [3, 4]], False)])
def test_is_vector(data, expected):
    assert extract_facts(data)["is_vector"] is expected


def test_square():
    assert extract_facts([[1, 2], [3, 4]])["square"] is True


def test_negative_values():
    assert extract_facts([[1, -2]])["has_negative"] is True
    assert extract_facts([[1, 2]])["has_negative"] is False


@pytest.mark.parametrize("value,expected", [(1e-7, True), (5e-7, True), (1e-6, False), (0.5, False),
                                            (0.0, False)])
def test_tiny_values(value, expected):
    assert extract_facts([[value, 5.0]])["has_tiny"] is expected


def test_eps_makes_small_value_zero():
    facts = extract_facts([[1e-7, 0.0]], eps=1e-6)
    assert facts["all_zero"] is True and facts["zero_cols"] == 2


def test_strictly_decreasing_rows():
    facts = extract_facts([[9, 4, 2], [7, 5, 1]])
    assert facts["all_rows_desc"] is True and facts["desc_rows"] == 2


def test_increasing_row_is_not_descending():
    facts = extract_facts([[1, 2, 3], [9, 4, 2]])
    assert facts["all_rows_desc"] is False and facts["desc_rows"] == 1


def test_palindrome_rows():
    facts = extract_facts([[1, 2, 1], [4, 5, 4]])
    assert facts["all_rows_sym"] is True and facts["sym_rows"] == 2


@pytest.mark.parametrize("data", [[], [[]], [[1], [1, 2]]])
def test_invalid_matrix_raises_value_error(data):
    with pytest.raises(ValueError):
        extract_facts(data)
