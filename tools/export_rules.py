"""Записать стандартную базу правил в rules.json (шаг «вынести правила из кода»).

Запуск: python tools/export_rules.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from lab_variant7.expert.knowledge import RULES_PATH, save_rules  # noqa: E402
from lab_variant7.expert.rules import DEFAULT_RULES  # noqa: E402


def main() -> None:
    save_rules(DEFAULT_RULES, RULES_PATH)
    print(f"Записано правил: {len(DEFAULT_RULES)} -> {RULES_PATH}")


if __name__ == "__main__":
    main()
