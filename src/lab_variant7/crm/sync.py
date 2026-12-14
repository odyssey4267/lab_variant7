"""Синхронизация заявок проекта с CRM: матрица из файла, JSON или базы данных (ЛР №5) →
расчёт (ЛР №1–№6) → контакт и сделка в CRM, без дублей, с записью результата в лог."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from ..io_utils import read_matrix_file
from ..logic import EPS
from .client import CrmError
from .operations import (
    create_contact, create_deal, find_contact, find_deal, normalize_phone, update_deal,
)
from .payload import build_calculation, deal_fields, origin_id

log = logging.getLogger("lab_variant7.crm")
CLIENT_FIELDS = ("name", "last_name", "phone")


@dataclass
class SyncResult:
    """Итог обработки одной заявки. status: created | updated | duplicate | error | dry-run."""
    order_id: Any
    status: str
    contact_id: Optional[int] = None
    deal_id: Optional[int] = None
    message: str = ""


def load_orders(path: Any) -> List[Dict[str, Any]]:
    """Прочитать заявки из JSON-файла: список объектов с полями id, client и source/matrix."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise ValueError(f"Не удалось прочитать файл заявок {path}: {err}") from err
    orders = data.get("orders") if isinstance(data, dict) else data
    if not isinstance(orders, list) or not orders:
        raise ValueError("В файле заявок нет списка orders.")
    for order in orders:
        validate_order(order)
    return orders


def validate_order(order: Dict[str, Any]) -> None:
    """Проверить обязательные поля заявки: id, клиент, источник матрицы."""
    if not isinstance(order, dict) or "id" not in order:
        raise ValueError("Заявка должна быть объектом с полем id.")
    client = order.get("client") or {}
    missing = [f for f in CLIENT_FIELDS if not client.get(f)]
    if missing:
        raise ValueError(f"Заявка {order['id']}: у клиента нет полей {', '.join(missing)}.")
    if not any(k in order for k in ("file", "matrix_id", "matrix")):
        raise ValueError(f"Заявка {order['id']}: укажите file, matrix_id или matrix.")


def read_order_matrix(order: Dict[str, Any], base_dir: Any = ".", repo: Any = None,
                      session: Any = None):
    """Матрица заявки и допуск eps. Для matrix_id нужны repo и session (БД из ЛР №5)."""
    if "matrix" in order:
        return order["matrix"], EPS
    if "file" in order:
        path = Path(order["file"])
        return read_matrix_file(path if path.is_absolute() else Path(base_dir) / path), EPS
    if repo is None:
        raise ValueError(f"Заявка {order['id']}: для matrix_id нужна база данных (ключ --db).")
    from ..expert.integration import eps_from_settings, matrix_from_db
    _name, matrix = matrix_from_db(repo, session, int(order["matrix_id"]))
    return matrix, eps_from_settings(repo, session)


def process_order(order: Dict[str, Any], cfg: Dict[str, Any], rules: List[Dict[str, Any]],
                  base_dir: Any = ".", repo: Any = None, session: Any = None,
                  dry_run: bool = False, http: Any = requests) -> SyncResult:
    """Обработать одну заявку. Исключения обмена не пробрасываются: они попадают в результат."""
    oid = order.get("id")
    try:
        validate_order(order)
        matrix, eps = read_order_matrix(order, base_dir, repo, session)
        calc = build_calculation(matrix, rules, eps)
        client = order["client"]
        normalize_phone(client["phone"])
        if dry_run:
            return SyncResult(oid, "dry-run", message=f"стратегия: {calc['strategy']}")
        contact_id = find_contact(cfg, client["phone"], http)
        if contact_id is None:
            contact_id = create_contact(cfg, client, http)
        fields = deal_fields(order, contact_id, calc, cfg)
        deal_id = find_deal(cfg, origin_id(order), http)
        if deal_id is None:
            deal_id = create_deal(cfg, fields, http)
            result = SyncResult(oid, "created", contact_id, deal_id, "сделка создана")
        elif update_deal(cfg, deal_id, {k: fields[k] for k in ("COMMENTS", "UF_CRM_RESULT",
                                                                 "OPPORTUNITY")}, http):
            result = SyncResult(oid, "duplicate", contact_id, deal_id,
                                "карточка обновлена, новая сделка не создана")
        else:
            result = SyncResult(oid, "duplicate", contact_id, deal_id,
                                "новая сделка не создана")
    except (CrmError, ValueError, OSError, LookupError) as err:
        log.error("заявка %s: %s", oid, err)
        return SyncResult(oid, "error", message=str(err))
    log.info("заявка %s: %s contact=%s deal=%s", oid, result.status, result.contact_id,
             result.deal_id)
    return result


def sync_orders(orders: List[Dict[str, Any]], cfg: Dict[str, Any], rules: List[Dict[str, Any]],
                **kwargs: Any) -> List[SyncResult]:
    """Обработать все заявки; ошибка одной заявки не останавливает остальные."""
    return [process_order(order, cfg, rules, **kwargs) for order in orders]
