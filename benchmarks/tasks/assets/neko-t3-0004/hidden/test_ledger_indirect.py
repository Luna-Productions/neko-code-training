import unittest

from libs.ledger import Ledger
from services.orders import OrderService
from services.reporting import monthly_report


class TestLedgerIndirect(unittest.TestCase):
    def test_refund_updates_every_currency(self):
        ledger = Ledger()
        service = OrderService(ledger)
        service.record({"id": "usd", "currency": "USD", "items": [{"unit_cents": 500, "quantity": 2}]})
        service.record({"id": "eur", "currency": "EUR", "items": [{"unit_cents": 300, "quantity": 1}]})
        service.refund("usd", "USD", 250)
        report = monthly_report(ledger)
        self.assertEqual(report["total_cents"], 1050)
        self.assertEqual(report["by_currency"], {"USD": 750, "EUR": 300})

    def test_refund_to_zero_removes_currency_noise(self):
        ledger = Ledger()
        service = OrderService(ledger)
        service.record({"id": "usd", "currency": "USD", "items": [{"unit_cents": 500, "quantity": 1}]})
        service.refund("usd", "USD", 500)
        self.assertEqual(monthly_report(ledger)["by_currency"], {"USD": 0})


if __name__ == "__main__":
    unittest.main()
