"""Тесты механизма вывода: условия, приоритеты, цепочки, рефракция, объяснение."""

import pytest

from lab_variant7.expert.engine import (
    evaluate, format_explanation, referenced_facts, render, result_to_dict, run,
)


def atom(name, op, value=None):
    cond = {"fact": name, "op": op}
    if op not in ("exists", "missing"):
        cond["value"] = value
    return cond


def rule(rule_id, cond, then, priority=0, name=None):
    return {"id": rule_id, "name": name or rule_id, "priority": priority, "if": cond, "then": then}


# ----------------------------------------------------------------- условия
@pytest.mark.parametrize("op,left,right,expected", [
    ("==", 3, 3, True), ("==", 3, 4, False), ("!=", 3, 4, True), ("!=", 3, 3, False),
    ("<", 1, 2, True), ("<", 2, 2, False), ("<=", 2, 2, True), (">", 3, 2, True),
    (">", 2, 2, False), (">=", 2, 2, True), (">=", 1, 2, False),
    ("in", "a", ["a", "b"], True), ("in", "c", ["a", "b"], False),
])
def test_comparison_operators(op, left, right, expected):
    assert evaluate(atom("x", op, right), {"x": left}) is expected


def test_exists_and_missing():
    assert evaluate(atom("x", "exists"), {"x": 1}) is True
    assert evaluate(atom("x", "exists"), {}) is False
    assert evaluate(atom("x", "missing"), {}) is True
    assert evaluate(atom("x", "missing"), {"x": 0}) is False


def test_unknown_fact_makes_comparison_false():
    assert evaluate(atom("x", ">", 1), {}) is False
    assert evaluate(atom("x", "==", 1), {}) is False


def test_incomparable_types_are_false():
    assert evaluate(atom("x", "<", 5), {"x": "text"}) is False


def test_unknown_operation_raises():
    with pytest.raises(ValueError):
        evaluate({"fact": "x", "op": "~", "value": 1}, {"x": 1})


def test_connectives_and_or_not():
    facts = {"a": True, "b": False}
    a, b = atom("a", "==", True), atom("b", "==", True)
    assert evaluate({"all": [a, b]}, facts) is False
    assert evaluate({"any": [a, b]}, facts) is True
    assert evaluate({"not": b}, facts) is True
    assert evaluate({"all": [a, {"not": b}]}, facts) is True


def test_referenced_facts_unique_and_ordered():
    cond = {"all": [atom("a", "==", 1), {"any": [atom("b", "==", 1), atom("a", ">", 0)]},
                    {"not": atom("c", "missing")}]}
    assert referenced_facts(cond) == ["a", "b", "c"]


# ----------------------------------------------------------------- вывод
def test_rule_fires_and_recommends():
    result = run([rule("R1", atom("x", ">", 1), {"recommend": "x = {x}"})], {"x": 5})
    assert result.recommendations == ["x = 5"] and result.applied_ids == ["R1"]


def test_no_rule_fires():
    result = run([rule("R1", atom("x", ">", 10), {"recommend": "нет"})], {"x": 5})
    assert result.steps == [] and result.recommendations == []
    assert format_explanation(result) == "Ни одно правило не сработало."


def test_chaining_uses_derived_fact():
    rules = [
        rule("R2", atom("level", "==", "high"), {"recommend": "вторая"}),
        rule("R1", atom("x", ">", 1), {"set": {"level": "high"}}),
    ]
    result = run(rules, {"x": 5})
    assert result.applied_ids == ["R1", "R2"]  # R2 стоит первым в списке, но применим только после R1  # noqa: E501


def test_priority_decides_order():
    rules = [rule("LOW", atom("x", "==", 1), {"recommend": "low"}, priority=1),
             rule("HIGH", atom("x", "==", 1), {"recommend": "high"}, priority=9)]
    assert run(rules, {"x": 1}).applied_ids == ["HIGH", "LOW"]


def test_equal_priority_keeps_list_order():
    rules = [rule("A", atom("x", "==", 1), {"recommend": "a"}),
             rule("B", atom("x", "==", 1), {"recommend": "b"})]
    assert run(rules, {"x": 1}).applied_ids == ["A", "B"]


def test_each_rule_fires_once():
    result = run([rule("R1", atom("x", "==", 1), {"recommend": "один раз"})], {"x": 1})
    assert result.recommendations == ["один раз"]


def test_guard_with_missing_blocks_default_rule():
    rules = [
        rule("DEF", atom("strategy", "missing"), {"set": {"strategy": "по умолчанию"}}, priority=-100),  # noqa: E501
        rule("SPEC", atom("x", "==", 1), {"set": {"strategy": "особая"}}),
    ]
    assert run(rules, {"x": 1}).strategy == "особая"
    assert run(rules, {"x": 2}).strategy == "по умолчанию"


def test_input_facts_are_not_modified():
    facts = {"x": 1}
    run([rule("R1", atom("x", "==", 1), {"set": {"y": 2}})], facts)
    assert facts == {"x": 1}


def test_max_steps_limits_output():
    rules = [rule(f"R{i}", atom("x", "==", 1), {"recommend": "r"}) for i in range(5)]
    assert len(run(rules, {"x": 1}, max_steps=3).steps) == 3


def test_render_template_keeps_unknown_names():
    assert render("{a} и {b}", {"a": 1}) == "1 и {b}"


# ----------------------------------------------------------------- объяснение
def test_step_remembers_reason_before_changes():
    rules = [rule("R1", atom("strategy", "missing"), {"set": {"strategy": "S"}}, name="Выбор")]
    step = run(rules, {}).steps[0]
    assert step.because == {"strategy": None} and step.sets == {"strategy": "S"}


def test_explanation_text_contains_rule_and_reason():
    rules = [{"id": "R7", "name": "Тест", "formula": "F", "if": atom("x", ">", 1),
              "then": {"set": {"k": "v"}, "recommend": "рек"}}]
    text = format_explanation(run(rules, {"x": 5}))
    for part in ("R7 «Тест»", "формула: F", "x = 5", "k = v", "рекомендация: рек"):
        assert part in text


def test_missing_fact_is_shown_in_words():
    rules = [rule("R1", atom("strategy", "missing"), {"set": {"strategy": "S"}})]
    assert "не определён" in format_explanation(run(rules, {}))


def test_result_to_dict_is_json_friendly():
    import json
    out = result_to_dict(run([rule("R1", atom("x", ">", 1), {"recommend": "ok"})], {"x": 5}))
    assert json.loads(json.dumps(out))["recommendations"] == ["ok"]
    assert out["applied_rules"] == ["R1 R1"] and out["steps"][0]["rule"] == "R1"
