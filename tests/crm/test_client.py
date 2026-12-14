"""Тесты HTTP-клиента: успех, таймаут, нет соединения, коды HTTP, плохой ответ, повторы.
Сеть не используется: requests подменяется объектом unittest.mock."""

from unittest.mock import Mock

import pytest
import requests

from lab_variant7.crm.client import CrmError, call_method
from tests.crm.helpers import http_returning, response

URL = "http://crm.test/rest/1/token"


def test_success_returns_json_and_posts_to_method_url():
    http = http_returning(response({"result": 7}))
    assert call_method(URL, "crm.deal.add", {"fields": {}}, http=http) == {"result": 7}
    http.post.assert_called_once_with(f"{URL}/crm.deal.add.json", json={"fields": {}}, timeout=10)


def test_trailing_slash_in_base_url_is_ignored():
    http = http_returning(response({"result": 1}))
    call_method(URL + "/", "m", {}, http=http)
    assert http.post.call_args.args[0] == f"{URL}/m.json"


def test_timeout_becomes_crm_error():
    http = http_returning(requests.exceptions.Timeout("slow"))
    with pytest.raises(CrmError) as info:
        call_method(URL, "m", {}, http=http)
    assert info.value.kind == "timeout"


def test_connection_error_becomes_crm_error():
    http = http_returning(requests.exceptions.ConnectionError("refused"))
    with pytest.raises(CrmError) as info:
        call_method(URL, "m", {}, http=http)
    assert info.value.kind == "connection"


def test_connect_timeout_counts_as_timeout():
    http = http_returning(requests.exceptions.ConnectTimeout("t"))
    with pytest.raises(CrmError) as info:
        call_method(URL, "m", {}, http=http)
    assert info.value.kind == "timeout"


@pytest.mark.parametrize("status", [400, 404, 500])
def test_http_error_keeps_status_and_is_not_retried(status):
    http = http_returning(response({}, status), response({"result": 1}))
    with pytest.raises(CrmError) as info:
        call_method(URL, "m", {}, retries=3, http=http)
    assert (info.value.kind, info.value.status) == ("http", status)
    assert http.post.call_count == 1


def test_retries_connection_errors_then_succeeds():
    sleeps = []
    http = http_returning(requests.exceptions.ConnectionError("1"),
                          requests.exceptions.Timeout("2"), response({"result": 5}))
    result = call_method(URL, "m", {}, retries=2, retry_delay=0.5, http=http, sleep=sleeps.append)
    assert result == {"result": 5} and http.post.call_count == 3 and sleeps == [0.5, 0.5]


def test_gives_up_after_all_retries():
    http = Mock()
    http.post.side_effect = requests.exceptions.ConnectionError("down")
    with pytest.raises(CrmError) as info:
        call_method(URL, "m", {}, retries=2, http=http, sleep=lambda s: None)
    assert info.value.kind == "connection" and http.post.call_count == 3


def test_answer_that_is_not_json():
    with pytest.raises(CrmError) as info:
        call_method(URL, "m", {}, http=http_returning(response(bad_json=True)))
    assert info.value.kind == "response"


def test_answer_that_is_not_an_object():
    with pytest.raises(CrmError) as info:
        call_method(URL, "m", {}, http=http_returning(response([1, 2])))
    assert info.value.kind == "response"


def test_error_field_in_json_is_api_error():
    http = http_returning(response({"error": "EMPTY_TITLE", "error_description": "Нет названия"}))
    with pytest.raises(CrmError, match="Нет названия") as info:
        call_method(URL, "m", {}, http=http)
    assert info.value.kind == "api"


def test_calls_are_written_to_log(caplog):
    with caplog.at_level("INFO", logger="lab_variant7.crm"):
        call_method(URL, "crm.deal.add", {}, http=http_returning(response({"result": 9})))
    assert "crm.deal.add status=200 result=9" in caplog.text
