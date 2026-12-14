"""Тесты конфигурации: чтение config.json, значения по умолчанию, проверка, окружение."""

import json

import pytest

from lab_variant7.crm.config import ConfigError, load_config, mask_url


def write(tmp_path, data):
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_defaults_are_added(tmp_path):
    cfg = load_config(write(tmp_path, {"crm_webhook_url": "http://h:1/rest/1/t/"}))
    assert cfg["crm_webhook_url"] == "http://h:1/rest/1/t"  # косая черта в конце убрана
    assert cfg["timeout"] == 10 and cfg["methods"]["deal_add"] == "crm.deal.add"


def test_methods_can_be_overridden(tmp_path):
    cfg = load_config(write(tmp_path, {"methods": {"deal_add": "hs/crm/orders"}}))
    assert cfg["methods"]["deal_add"] == "hs/crm/orders"
    assert cfg["methods"]["contact_add"] == "crm.contact.add"


def test_missing_file_gives_hint(tmp_path):
    with pytest.raises(ConfigError, match="config.example.json"):
        load_config(tmp_path / "nope.json")


@pytest.mark.parametrize("text", ["не json", "[1, 2]"])
def test_broken_file(tmp_path, text):
    path = tmp_path / "config.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)


@pytest.mark.parametrize("patch", [
    {"crm_webhook_url": "ftp://x"}, {"crm_webhook_url": ""}, {"timeout": 0}, {"timeout": "5"},
    {"retries": -1}, {"min_price": True},
])
def test_invalid_values(tmp_path, patch):
    with pytest.raises(ConfigError):
        load_config(write(tmp_path, patch))


def test_environment_overrides_file(tmp_path, monkeypatch):
    monkeypatch.setenv("CRM_WEBHOOK_URL", "https://portal.example/rest/1/secret123/")
    cfg = load_config(write(tmp_path, {"crm_webhook_url": "http://127.0.0.1:8080/rest/1/test/"}))
    assert cfg["crm_webhook_url"] == "https://portal.example/rest/1/secret123"


def test_token_is_masked_for_output():
    masked = mask_url("https://portal.example/rest/1/secret123")
    assert masked == "https://portal.example/rest/1/***"
    assert mask_url("http://127.0.0.1:8080/rest/1/test") == "http://127.0.0.1:8080/rest/1/test"
