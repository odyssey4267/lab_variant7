"""Интеграция проекта с CRM (1С:CRM, REST API): конфигурация, клиент, операции, синхронизация."""

from .client import CrmError, call_method
from .config import ConfigError, load_config
from .operations import (
    create_contact, create_deal, find_contact, find_deal, normalize_phone, update_deal,
)
from .payload import build_calculation, comments_text, deal_fields
from .sync import SyncResult, load_orders, process_order, sync_orders

__all__ = [
    "ConfigError", "CrmError", "SyncResult", "build_calculation", "call_method", "comments_text",
    "create_contact", "create_deal", "deal_fields", "find_contact", "find_deal", "load_config",
    "load_orders", "normalize_phone", "process_order", "sync_orders", "update_deal",
]
