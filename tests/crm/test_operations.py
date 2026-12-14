"""Тесты операций с CRM: нормализация телефона, контакт, сделка, поиск дублей (mock)."""

import pytest

from lab_variant7.crm import operations as ops
from lab_variant7.crm.client import CrmError
from tests.crm.helpers import CFG, http_returning, response

CLIENT = {"name": "Иван", "last_name": "Петров", "phone": "8 (900) 123-45-67",
          "email": "ivan@example.com"}


@pytest.mark.parametrize("raw", ["+7 (900) 123-45-67", "89001234567", "7-900-123-45-67",
                                 "9001234567"])
def test_phone_is_normalized(raw):
    assert ops.normalize_phone(raw) == "+79001234567"


@pytest.mark.parametrize("raw", ["", "12345", "+1 202 555 0101", "abc"])
def test_bad_phone_is_rejected(raw):
    with pytest.raises(ValueError):
        ops.normalize_phone(raw)


def test_create_contact_sends_normalized_card_and_returns_id():
    http = http_returning(response({"result": 12}))
    assert ops.create_contact(CFG, CLIENT, http) == 12
    sent = http.post.call_args.kwargs["json"]["fields"]
    assert sent["NAME"] == "Иван" and sent["LAST_NAME"] == "Петров"
    assert sent["PHONE"] == [{"VALUE": "+79001234567", "VALUE_TYPE": "WORK"}]
    assert sent["EMAIL"][0]["VALUE"] == "ivan@example.com"


def test_create_contact_without_email_has_no_email_field():
    http = http_returning(response({"result": 1}))
    ops.create_contact(CFG, {k: v for k, v in CLIENT.items() if k != "email"}, http)
    assert "EMAIL" not in http.post.call_args.kwargs["json"]["fields"]


def test_find_contact_found_and_not_found():
    found = http_returning(response({"result": [{"ID": "4"}]}))
    assert ops.find_contact(CFG, "89001234567", found) == 4
    assert found.post.call_args.kwargs["json"] == {"filter": {"PHONE": "+79001234567"}}
    assert ops.find_contact(CFG, "89001234567", http_returning(response({"result": []}))) is None


def test_create_deal_returns_id():
    http = http_returning(response({"result": 33}))
    assert ops.create_deal(CFG, {"TITLE": "Заявка"}, http) == 33
    assert http.post.call_args.args[0].endswith("/crm.deal.add.json")


def test_find_deal_by_origin_id():
    http = http_returning(response({"result": [{"ID": 2}]}))
    assert ops.find_deal(CFG, "lab7-order-1", http) == 2
    assert http.post.call_args.kwargs["json"] == {"filter": {"ORIGIN_ID": "lab7-order-1"}}


def test_update_deal():
    http = http_returning(response({"result": True}))
    assert ops.update_deal(CFG, 5, {"COMMENTS": "x"}, http) is True
    assert http.post.call_args.kwargs["json"] == {"id": 5, "fields": {"COMMENTS": "x"}}


def test_crm_error_propagates_from_operations():
    with pytest.raises(CrmError):
        ops.create_deal(CFG, {}, http_returning(response({}, 500)))


def test_method_names_come_from_config():
    cfg = {**CFG, "methods": {**CFG["methods"], "deal_add": "hs/crm/orders"}}
    http = http_returning(response({"result": 1}))
    ops.create_deal(cfg, {"TITLE": "t"}, http)
    assert http.post.call_args.args[0] == "http://crm.test/rest/1/token/hs/crm/orders.json"
