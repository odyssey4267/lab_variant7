"""Тесты консольной программы crm_client.py: коды возврата, вывод, журнал, пробный запуск."""

import json
import threading

import pytest

import crm_client
import crm_mock_server


@pytest.fixture
def env(tmp_path, monkeypatch):
    server = crm_mock_server.make_server(port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"crm_webhook_url": f"http://127.0.0.1:{server.server_port}/rest/1/t",
                               "log_file": str(tmp_path / "crm_sync.log"), "retries": 0,
                               "timeout": 1}), encoding="utf-8")
    orders = tmp_path / "orders.json"
    orders.write_text(json.dumps({"orders": [
        {"id": 1, "client": {"name": "А", "last_name": "Б", "phone": "89001112233"},
         "matrix": [[1, 2], [0, 0]]},
        {"id": 2, "client": {"name": "В", "last_name": "Г", "phone": "bad"}, "matrix": [[1]]},
    ]}), encoding="utf-8")
    yield server, cfg, orders, tmp_path
    server.shutdown()
    server.server_close()


def test_sends_orders_and_reports_errors(env, capsys):
    server, cfg, orders, tmp = env
    code = crm_client.main(["--config", str(cfg), "--orders", str(orders)])
    out = capsys.readouterr().out
    assert code == 1  # вторая заявка с плохим телефоном
    assert "Заявка 1: создана" in out and "Заявка 2: ОШИБКА" in out and "ошибок 1" in out
    assert len(server.db["deals"]) == 1
    log = (tmp / "crm_sync.log").read_text(encoding="utf-8")
    assert "crm.deal.add status=200" in log and "[ERROR] заявка 2" in log


def test_single_order_option(env, capsys):
    server, cfg, orders, _ = env
    assert crm_client.main(["--config", str(cfg), "--orders", str(orders), "--order", "1"]) == 0
    assert "Заявка 2" not in capsys.readouterr().out


def test_unknown_order_id(env, capsys):
    _, cfg, orders, _ = env
    assert crm_client.main(["--config", str(cfg), "--orders", str(orders), "--order", "99"]) == 1
    assert "не найдена" in capsys.readouterr().err


def test_dry_run_sends_nothing(env, capsys):
    server, cfg, orders, _ = env
    crm_client.main(["--config", str(cfg), "--orders", str(orders), "--dry-run"])
    assert server.db["deals"] == [] and "проверена" in capsys.readouterr().out


def test_missing_config(tmp_path, capsys):
    assert crm_client.main(["--config", str(tmp_path / "no.json")]) == 1
    assert "config.example.json" in capsys.readouterr().err


def test_crm_is_down(env, capsys):
    server, cfg, orders, _ = env
    server.shutdown()
    server.server_close()
    assert crm_client.main(["--config", str(cfg), "--orders", str(orders), "--order", "1"]) == 1
    assert "нет соединения" in capsys.readouterr().out
