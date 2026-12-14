"""Общие подставные объекты для тестов интеграции (без обращения к сети)."""

from unittest.mock import Mock

import requests

CFG = {
    "crm_webhook_url": "http://crm.test/rest/1/token",
    "timeout": 5, "retries": 0, "retry_delay": 0, "price_per_cell": 2.0, "min_price": 100.0,
    "currency": "RUB", "log_file": "crm_sync.log",
    "methods": {"contact_add": "crm.contact.add", "contact_list": "crm.contact.list",
                "deal_add": "crm.deal.add", "deal_list": "crm.deal.list",
                "deal_update": "crm.deal.update"},
}


def response(data=None, status=200, bad_json=False):
    """Подставной ответ requests: json() и raise_for_status() ведут себя как настоящие."""
    resp = Mock(status_code=status)
    if bad_json:
        resp.json.side_effect = ValueError("not json")
    else:
        resp.json.return_value = data
    if status >= 400:
        resp.raise_for_status.side_effect = requests.exceptions.HTTPError(response=resp)
    return resp


def http_returning(*responses):
    """Подставной http-модуль: post() выдаёт ответы по очереди (исключение — бросается)."""
    http = Mock()
    http.post.side_effect = list(responses)
    return http


class FakeCrm:
    """Мини-CRM в памяти: тот же контракт, что у эмулятора, но без сети и сокетов."""

    def __init__(self):
        self.contacts, self.deals, self.calls = [], [], []

    def post(self, url, json=None, timeout=None):
        method = url.rsplit("/", 1)[-1].replace(".json", "")
        self.calls.append(method)
        fields, flt = (json or {}).get("fields", {}), (json or {}).get("filter", {})
        if method == "crm.contact.add":
            self.contacts.append({"ID": len(self.contacts) + 1, **fields})
            return response({"result": len(self.contacts)})
        if method == "crm.contact.list":
            found = [c for c in self.contacts
                     if all(any(v.get("VALUE") == want for v in c.get(k, [])) for k, want in
                            flt.items())]
            return response({"result": found})
        if method == "crm.deal.add":
            self.deals.append({"ID": len(self.deals) + 1, **fields})
            return response({"result": len(self.deals)})
        if method == "crm.deal.list":
            return response({"result": [d for d in self.deals
                                        if all(d.get(k) == v for k, v in flt.items())]})
        if method == "crm.deal.update":
            for deal in self.deals:
                if deal["ID"] == json["id"]:
                    deal.update(fields)
            return response({"result": True})
        return response({"result": 1})
