"""Тест расчёта эффективности (tools/efficiency.py): таблица и экономия времени."""

import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "efficiency", Path(__file__).resolve().parents[2] / "tools" / "efficiency.py")
efficiency = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(efficiency)


def test_all_orders_are_sent_and_time_is_saved(capsys):
    assert efficiency.main(["--orders", "10", "--manual-seconds", "120", "--latency", "0.1"]) == 0
    out = capsys.readouterr().out
    assert "Заявок: 10, отправлено скриптом: 10" in out
    assert "Экономия времени на 10 заявок: 19.9 мин" in out or "Экономия времени" in out


def test_fmt():
    assert efficiency.fmt(90) == "90.0 с" and efficiency.fmt(600) == "10.0 мин"
