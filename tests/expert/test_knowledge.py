"""Тесты внешней базы знаний rules.json: загрузка, проверка, добавление правил."""

import json
from pathlib import Path

import pytest

from lab_variant7.expert import DEFAULT_RULES, extract_facts, run
from lab_variant7.expert import knowledge
from lab_variant7.expert.knowledge import (
    RuleError, add_rule, build_rule, load_rules, next_id, parse_value, save_rules,
    validate_condition, validate_rule,
)
from lab_variant7.expert.rules import get_rules


def good_rule(rule_id="R99"):
    return {"id": rule_id, "name": "Тест", "priority": 5,
            "if": {"fact": "size", "op": ">", "value": 3},
            "then": {"recommend": "Элементов: {size}"}}


# ----------------------------------------------------------------- rules.json
def test_rules_json_exists_and_is_valid():
    rules = load_rules()
    assert len(rules) >= 8 and all("if" in r and "then" in r for r in rules)


def test_rules_json_matches_default_rules():
    assert load_rules() == DEFAULT_RULES  # после python tools/export_rules.py файлы совпадают


def test_get_rules_reads_json(tmp_path, monkeypatch):
    path = tmp_path / "rules.json"
    save_rules([good_rule("R1")], path)
    monkeypatch.setattr(knowledge, "RULES_PATH", path)
    assert [r["id"] for r in get_rules()] == ["R1"]


def test_get_rules_falls_back_to_default(tmp_path, monkeypatch):
    monkeypatch.setattr(knowledge, "RULES_PATH", tmp_path / "missing.json")
    assert get_rules() == DEFAULT_RULES


# ----------------------------------------------------------------- загрузка и сохранение
def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "r.json"
    save_rules(DEFAULT_RULES, path)
    assert load_rules(path) == DEFAULT_RULES
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 1


def test_file_is_written_in_readable_utf8(tmp_path):
    path = tmp_path / "r.json"
    save_rules([good_rule()], path)
    assert "Элементов" in path.read_text(encoding="utf-8")


def test_load_missing_file(tmp_path):
    with pytest.raises(RuleError, match="не найден"):
        load_rules(tmp_path / "none.json")


def test_load_broken_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{ не json", encoding="utf-8")
    with pytest.raises(RuleError, match="JSON"):
        load_rules(path)


@pytest.mark.parametrize("content", ['[]', '{"rules": []}', '{"rules": 5}', '{"x": 1}'])
def test_load_wrong_structure(tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(RuleError):
        load_rules(path)


def test_save_refuses_invalid_rules(tmp_path):
    with pytest.raises(RuleError):
        save_rules([{"id": "X"}], tmp_path / "r.json")
    assert not (tmp_path / "r.json").exists()


# ----------------------------------------------------------------- проверка правил
@pytest.mark.parametrize("change,message", [
    ({"id": ""}, "id"), ({"name": 5}, "name"), ({"priority": "high"}, "priority"),
    ({"priority": True}, "priority"), ({"formula": 5}, "formula"), ({"extra": 1}, "Лишние"),
    ({"if": {"fact": "unknown", "op": "==", "value": 1}}, "Неизвестный факт"),
    ({"if": {"fact": "size", "op": "~", "value": 1}}, "операция"),
    ({"if": {"fact": "size", "op": ">"}}, "значение"),
    ({"if": {"fact": "size", "op": "missing", "value": 1}}, "не принимает"),
    ({"if": {"fact": "size", "op": "in", "value": 5}}, "список"),
    ({"if": {"all": []}}, "непустой"), ({"if": "text"}, "объект"), ({"if": {"zzz": 1}}, "Непонятное"),  # noqa: E501
    ({"then": {}}, "then"), ({"then": {"other": 1}}, "then"),
    ({"then": {"set": {"size": 1}}}, "выводить"), ({"then": {"set": {"strategy": [1]}}}, "значение"),  # noqa: E501
    ({"then": {"set": 5}}, "объект"), ({"then": {"recommend": "  "}}, "текст"),
    ({"then": {"recommend": "Факт {nonexistent}"}}, "неизвестный факт"),
])
def test_invalid_rules_are_rejected(change, message):
    rule = {**good_rule(), **change}
    with pytest.raises(RuleError, match=message):
        validate_rule(rule)


def test_rule_must_be_object_and_have_if_then():
    with pytest.raises(RuleError):
        validate_rule("правило")
    with pytest.raises(RuleError, match="if и then"):
        validate_rule({"id": "R1", "name": "x"})


def test_nested_condition_is_checked():
    cond = {"all": [{"fact": "size", "op": ">", "value": 1}, {"not": {"fact": "bad", "op": "exists"}}]}  # noqa: E501
    with pytest.raises(RuleError, match="Неизвестный факт"):
        validate_condition(cond)


def test_duplicate_ids_in_file(tmp_path):
    with pytest.raises(RuleError, match="Повторяющийся"):
        save_rules([good_rule("R1"), good_rule("R1")], tmp_path / "r.json")


# ----------------------------------------------------------------- добавление
def test_next_id():
    assert next_id([]) == "R1"
    assert next_id([{"id": "R2"}, {"id": "R10"}, {"id": "X"}]) == "R11"


def test_add_rule_returns_new_list_without_changing_old():
    rules = [good_rule("R1")]
    new = add_rule(rules, good_rule("R2"))
    assert [r["id"] for r in new] == ["R1", "R2"] and len(rules) == 1


def test_add_rule_rejects_duplicate_id():
    with pytest.raises(RuleError, match="уже есть"):
        add_rule([good_rule("R1")], good_rule("R1"))


def test_new_rule_changes_behaviour_without_code_change():
    rules = add_rule(DEFAULT_RULES, build_rule(
        "R14", "Матрица 3×3", [{"fact": "n", "op": "==", "value": 3},
                               {"fact": "m", "op": "==", "value": 3}],
        recommend="Размер {n}×{m}: подходит расчёт определителя.",
        strategy="расчёт определителя", priority=95))
    result = run(rules, extract_facts([[9, 4, 2], [7, 5, 1], [8, 3, 6]]))
    assert result.strategy == "расчёт определителя"
    assert "Размер 3×3: подходит расчёт определителя." in result.recommendations


def test_build_rule_single_condition_is_not_wrapped():
    rule = build_rule("R1", "x", [{"fact": "size", "op": ">", "value": 1}], recommend="r")
    assert rule["if"]["fact"] == "size" and "formula" not in rule


def test_build_rule_with_formula_and_two_conditions():
    rule = build_rule("R1", "x", [{"fact": "n", "op": ">", "value": 1},
                                  {"fact": "m", "op": ">", "value": 1}], strategy="s", formula="F")
    assert "all" in rule["if"] and rule["formula"] == "F" and rule["then"] == {"set": {"strategy": "s"}}  # noqa: E501


def test_build_rule_needs_condition_and_result():
    with pytest.raises(RuleError):
        build_rule("R1", "x", [])
    with pytest.raises(RuleError):
        validate_rule(build_rule("R1", "x", [{"fact": "n", "op": ">", "value": 1}]))


@pytest.mark.parametrize("text,expected", [
    ("да", True), ("Нет", False), ("true", True), ("5", 5), ("2,5", 2.5), ("текст", "текст"),
    ('"кавычки"', "кавычки"),
])
def test_parse_value(text, expected):
    assert parse_value(text) == expected


def test_project_rules_file_is_inside_package():
    assert Path(knowledge.RULES_PATH).name == "rules.json"
