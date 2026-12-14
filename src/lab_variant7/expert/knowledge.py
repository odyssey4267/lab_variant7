"""База знаний во внешнем файле rules.json: загрузка, проверка, сохранение, добавление правил."""

from __future__ import annotations

import json
import string
from pathlib import Path
from typing import Any, Dict, List, Optional

from .facts import DERIVED_INFO, FACT_INFO

RULES_PATH = Path(__file__).with_name("rules.json")
OPS = ("==", "!=", "<", "<=", ">", ">=", "in", "exists", "missing")
KNOWN_FACTS = {**FACT_INFO, **DERIVED_INFO}
RULE_KEYS = {"id", "name", "formula", "priority", "if", "then"}
THEN_KEYS = {"set", "recommend"}
SCALARS = (str, int, float, bool)


class RuleError(ValueError):
    """Правило или файл правил составлены неверно."""


def validate_condition(cond: Any) -> None:
    """Проверить условие: структура, имена фактов и операции."""
    if not isinstance(cond, dict):
        raise RuleError("Условие должно быть объектом.")
    keys = set(cond)
    if keys in ({"all"}, {"any"}):
        items = cond["all" if "all" in cond else "any"]
        if not isinstance(items, list) or not items:
            raise RuleError("all/any: нужен непустой список условий.")
        for sub in items:
            validate_condition(sub)
    elif keys == {"not"}:
        validate_condition(cond["not"])
    elif "fact" in keys and keys <= {"fact", "op", "value"}:
        _validate_atom(cond)
    else:
        raise RuleError(f"Непонятное условие: {sorted(keys)}.")


def _validate_atom(cond: Dict[str, Any]) -> None:
    if cond["fact"] not in KNOWN_FACTS:
        raise RuleError(f"Неизвестный факт: {cond['fact']}.")
    op = cond.get("op")
    if op not in OPS:
        raise RuleError(f"Неизвестная операция: {op}.")
    has_value = "value" in cond
    if op in ("exists", "missing"):
        if has_value:
            raise RuleError(f"Операция {op} не принимает значение.")
        return
    if not has_value:
        raise RuleError(f"Для операции {op} нужно значение.")
    if op == "in" and not isinstance(cond["value"], list):
        raise RuleError("Для операции in значение — список.")


def _validate_then(then: Any) -> None:
    if not isinstance(then, dict) or not then or not set(then) <= THEN_KEYS:
        raise RuleError("then: нужны set и/или recommend.")
    if "set" in then and not isinstance(then["set"], dict):
        raise RuleError("then.set: нужен объект «факт: значение».")
    for key, value in then.get("set", {}).items():
        if key not in DERIVED_INFO:
            raise RuleError(f"then.set: можно выводить только {sorted(DERIVED_INFO)}, не {key}.")
        if not isinstance(value, SCALARS):
            raise RuleError("then.set: значение — строка, число или логическое значение.")
    text = then.get("recommend")
    if "recommend" in then and (not isinstance(text, str) or not text.strip()):
        raise RuleError("then.recommend: нужен непустой текст.")
    for _, field_name, _, _ in string.Formatter().parse(text or ""):
        if field_name and field_name not in KNOWN_FACTS:
            raise RuleError(f"В тексте рекомендации неизвестный факт {{{field_name}}}.")


def validate_rule(rule: Any) -> None:
    """Проверить одно правило целиком. Ошибка — RuleError с понятным текстом."""
    if not isinstance(rule, dict):
        raise RuleError("Правило должно быть объектом.")
    extra = set(rule) - RULE_KEYS
    if extra:
        raise RuleError(f"Лишние поля правила: {sorted(extra)}.")
    for key in ("id", "name"):
        if not isinstance(rule.get(key), str) or not rule[key].strip():
            raise RuleError(f"Поле {key}: нужна непустая строка.")
    priority = rule.get("priority", 0)
    if isinstance(priority, bool) or not isinstance(priority, int):
        raise RuleError("Поле priority: целое число.")
    if "formula" in rule and not isinstance(rule["formula"], str):
        raise RuleError("Поле formula: строка.")
    if "if" not in rule or "then" not in rule:
        raise RuleError("У правила должны быть поля if и then.")
    validate_condition(rule["if"])
    _validate_then(rule["then"])


def validate_rules(rules: Any) -> None:
    """Проверить весь список правил (в том числе уникальность id)."""
    if not isinstance(rules, list) or not rules:
        raise RuleError("База правил должна быть непустым списком.")
    seen = set()
    for rule in rules:
        validate_rule(rule)
        if rule["id"] in seen:
            raise RuleError(f"Повторяющийся id правила: {rule['id']}.")
        seen.add(rule["id"])


def load_rules(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Прочитать правила из JSON-файла (по умолчанию rules.json рядом с модулем)."""
    path = Path(path) if path else RULES_PATH
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RuleError(f"Файл правил не найден: {path}.") from None
    except json.JSONDecodeError as err:
        raise RuleError(f"Файл {path.name} не является корректным JSON: {err}.") from err
    rules = data.get("rules") if isinstance(data, dict) else None
    validate_rules(rules)
    return rules


def save_rules(rules: List[Dict[str, Any]], path: Optional[Path] = None) -> None:
    """Проверить и записать правила в JSON-файл."""
    validate_rules(rules)
    path = Path(path) if path else RULES_PATH
    text = json.dumps({"version": 1, "rules": rules}, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8")


def next_id(rules: List[Dict[str, Any]]) -> str:
    """Свободный идентификатор вида R<номер>."""
    numbers = [int(r["id"][1:]) for r in rules if r["id"][:1] == "R" and r["id"][1:].isdigit()]
    return f"R{max(numbers, default=0) + 1}"


def add_rule(rules: List[Dict[str, Any]], rule: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Вернуть новый список правил с добавленным правилом (проверка и уникальность id)."""
    validate_rule(rule)
    if any(r["id"] == rule["id"] for r in rules):
        raise RuleError(f"Правило с id {rule['id']} уже есть в базе.")
    return rules + [rule]


def parse_value(text: str) -> Any:
    """Разобрать значение, введённое в меню: да/нет, число или строка."""
    raw = text.strip()
    low = raw.lower()
    if low in ("true", "да", "истина"):
        return True
    if low in ("false", "нет", "ложь"):
        return False
    for kind in (int, float):
        try:
            return kind(raw.replace(",", "."))
        except ValueError:
            continue
    return raw.strip("\"'")


def build_rule(
    rule_id: str, name: str, conditions: List[Dict[str, Any]], recommend: str = "",
    strategy: str = "", priority: int = 20, formula: str = "",
) -> Dict[str, Any]:
    """Собрать правило из ответов диалога «Добавить правило» (условия соединяются по И)."""
    if not conditions:
        raise RuleError("Нужно хотя бы одно условие.")
    cond: Dict[str, Any] = conditions[0] if len(conditions) == 1 else {"all": conditions}
    then: Dict[str, Any] = {}
    if strategy:
        then["set"] = {"strategy": strategy}
    if recommend:
        then["recommend"] = recommend
    rule: Dict[str, Any] = {"id": rule_id, "name": name, "priority": priority, "if": cond,
                            "then": then}
    if formula:
        rule["formula"] = formula
    return rule
