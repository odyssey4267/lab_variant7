"""HTTP-клиент CRM: один вызов метода REST API с таймаутом, повторами и записью в лог.

Любая ошибка соединения или ответа превращается в CrmError, поэтому вызывающий код ловит одно
исключение. Каждый вызов попадает в лог (время, операция, статус) — файл crm_sync.log.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, Optional

import requests

log = logging.getLogger("lab_variant7.crm")
log.addHandler(logging.NullHandler())  # без setup_logging сообщения не выводятся в консоль


class CrmError(Exception):
    """Ошибка обмена с CRM. kind: connection | timeout | http | response | api."""

    def __init__(self, kind: str, message: str, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.status = status


def setup_logging(path: str = "crm_sync.log") -> None:
    """Включить запись обмена в файл (формат: время [уровень] сообщение)."""
    logger = logging.getLogger("lab_variant7.crm")
    for handler in logger.handlers:
        if getattr(handler, "_crm_file", None) == path:
            return
    handler = logging.FileHandler(path, encoding="utf-8")
    handler._crm_file = path  # type: ignore[attr-defined]
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def call_method(base_url: str, method: str, payload: Dict[str, Any], timeout: float = 10,
                retries: int = 0, retry_delay: float = 0.5, http: Any = requests,
                sleep: Callable[[float], None] = time.sleep) -> Dict[str, Any]:
    """POST {base_url}/{method}.json; возвращает разобранный JSON или бросает CrmError.

    Повторяются только сбои соединения и таймауты (retries раз). http — модуль/сессия с методом
    post (в тестах подставляется имитация)."""
    url = f"{base_url.rstrip('/')}/{method}.json"
    attempts = max(0, retries) + 1
    last: Optional[CrmError] = None
    for attempt in range(1, attempts + 1):
        try:
            response = http.post(url, json=payload, timeout=timeout)
            response.raise_for_status()
        except requests.exceptions.Timeout as err:
            last = CrmError("timeout", f"CRM не ответила за {timeout} с ({method})")
            log.debug("%s", err)
        except requests.exceptions.ConnectionError as err:
            last = CrmError("connection", f"нет соединения с CRM ({method}): сервер недоступен")
            log.debug("%s", err)
        except requests.exceptions.HTTPError as err:
            status = getattr(err.response, "status_code", None)
            error = CrmError("http", f"HTTP {status} ({method})", status)
            log.error("%s status=%s attempt=%d", method, status, attempt)
            raise error from err
        except requests.exceptions.RequestException as err:
            error = CrmError("connection", f"ошибка запроса ({method}): {err}")
            log.error("%s %s", method, error)
            raise error from err
        else:
            return _parse(method, response)
        log.warning("%s %s (попытка %d из %d)", method, last, attempt, attempts)
        if attempt < attempts:
            sleep(retry_delay)
    assert last is not None
    log.error("%s %s", method, last)
    raise last


def _parse(method: str, response: Any) -> Dict[str, Any]:
    status = getattr(response, "status_code", 200)
    try:
        data = response.json()
    except ValueError as err:
        log.error("%s status=%s ответ не JSON", method, status)
        raise CrmError("response", f"ответ CRM не является JSON ({method})", status) from err
    if not isinstance(data, dict):
        log.error("%s status=%s неожиданный формат ответа", method, status)
        raise CrmError("response", f"неожиданный формат ответа ({method})", status)
    if data.get("error"):
        text = data.get("error_description") or data["error"]
        log.error("%s status=%s error=%s", method, status, data["error"])
        raise CrmError("api", f"CRM вернула ошибку ({method}): {text}", status)
    log.info("%s status=%s result=%s", method, status, _short(data.get("result")))
    return data


def _short(value: Any, limit: int = 60) -> str:
    text = str(value)
    return text if len(text) <= limit else text[:limit] + "…"
