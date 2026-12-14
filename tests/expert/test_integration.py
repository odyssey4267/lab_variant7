"""Тесты интеграции с проектом: матрицы из БД (ЛР №5) — через подставной репозиторий."""

import pytest

from lab_variant7.expert import DEFAULT_RULES
from lab_variant7.expert.integration import (
    analyze, analyze_stored, eps_from_settings, list_db_matrices, matrix_from_db,
)


class Record:
    def __init__(self, record_id, name, data):
        self.id, self.name, self.data = record_id, name, data
        self.n_rows, self.n_cols = len(data), len(data[0])


class FakeRepo:
    """Имитирует модуль db.repository из ЛР №5."""

    def __init__(self, records, settings=None):
        self.records = {r.id: r for r in records}
        self.settings = {"eps": "1e-9"} if settings is None else settings

    def list_matrices(self, session, limit=50):
        return list(self.records.values())[:limit], len(self.records)

    def get_matrix(self, session, matrix_id):
        if matrix_id not in self.records:
            raise LookupError(f"Матрица {matrix_id} не найдена.")
        return self.records[matrix_id]

    def matrix_data(self, record):
        return record.data

    def get_settings(self, session):
        return self.settings


@pytest.fixture
def repo():
    return FakeRepo([Record(1, "example1", [[3, 2, 0], [0, 5, 0]]),
                     Record(2, "zeros", [[0, 0], [0, 0]])])


def test_list_db_matrices(repo):
    assert list_db_matrices(repo, None) == [(1, "example1", 2, 3), (2, "zeros", 2, 2)]


def test_list_respects_limit(repo):
    assert len(list_db_matrices(repo, None, limit=1)) == 1


def test_matrix_from_db(repo):
    assert matrix_from_db(repo, None, 1) == ("example1", [[3, 2, 0], [0, 5, 0]])


def test_missing_matrix_raises_lookup_error(repo):
    with pytest.raises(LookupError):
        matrix_from_db(repo, None, 99)


def test_analyze_stored_uses_real_record(repo):
    name, result = analyze_stored(repo, None, 1, DEFAULT_RULES)
    assert name == "example1"
    assert result.applied_ids == ["R3", "R12", "R6"]


def test_analyze_stored_zero_matrix(repo):
    _, result = analyze_stored(repo, None, 2, DEFAULT_RULES)
    assert result.strategy == "пропустить обработку"


def test_eps_comes_from_user_settings():
    repo = FakeRepo([Record(1, "tiny", [[0.001, 1.0], [0.0, 2.0]])], {"eps": "0.01"})
    assert eps_from_settings(repo, None) == 0.01
    _, result = analyze_stored(repo, None, 1, DEFAULT_RULES)
    assert result.facts["zero_cols"] == 1  # столбец [0.001, 0.0] считается нулевым при eps = 0.01


def test_explicit_eps_overrides_settings():
    repo = FakeRepo([Record(1, "tiny", [[0.001, 1.0], [0.0, 2.0]])], {"eps": "0.01"})
    _, result = analyze_stored(repo, None, 1, DEFAULT_RULES, eps=1e-9)
    assert result.facts["zero_cols"] == 0


@pytest.mark.parametrize("settings", [{}, {"eps": "abc"}, {"eps": None}])
def test_bad_settings_fall_back_to_default_eps(settings):
    assert eps_from_settings(FakeRepo([], settings), None) == 1e-9


def test_analyze_plain_matrix():
    assert analyze([[9, 4, 2], [7, 5, 1]], DEFAULT_RULES).strategy == "полная обработка"
