"""Операции с CRM: поиск и создание контакта, поиск, создание и обновление сделки (заказа)."""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

import requests

from .client import call_method


def normalize_phone(phone: str) -> str:
    """Привести российский номер к виду +7XXXXXXXXXX; иначе ValueError."""
    digits = re.sub(r"\D", "", str(phone))
    if len(digits) == 11 and digits[0] in "78":
        digits = "7" + digits[1:]
    elif len(digits) == 10:
        digits = "7" + digits
    else:
        raise ValueError(f"Некорректный номер телефона: {phone!r}")
    return "+" + digits


def _call(cfg: Dict[str, Any], key: str, payload: Dict[str, Any], http: Any = requests):
    return call_method(cfg["crm_webhook_url"], cfg["methods"][key], payload,
                       timeout=cfg["timeout"], retries=cfg["retries"],
                       retry_delay=cfg["retry_delay"], http=http)


def find_contact(cfg: Dict[str, Any], phone: str, http: Any = requests) -> Optional[int]:
    """Найти контакт по телефону (защита от дублей). Возвращает ID или None."""
    data = _call(cfg, "contact_list", {"filter": {"PHONE": normalize_phone(phone)}}, http)
    found = data.get("result") or []
    return int(found[0]["ID"]) if found else None


def create_contact(cfg: Dict[str, Any], client: Dict[str, Any], http: Any = requests) -> int:
    """Операция 1: создать карточку контакта. Возвращает ID."""
    fields = {
        "NAME": client["name"],
        "LAST_NAME": client["last_name"],
        "PHONE": [{"VALUE": normalize_phone(client["phone"]), "VALUE_TYPE": "WORK"}],
    }
    if client.get("email"):
        fields["EMAIL"] = [{"VALUE": client["email"], "VALUE_TYPE": "WORK"}]
    return int(_call(cfg, "contact_add", {"fields": fields}, http)["result"])


def find_deal(cfg: Dict[str, Any], origin_id: str, http: Any = requests) -> Optional[int]:
    """Найти сделку по внешнему номеру заявки ORIGIN_ID (повторная отправка не создаёт дубль)."""
    data = _call(cfg, "deal_list", {"filter": {"ORIGIN_ID": origin_id}}, http)
    found = data.get("result") or []
    return int(found[0]["ID"]) if found else None


def create_deal(cfg: Dict[str, Any], fields: Dict[str, Any], http: Any = requests) -> int:
    """Операция 2: создать сделку (карточку заказа) с результатами расчёта. Возвращает ID."""
    return int(_call(cfg, "deal_add", {"fields": fields}, http)["result"])


def update_deal(cfg: Dict[str, Any], deal_id: int, fields: Dict[str, Any],
                http: Any = requests) -> bool:
    """Обновить поля существующей сделки (например, результаты нового расчёта)."""
    data = _call(cfg, "deal_update", {"id": deal_id, "fields": fields}, http)
    return bool(data.get("result"))
