"""Конфигурация интеграции: адрес CRM, таймаут, тарифы. Секреты хранятся вне кода.

Файл config.json добавлен в .gitignore; в репозитории лежит только шаблон config.example.json.
Переменная окружения CRM_WEBHOOK_URL (если задана) важнее файла.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.json"

DEFAULTS: Dict[str, Any] = {
    "crm_webhook_url": "http://127.0.0.1:8080/rest/1/test/",
    "timeout": 10,
    "retries": 2,
    "retry_delay": 0.5,
    "price_per_cell": 2.0,
    "min_price": 100.0,
    "currency": "RUB",
    "log_file": "crm_sync.log",
    "methods": {
        "contact_add": "crm.contact.add",
        "contact_list": "crm.contact.list",
        "deal_add": "crm.deal.add",
        "deal_list": "crm.deal.list",
        "deal_update": "crm.deal.update",
    },
}


class ConfigError(ValueError):
    """Файл конфигурации отсутствует или содержит ошибку."""


def load_config(path: Optional[os.PathLike] = None) -> Dict[str, Any]:
    """Прочитать config.json, дополнить значениями по умолчанию и проверить их."""
    path = Path(path) if path else DEFAULT_CONFIG_PATH
    if not path.exists():
        raise ConfigError(
            f"Файл конфигурации не найден: {path}. Скопируйте config.example.json в config.json."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise ConfigError(f"Не удалось прочитать {path}: {err}") from err
    if not isinstance(data, dict):
        raise ConfigError("config.json должен содержать JSON-объект.")
    cfg = {**DEFAULTS, **data}
    cfg["methods"] = {**DEFAULTS["methods"], **(data.get("methods") or {})}
    if os.environ.get("CRM_WEBHOOK_URL"):
        cfg["crm_webhook_url"] = os.environ["CRM_WEBHOOK_URL"]
    return validate_config(cfg)


def validate_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Проверить адрес вебхука и числовые параметры; вернуть конфигурацию."""
    url = str(cfg.get("crm_webhook_url", "")).strip()
    if not url.startswith(("http://", "https://")):
        raise ConfigError("crm_webhook_url должен начинаться с http:// или https://")
    cfg["crm_webhook_url"] = url.rstrip("/")
    for key in ("timeout", "retries", "retry_delay", "price_per_cell", "min_price"):
        value = cfg.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise ConfigError(f"Параметр {key} должен быть неотрицательным числом.")
    if cfg["timeout"] == 0:
        raise ConfigError("Параметр timeout должен быть больше нуля.")
    cfg["retries"] = int(cfg["retries"])
    return cfg


def mask_url(url: str) -> str:
    """Скрыть токен вебхука для вывода в консоль и лог (последний сегмент пути)."""
    head, _, tail = url.rstrip("/").rpartition("/")
    return f"{head}/***" if tail and len(tail) > 4 and head.count("/") > 2 else url
