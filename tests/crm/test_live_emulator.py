"""Сквозная проверка с настоящими HTTP-запросами к локальному эмулятору (127.0.0.1, порт случайный).
Внешняя сеть не нужна."""

import threading

import pytest

import crm_mock_server
from lab_variant7.crm import process_order, sync_orders
from lab_variant7.crm.client import CrmError, call_method
from lab_variant7.crm.operations import create_contact, find_contact
from lab_variant7.expert import DEFAULT_RULES
from tests.crm.helpers import CFG


@pytest.fixture
def crm():
    server = crm_mock_server.make_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    cfg = {**CFG, "crm_webhook_url": f"http://127.0.0.1:{server.server_port}/rest/1/test",
           "retries": 0}
    yield cfg, server
    server.shutdown()
    server.server_close()


CLIENT = {"name": "Иван", "last_name": "Петров", "phone": "+79001234567"}
ORDER = {"id": 1, "client": CLIENT, "matrix": [[3, 2, 0], [0, 5, 0]]}


def test_contact_roundtrip(crm):
    cfg, server = crm
    assert find_contact(cfg, CLIENT["phone"]) is None
    contact_id = create_contact(cfg, CLIENT)
    assert find_contact(cfg, "8 900 123 45 67") == contact_id
    assert server.db["contacts"][0]["LAST_NAME"] == "Петров"


def test_order_is_stored_and_repeat_is_duplicate(crm):
    cfg, server = crm
    first = process_order(ORDER, cfg, DEFAULT_RULES)
    again = process_order(ORDER, cfg, DEFAULT_RULES)
    assert (first.status, again.status) == ("created", "duplicate")
    assert len(server.db["deals"]) == 1 and len(server.db["contacts"]) == 1
    assert "Стратегия обработки" in server.db["deals"][0]["COMMENTS"]


def test_batch_of_orders(crm):
    cfg, server = crm
    orders = [{"id": i, "client": {**CLIENT, "phone": f"+7900000{i:04d}"},
               "matrix": [[i, 1], [0, 0]]} for i in range(1, 21)]
    results = sync_orders(orders, cfg, DEFAULT_RULES)
    assert all(r.status == "created" for r in results) and len(server.db["deals"]) == 20


def test_server_error_becomes_crm_error(crm):
    cfg, _ = crm
    with pytest.raises(CrmError) as info:
        call_method(cfg["crm_webhook_url"], "crm.deal.add", {"fields": {"TITLE": "FAIL500"}})
    assert (info.value.kind, info.value.status) == ("http", 500)


def test_api_error_for_empty_title(crm):
    cfg, _ = crm
    with pytest.raises(CrmError) as info:
        call_method(cfg["crm_webhook_url"], "crm.deal.add", {"fields": {"TITLE": ""}})
    assert info.value.status == 400


def test_unavailable_crm_is_reported_without_crash():
    cfg = {**CFG, "crm_webhook_url": "http://127.0.0.1:1/rest/1/test", "timeout": 1}
    res = process_order(ORDER, cfg, DEFAULT_RULES)
    assert res.status == "error" and "нет соединения" in res.message
