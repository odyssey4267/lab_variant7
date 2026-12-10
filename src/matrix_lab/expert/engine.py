"""Механизм прямого логического вывода (forward chaining).

Правило — словарь:
    {"id": "R3", "name": "...", "formula": "...", "priority": 70,
     "if": <условие>, "then": {"set": {...}, "recommend": "текст"}}

Условие — формула логики высказываний над фактами:
    {"fact": "size", "op": ">", "value": 10000}      # атомарное высказывание
    {"all": [...]}  — И (∧),   {"any": [...]}  — ИЛИ (∨),   {"not": ...}  — НЕ (¬)
Операции сравнения: ==, !=, <, <=, >, >=, in, exists, missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

Rule = Dict[str, Any]
Condition = Dict[str, Any]

MAX_STEPS = 200


def _compare(op: str, left: Any, right: Any) -> bool:
    if op == "==":
        return left == right
    if op == "!=":
        return left != right
    if op == "in":
        return left in right
    try:
        if op == "<":
            return left < right
        if op == "<=":
            return left <= right
        if op == ">":
            return left > right
        if op == ">=":
            return left >= right
    except TypeError:
        return False  # несравнимые типы: высказывание ложно
    raise ValueError(f"Неизвестная операция: {op}")


def evaluate(cond: Condition, facts: Dict[str, Any]) -> bool:
    """Вычислить условие правила на текущей рабочей памяти."""
    if "all" in cond:
        return all(evaluate(c, facts) for c in cond["all"])
    if "any" in cond:
        return any(evaluate(c, facts) for c in cond["any"])
    if "not" in cond:
        return not evaluate(cond["not"], facts)
    name, op = cond["fact"], cond["op"]
    if op == "exists":
        return name in facts
    if op == "missing":
        return name not in facts
    if name not in facts:
        return False  # факт неизвестен — высказывание не выполняется
    return _compare(op, facts[name], cond["value"])


def referenced_facts(cond: Condition) -> List[str]:
    """Имена фактов, на которые ссылается условие (по порядку, без повторов)."""
    found: List[str] = []
    for key in ("all", "any"):
        for sub in cond.get(key, []):
            found.extend(referenced_facts(sub))
    if "not" in cond:
        found.extend(referenced_facts(cond["not"]))
    if "fact" in cond:
        found.append(cond["fact"])
    return list(dict.fromkeys(found))


class _Safe(dict):
    """Подстановка в текст рекомендации: неизвестное имя остаётся как {имя}."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render(text: str, facts: Dict[str, Any]) -> str:
    """Подставить значения фактов в шаблон рекомендации."""
    return text.format_map(_Safe(facts))


@dataclass
class Step:
    """Один шаг вывода: какое правило сработало и почему."""

    rule_id: str
    name: str
    formula: str
    because: Dict[str, Any]
    sets: Dict[str, Any]
    recommendation: Optional[str]


@dataclass
class Result:
    """Результат работы системы."""

    facts: Dict[str, Any]
    steps: List[Step] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    @property
    def strategy(self) -> Optional[str]:
        return self.facts.get("strategy")

    @property
    def matrix_class(self) -> Optional[str]:
        return self.facts.get("matrix_class")

    @property
    def applied_rules(self) -> List[str]:
        return [f"{s.rule_id} {s.name}" for s in self.steps]

    @property
    def applied_ids(self) -> List[str]:
        return [s.rule_id for s in self.steps]


def run(rules: List[Rule], facts: Dict[str, Any], max_steps: int = MAX_STEPS) -> Result:
    """Прямой вывод: повторять «найти применимые правила → выбрать → сработать».

    Разрешение конфликтов: из применимых правил берётся с наибольшим priority (при равенстве —
    первое в списке). Каждое правило срабатывает не более одного раза (рефракция), поэтому
    вывод всегда завершается.
    """
    memory = dict(facts)
    result = Result(facts=memory)
    fired = set()
    while len(result.steps) < max_steps:
        candidates = [r for r in rules if r["id"] not in fired and evaluate(r["if"], memory)]
        if not candidates:
            break
        rule = max(candidates, key=lambda r: r.get("priority", 0))
        fired.add(rule["id"])
        because = {name: memory.get(name) for name in referenced_facts(rule["if"])}
        then = rule["then"]
        sets = dict(then.get("set", {}))
        memory.update(sets)
        text = render(then["recommend"], memory) if "recommend" in then else None
        if text is not None:
            result.recommendations.append(text)
        result.steps.append(Step(rule["id"], rule["name"], rule.get("formula", ""),
                                 because, sets, text))
    return result


def _show(value: Any) -> str:
    return "не определён" if value is None else str(value)


def format_explanation(result: Result) -> str:
    """Подсистема объяснений: цепочка сработавших правил с причинами."""
    if not result.steps:
        return "Ни одно правило не сработало."
    lines: List[str] = []
    for i, step in enumerate(result.steps, 1):
        lines.append(f"{i}. {step.rule_id} «{step.name}»")
        if step.formula:
            lines.append(f"   формула: {step.formula}")
        because = ", ".join(f"{k} = {_show(v)}" for k, v in step.because.items())
        lines.append(f"   сработало, потому что: {because}")
        if step.sets:
            lines.append("   выведено: " + ", ".join(f"{k} = {v}" for k, v in step.sets.items()))
        if step.recommendation:
            lines.append(f"   рекомендация: {step.recommendation}")
    return "\n".join(lines)


def result_to_dict(result: Result) -> Dict[str, Any]:
    """Результат в виде словаря (для JSON и REST API)."""
    return {
        "strategy": result.strategy,
        "matrix_class": result.matrix_class,
        "recommendations": result.recommendations,
        "applied_rules": result.applied_rules,
        "steps": [
            {"rule": s.rule_id, "name": s.name, "formula": s.formula,
             "because": s.because, "sets": s.sets, "recommendation": s.recommendation}
            for s in result.steps
        ],
        "facts": result.facts,
    }
