"""Интеграция экспертной системы с проектом: матрицы из базы данных (ЛР №5) и из файлов.

Функции принимают модуль репозитория (repo) и сессию БД аргументами, поэтому экспертная система
не зависит от SQLAlchemy при импорте и легко тестируется с подставным репозиторием.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..logic import EPS
from .engine import Result, run
from .facts import extract_facts


def analyze(matrix: Sequence[Sequence[float]], rules: List[Dict[str, Any]],
            eps: float = EPS) -> Result:
    """Построить факты по матрице и выполнить вывод по правилам."""
    return run(rules, extract_facts(matrix, eps))


def open_db() -> Tuple[Any, Any]:
    """Открыть базу данных ЛР №5 (адрес — переменная DATABASE_URL). Возвращает (repo, session)."""
    from ..db import repository as repo
    from ..db.session import make_engine, make_session_factory
    return repo, make_session_factory(make_engine())()


def eps_from_settings(repo: Any, session: Any) -> float:
    """Значение eps из настроек пользователя (ЛР №5); при ошибке — значение по умолчанию."""
    try:
        return float(repo.get_settings(session)["eps"])
    except (KeyError, TypeError, ValueError):
        return EPS


def list_db_matrices(repo: Any, session: Any, limit: int = 50) -> List[Tuple[int, str, int, int]]:
    """Список матриц из БД: (id, имя, строк, столбцов)."""
    items, _total = repo.list_matrices(session, limit=limit)
    return [(r.id, r.name, r.n_rows, r.n_cols) for r in items]


def matrix_from_db(repo: Any, session: Any, matrix_id: int) -> Tuple[str, List[List[float]]]:
    """Прочитать матрицу из БД: (имя, данные). Нет такой записи — LookupError."""
    record = repo.get_matrix(session, matrix_id)
    return record.name, repo.matrix_data(record)


def analyze_stored(repo: Any, session: Any, matrix_id: int,
                   rules: List[Dict[str, Any]], eps: Optional[float] = None) -> Tuple[str, Result]:
    """Прочитать матрицу из БД и получить рекомендации; eps берётся из настроек, если не задан."""
    name, matrix = matrix_from_db(repo, session, matrix_id)
    if eps is None:
        eps = eps_from_settings(repo, session)
    return name, analyze(matrix, rules, eps)
