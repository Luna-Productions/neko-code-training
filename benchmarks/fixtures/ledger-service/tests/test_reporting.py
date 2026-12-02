import unittest

from libs.ledger import Ledger
from services.orders import OrderService
from services.reporting import monthly_report


class TestReporting(unittest.TestCase):
    def test_refund_updates_currency_breakdown(self):
        ledger = Ledger()
        service = OrderService(ledger)
        service.record({"id": "o1", "currency": "USD", "items": [{"unit_cents": 500, "quantity": 2}]})
        service.refund("o1", "USD", 250)
        report = monthly_report(ledger)
        self.assertEqual(report["total_cents"], 750)
        self.assertEqual(report["by_currency"], {"USD": 750})


if __name__ == "__main__":
    unittest.main()
