"""Оценка эффективности интеграции «до/после»: ручной ввод заявок и отправка скриптом.

Запуск:  python tools/efficiency.py [--orders 100] [--manual-seconds 180] [--typo-rate 0.02]
                                    [--latency 0.3]

Время скрипта измеряется по-настоящему: заявки уходят в локальный эмулятор CRM по HTTP.
Время ручного ввода и долю опечаток нужно заменить своими замерами (секундомер на 3–5 заявках).
Параметр --latency добавляет задержку сети реального портала на каждый запрос (в секундах).
"""

import argparse
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import crm_mock_server  # noqa: E402
from lab_variant7.crm import sync_orders  # noqa: E402
from lab_variant7.crm.config import DEFAULTS  # noqa: E402
from lab_variant7.expert.rules import get_rules  # noqa: E402

REQUESTS_PER_ORDER = 4  # contact.list, contact.add, deal.list, deal.add


def make_orders(count: int):
    return [{"id": i, "client": {"name": "Клиент", "last_name": f"№{i}",
                                 "phone": f"+7900{i:07d}"},
             "matrix": [[i % 7, 0, 1], [0, 0, 2], [3, 2, 1]]} for i in range(1, count + 1)]


def measure(count: int):
    server = crm_mock_server.make_server(port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    cfg = {**DEFAULTS, "crm_webhook_url": f"http://127.0.0.1:{server.server_port}/rest/1/test",
           "retries": 0}
    rules = get_rules()
    started = time.perf_counter()
    results = sync_orders(make_orders(count), cfg, rules)
    elapsed = time.perf_counter() - started
    server.shutdown()
    server.server_close()
    done = sum(1 for r in results if r.status == "created")
    return elapsed, done


def fmt(seconds: float) -> str:
    return f"{seconds / 60:.1f} мин" if seconds >= 120 else f"{seconds:.1f} с"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Расчёт эффективности интеграции с CRM.")
    parser.add_argument("--orders", type=int, default=100)
    parser.add_argument("--manual-seconds", type=float, default=180.0,
                        help="время ручного ввода одной заявки (замерьте сами)")
    parser.add_argument("--typo-rate", type=float, default=0.02,
                        help="доля заявок с опечатками при ручном вводе")
    parser.add_argument("--latency", type=float, default=0.3,
                        help="задержка сети реального портала на один запрос, с")
    args = parser.parse_args(argv)

    elapsed, done = measure(args.orders)
    per_order = elapsed / args.orders
    manual_total = args.manual_seconds * args.orders
    real_total = elapsed + args.orders * REQUESTS_PER_ORDER * args.latency
    typos = args.orders * args.typo_rate

    print(f"Заявок: {args.orders}, отправлено скриптом: {done}")
    print(f"Измерено: {elapsed:.2f} с на {args.orders} заявок ({per_order * 1000:.1f} мс на заявку,"
          f" эмулятор на этом же компьютере)\n")
    print(f"{'Показатель':<42}{'Вручную':>14}{'Скриптом':>14}")
    print(f"{'Время на одну заявку':<42}{fmt(args.manual_seconds):>14}"
          f"{fmt(real_total / args.orders):>14}")
    print(f"{f'Время на {args.orders} заявок':<42}{fmt(manual_total):>14}{fmt(real_total):>14}")
    print(f"{'Ожидаемое число заявок с опечатками':<42}{typos:>14.1f}{0:>14}")
    saved = manual_total - real_total
    print(f"\nЭкономия времени на {args.orders} заявок: {fmt(saved)} "
          f"({saved / manual_total * 100:.1f} %)")
    print(f"(для скрипта учтена сеть реального портала: {args.latency:g} с × "
          f"{REQUESTS_PER_ORDER} запроса на заявку)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
