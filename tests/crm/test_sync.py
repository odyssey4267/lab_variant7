"""Тесты синхронизации заявок: данные из файла/JSON/БД, дубли, ошибки, пробный запуск."""

import json

import pytest

from lab_variant7.crm import load_orders, process_order, sync_orders
from lab_variant7.crm.client import CrmError
from lab_variant7.crm.sync import read_order_matrix, validate_order
from lab_variant7.expert import DEFAULT_RULES
from tests.crm.helpers import CFG, FakeCrm, http_returning, response
from tests.expert.test_integration import FakeRepo, Record

CLIENT = {"name": "Иван", "last_name": "Петров", "phone": "+7 900 123-45-67"}


def order(oid=1, **extra):
    return {"id": oid, "client": dict(CLIENT), "matrix": [[3, 2, 0], [0, 5, 0]], **extra}


def run(o, crm=None, **kw):
    return process_order(o, CFG, DEFAULT_RULES, http=crm or FakeCrm(), **kw)


def test_new_order_creates_contact_and_deal():
    crm = FakeCrm()
    res = run(order(), crm)
    assert (res.status, res.contact_id, res.deal_id) == ("created", 1, 1)
    assert crm.deals[0]["CONTACT_ID"] == 1 and "Стратегия обработки" in crm.deals[0]["COMMENTS"]


def test_same_client_is_not_duplicated():
    crm = FakeCrm()
    run(order(1), crm)
    res = run(order(2), crm)
    assert res.status == "created" and len(crm.contacts) == 1 and len(crm.deals) == 2
    assert crm.deals[1]["CONTACT_ID"] == 1


def test_phone_written_in_different_formats_is_the_same_client():
    crm = FakeCrm()
    run(order(1), crm)
    other = order(2)
    other["client"]["phone"] = "89001234567"
    run(other, crm)
    assert len(crm.contacts) == 1


def test_repeated_order_does_not_create_second_deal():
    crm = FakeCrm()
    run(order(7), crm)
    res = run(order(7), crm)
    assert res.status == "duplicate" and len(crm.deals) == 1 and len(crm.contacts) == 1


def test_repeated_order_updates_existing_card():
    crm = FakeCrm()
    run(order(7), crm)
    crm.deals[0]["COMMENTS"] = "старый текст"
    run(order(7), crm)
    assert "Матрица 2×3" in crm.deals[0]["COMMENTS"]


def test_dry_run_does_not_touch_crm():
    crm = FakeCrm()
    res = run(order(), crm, dry_run=True)
    assert res.status == "dry-run" and crm.calls == [] and "разреженная" in res.message


def test_crm_failure_is_reported_not_raised():
    http = http_returning(response({}, 500))
    res = process_order(order(), CFG, DEFAULT_RULES, http=http)
    assert res.status == "error" and "HTTP 500" in res.message


def test_failure_of_one_order_does_not_stop_others():
    bad = order(1)
    bad["client"]["phone"] = "123"
    results = sync_orders([bad, order(2)], CFG, DEFAULT_RULES, http=FakeCrm())
    assert [r.status for r in results] == ["error", "created"]


def test_invalid_matrix_is_reported():
    res = run(order(matrix=[[1, 2], [3]]))
    assert res.status == "error"


def test_connection_error_is_reported():
    import requests
    http = http_returning(requests.exceptions.ConnectionError("refused"))
    res = process_order(order(), CFG, DEFAULT_RULES, http=http)
    assert res.status == "error" and "нет соединения" in res.message


# ------------------------------------------------------------ источники матрицы
def test_matrix_from_file(tmp_path):
    (tmp_path / "m.txt").write_text("2 2\n1 2\n3 4\n", encoding="utf-8")
    matrix, eps = read_order_matrix({"id": 1, "file": "m.txt"}, tmp_path)
    assert matrix == [[1, 2], [3, 4]] and eps == 1e-9


def test_matrix_from_database_uses_user_eps():
    repo = FakeRepo([Record(3, "db", [[0.001, 1.0], [0.0, 2.0]])], {"eps": "0.01"})
    res = run({"id": 9, "client": dict(CLIENT), "matrix_id": 3}, repo=repo, session=None)
    assert res.status == "created"


def test_database_order_without_database_gives_hint():
    res = run({"id": 9, "client": dict(CLIENT), "matrix_id": 3})
    assert res.status == "error" and "--db" in res.message


def test_missing_database_record_is_reported():
    repo = FakeRepo([])
    res = run({"id": 9, "client": dict(CLIENT), "matrix_id": 3}, repo=repo, session=None)
    assert res.status == "error"


# ------------------------------------------------------------ чтение файла заявок
def test_load_orders_accepts_list_and_object(tmp_path):
    path = tmp_path / "o.json"
    path.write_text(json.dumps([order(1)]), encoding="utf-8")
    assert len(load_orders(path)) == 1
    path.write_text(json.dumps({"orders": [order(1), order(2)]}), encoding="utf-8")
    assert len(load_orders(path)) == 2


@pytest.mark.parametrize("content", ["не json", "{}", "[]"])
def test_load_orders_rejects_bad_files(tmp_path, content):
    path = tmp_path / "o.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_orders(path)


def test_load_orders_missing_file(tmp_path):
    with pytest.raises(ValueError):
        load_orders(tmp_path / "none.json")


@pytest.mark.parametrize("bad", [
    {"client": CLIENT, "matrix": [[1]]},                       # нет id
    {"id": 1, "client": {"name": "А"}, "matrix": [[1]]},       # нет фамилии и телефона
    {"id": 1, "client": CLIENT},                               # нет матрицы
])
def test_validate_order_rejects(bad):
    with pytest.raises(ValueError):
        validate_order(bad)


def test_crm_error_type_is_exported():
    assert issubclass(CrmError, Exception)
