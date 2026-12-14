"""Экспертная система (логическая модель знаний): факты, правила, механизм вывода."""

from .engine import Result, Step, evaluate, format_explanation, result_to_dict, run
from .facts import DERIVED_INFO, FACT_INFO, extract_facts
from .rules import DEFAULT_RULES

__all__ = [
    "DEFAULT_RULES", "DERIVED_INFO", "FACT_INFO", "Result", "Step", "evaluate",
    "extract_facts", "format_explanation", "result_to_dict", "run",
]
