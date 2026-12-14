"""Интеграция проекта с CRM (1С:CRM, REST API): отправка заявок с расчётом в карточки заказов.

Запуск (сначала в другом окне: python src/crm_mock_server.py):
    python src/crm_client.py                       # все заявки из examples/crm/orders.json
    python src/crm_client.py --order 101           # одна заявка
    python src/crm_client.py --dry-run             # расчёт без отправки в CRM
    python src/crm_client.py --db                  # разрешить заявки с matrix_id (база ЛР №5)"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lab_variant7.crm import ConfigError, load_config, load_orders, sync_orders  # noqa: E402
from lab_variant7.crm.client import setup_logging  # noqa: E402
from lab_variant7.crm.config import mask_url  # noqa: E402
from lab_variant7.expert.integration import open_db  # noqa: E402
from lab_variant7.expert.rules import get_rules  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ORDERS = ROOT / "examples" / "crm" / "orders.json"
TITLES = {"created": "создана", "updated": "обновлена", "duplicate": "уже в CRM",
          "error": "ОШИБКА", "dry-run": "проверена"}


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Отправка заявок с расчётом в CRM.")
    parser.add_argument("--config", help="путь к config.json (по умолчанию — в корне проекта)")
    parser.add_argument("--orders", default=str(DEFAULT_ORDERS), help="файл заявок (JSON)")
    parser.add_argument("--order", help="обработать только заявку с этим id")
    parser.add_argument("--dry-run", action="store_true", help="не отправлять данные в CRM")
    parser.add_argument("--db", action="store_true", help="читать матрицы matrix_id из базы ЛР №5")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        cfg = load_config(args.config)
        orders = load_orders(args.orders)
        if args.order:
            orders = [o for o in orders if str(o["id"]) == args.order]
            if not orders:
                raise ValueError(f"Заявка {args.order} не найдена в {args.orders}.")
        rules = get_rules()
    except (ConfigError, ValueError) as err:
        print(f"Ошибка: {err}", file=sys.stderr)
        return 1

    setup_logging(str(ROOT / cfg["log_file"]) if not os.path.isabs(cfg["log_file"])
                  else cfg["log_file"])
    repo = session = None
    if args.db:
        try:
            repo, session = open_db()
        except Exception as err:  # noqa: BLE001 - нет SQLAlchemy или БД: работаем без неё
            print(f"База данных недоступна: {err}", file=sys.stderr)
    print(f"CRM: {mask_url(cfg['crm_webhook_url'])}")
    try:
        results = sync_orders(orders, cfg, rules, base_dir=ROOT, repo=repo, session=session,
                              dry_run=args.dry_run)
    finally:
        if session is not None:
            session.close()

    for res in results:
        print(f"Заявка {res.order_id}: {TITLES.get(res.status, res.status)}"
              f"{' — ' + res.message if res.message else ''}"
              f"{f' (контакт {res.contact_id}, сделка {res.deal_id})' if res.deal_id else ''}")
    errors = sum(1 for r in results if r.status == "error")
    print(f"\nИтого: заявок {len(results)}, ошибок {errors}. Журнал обмена: {cfg['log_file']}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
