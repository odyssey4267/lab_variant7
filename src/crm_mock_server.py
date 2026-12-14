"""Локальный эмулятор REST API CRM (только стандартная библиотека).

Запуск:   python src/crm_mock_server.py [--port 8080]
Адрес:    http://127.0.0.1:8080/rest/1/test/   (его указывают в config.json)
База:     http://127.0.0.1:8080/               (содержимое CRM в браузере)

Методы: crm.contact.add, crm.contact.list, crm.deal.add, crm.deal.list, crm.deal.update.
Ошибки: пустой TITLE сделки → 400 с описанием; сделка с TITLE «FAIL500» → 500.
"""

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List

LOCK = threading.Lock()


def new_db() -> Dict[str, List[Dict[str, Any]]]:
    return {"contacts": [], "deals": []}


def _has_value(record: Dict[str, Any], field: str, wanted: Any) -> bool:
    value = record.get(field)
    if isinstance(value, list):
        return any(isinstance(v, dict) and v.get("VALUE") == wanted for v in value)
    return value == wanted


def _filter(records: List[Dict[str, Any]], flt: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [r for r in records if all(_has_value(r, k, v) for k, v in flt.items())]


class MockCRMHandler(BaseHTTPRequestHandler):
    db: Dict[str, List[Dict[str, Any]]] = new_db()
    quiet = False

    def log_message(self, fmt, *args):  # без служебных строк http.server в консоли
        pass

    def _send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _say(self, text: str) -> None:
        if not self.quiet:
            print(text, flush=True)

    def do_GET(self):
        with LOCK:
            self._send_json({"status": "CRM Mock Server is running", "database": self.db})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length else ""
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            return self._send_json({"error": "BAD_JSON", "error_description": "Тело не JSON"}, 400)
        method = self.path.strip("/").split("/")[-1].replace(".json", "")
        fields = payload.get("fields", {})
        with LOCK:
            self._dispatch(method, payload, fields)

    def _dispatch(self, method: str, payload: Dict[str, Any], fields: Dict[str, Any]) -> None:
        db = self.db
        if method == "crm.contact.add":
            record = {"ID": len(db["contacts"]) + 1, **fields}
            db["contacts"].append(record)
            self._say(f"[CRM] Создан контакт ID={record['ID']}: {fields.get('LAST_NAME')} "
                      f"{fields.get('NAME')}")
            self._send_json({"result": record["ID"]})
        elif method == "crm.contact.list":
            self._send_json({"result": _filter(db["contacts"], payload.get("filter", {}))})
        elif method == "crm.deal.add":
            title = str(fields.get("TITLE", "")).strip()
            if not title:
                return self._send_json({"error": "EMPTY_TITLE",
                                        "error_description": "Не указано название сделки"}, 400)
            if title == "FAIL500":
                return self._send_json({"error": "INTERNAL"}, 500)
            record = {"ID": len(db["deals"]) + 1, **fields}
            db["deals"].append(record)
            self._say(f"[CRM] Создана сделка ID={record['ID']}: {title}")
            self._send_json({"result": record["ID"]})
        elif method == "crm.deal.list":
            self._send_json({"result": _filter(db["deals"], payload.get("filter", {}))})
        elif method == "crm.deal.update":
            for deal in db["deals"]:
                if deal["ID"] == payload.get("id"):
                    deal.update(fields)
                    self._say(f"[CRM] Обновлена сделка ID={deal['ID']}")
                    return self._send_json({"result": True})
            self._send_json({"error": "NOT_FOUND", "error_description": "Сделка не найдена"}, 404)
        else:
            self._say(f"[CRM] Вызван метод {method}: {fields}")
            self._send_json({"result": 1, "method": method})


def make_server(host: str = "127.0.0.1", port: int = 0, quiet: bool = True):
    """Создать сервер с чистой базой (port=0 — свободный порт; используется в тестах)."""
    handler = type("Handler", (MockCRMHandler,), {"db": new_db(), "quiet": quiet})
    server = ThreadingHTTPServer((host, port), handler)
    server.db = handler.db
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Эмулятор REST API CRM")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    server = make_server(args.host, args.port, quiet=False)
    print(f"Эмулятор CRM запущен: http://{args.host}:{args.port}/rest/1/test/")
    print(f"Просмотр базы в браузере: http://{args.host}:{args.port}/   (остановка: Ctrl+C)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nЭмулятор остановлен.")


if __name__ == "__main__":
    main()
