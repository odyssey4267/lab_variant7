"""Тесты консольной программы: меню, ввод из файла, база данных, добавление правила."""

import pytest

import expert_system
from lab_variant7.expert import DEFAULT_RULES, knowledge
from lab_variant7.expert.knowledge import load_rules, save_rules
from tests.expert.test_integration import FakeRepo, Record


def feed(monkeypatch, *answers):
    items = iter(answers)

    def fake_input(prompt=""):
        try:
            return next(items)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake_input)


@pytest.fixture
def rules_file(tmp_path, monkeypatch):
    path = tmp_path / "rules.json"
    save_rules(DEFAULT_RULES, path)
    monkeypatch.setattr(knowledge, "RULES_PATH", path)
    return path


@pytest.fixture
def matrix_file(tmp_path):
    path = tmp_path / "m.txt"
    path.write_text("2 3\n3 2 0\n0 5 0\n", encoding="utf-8")
    return path


# ----------------------------------------------------------------- запуск с файлом
def test_file_argument_prints_report(rules_file, matrix_file, capsys):
    assert expert_system.main([str(matrix_file)]) == 0
    out = capsys.readouterr().out
    for part in ("Рабочая память", "Нулевых столбцов: 1 из 3", "Стратегия обработки: разреженная",
                 "Объяснение вывода", "R3", "R12", "R6"):
        assert part in out


def test_missing_file_gives_error_code(rules_file, capsys):
    assert expert_system.main(["no_such_file.txt"]) == 1
    assert "Ошибка" in capsys.readouterr().err


def test_broken_rules_file_gives_error_code(tmp_path, monkeypatch, matrix_file, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("не json", encoding="utf-8")
    monkeypatch.setattr(knowledge, "RULES_PATH", bad)
    assert expert_system.main([str(matrix_file)]) == 1
    assert "базе правил" in capsys.readouterr().err


# ----------------------------------------------------------------- меню
def test_menu_exit(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "0")
    assert expert_system.main([]) == 0
    assert "Экспертная система" in capsys.readouterr().out


def test_menu_ends_on_eof(rules_file, monkeypatch):
    feed(monkeypatch)
    assert expert_system.main([]) == 0


def test_menu_unknown_item(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "9", "0")
    expert_system.main([])
    assert "Нет такого пункта" in capsys.readouterr().out


def test_menu_console_matrix(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "1", "2 2", "0 0", "0 0", "0")
    expert_system.main([])
    assert "пропустить обработку" in capsys.readouterr().out


def test_menu_file_matrix(rules_file, matrix_file, monkeypatch, capsys):
    feed(monkeypatch, "2", str(matrix_file), "0")
    expert_system.main([])
    assert "R3" in capsys.readouterr().out


def test_menu_survives_bad_file(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "2", "nope.txt", "0")
    assert expert_system.main([]) == 0
    assert "Ошибка" in capsys.readouterr().out


def test_menu_show_rules(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "4", "0")
    expert_system.main([])
    out = capsys.readouterr().out
    assert "База правил (13)" in out and "Нулевая матрица" in out


# ----------------------------------------------------------------- база данных
class FakeSession:
    closed = False

    def close(self):
        self.closed = True


def test_menu_database_matrix(rules_file, monkeypatch, capsys):
    session = FakeSession()
    repo = FakeRepo([Record(1, "example1", [[3, 2, 0], [0, 5, 0]])], {"eps": "1e-9"})
    monkeypatch.setattr(expert_system, "open_db", lambda: (repo, session))
    feed(monkeypatch, "3", "1", "0")
    expert_system.main([])
    out = capsys.readouterr().out
    assert "[1] example1 (2x3)" in out and "из базы данных" in out and "R3" in out
    assert session.closed


def test_menu_database_missing_id(rules_file, monkeypatch, capsys):
    repo = FakeRepo([Record(1, "a", [[1, 2], [3, 4]])])
    monkeypatch.setattr(expert_system, "open_db", lambda: (repo, FakeSession()))
    feed(monkeypatch, "3", "42", "0")
    expert_system.main([])
    assert "не найдена" in capsys.readouterr().out


def test_menu_database_empty(rules_file, monkeypatch, capsys):
    monkeypatch.setattr(expert_system, "open_db", lambda: (FakeRepo([]), FakeSession()))
    feed(monkeypatch, "3", "0")
    expert_system.main([])
    assert "В базе нет матриц" in capsys.readouterr().out


def test_menu_database_unavailable(rules_file, monkeypatch, capsys):
    def broken():
        raise ImportError("нет SQLAlchemy")

    monkeypatch.setattr(expert_system, "open_db", broken)
    feed(monkeypatch, "3", "0")
    assert expert_system.main([]) == 0
    assert "База данных недоступна" in capsys.readouterr().out


# ----------------------------------------------------------------- добавление правила
ADD_DIALOG = ["5", "", "Матрица 3×3", "n", "==", "3", "д", "m", "==", "3", "н",
              "расчёт определителя", "Размер {n}×{m}: подходит определитель.", "95"]


def test_add_rule_through_menu_saves_to_json(rules_file, monkeypatch, capsys):
    feed(monkeypatch, *ADD_DIALOG, "4", "0")
    expert_system.main([])
    out = capsys.readouterr().out
    assert "Правило R14 добавлено" in out and "Матрица 3×3" in out
    saved = load_rules(rules_file)
    assert len(saved) == 14 and saved[-1]["id"] == "R14" and saved[-1]["priority"] == 95


def test_added_rule_works_in_same_session(rules_file, monkeypatch, tmp_path, capsys):
    square = tmp_path / "sq.txt"
    square.write_text("3 3\n9 4 2\n7 5 1\n8 3 6\n", encoding="utf-8")
    feed(monkeypatch, *ADD_DIALOG, "2", str(square), "0")
    expert_system.main([])
    out = capsys.readouterr().out
    assert "Стратегия обработки: расчёт определителя" in out and "Размер 3×3" in out


def test_added_rule_survives_restart(rules_file, monkeypatch, matrix_file, capsys):
    feed(monkeypatch, *ADD_DIALOG, "0")
    expert_system.main([])
    capsys.readouterr()
    assert expert_system.main([str(matrix_file)]) == 0  # новый запуск читает rules.json заново
    assert len(load_rules(rules_file)) == 14


def test_add_rule_with_unknown_fact_is_rejected(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "5", "", "Плохое", "weight", "==", "3", "н", "s", "", "", "0")
    expert_system.main([])
    assert "Правило не добавлено" in capsys.readouterr().out
    assert len(load_rules(rules_file)) == 13


def test_add_rule_with_duplicate_id_is_rejected(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "5", "R1", "Дубль", "n", ">", "1", "н", "s", "", "", "0")
    expert_system.main([])
    assert "уже есть" in capsys.readouterr().out and len(load_rules(rules_file)) == 13


def test_add_rule_with_bad_priority_is_rejected(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "5", "", "Плохой приоритет", "n", ">", "1", "н", "s", "", "abc", "0")
    expert_system.main([])
    assert "Правило не добавлено" in capsys.readouterr().out


def test_add_rule_with_exists_operation(rules_file, monkeypatch, capsys):
    feed(monkeypatch, "5", "", "Без значения", "strategy", "missing", "н", "", "Стратегия не выбрана", "",  # noqa: E501
         "0")
    expert_system.main([])
    assert "добавлено" in capsys.readouterr().out
