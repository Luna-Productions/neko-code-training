import unittest

from libs.ledger import Ledger
from services.orders import OrderService


class TestOrders(unittest.TestCase):
    def test_record_adds_to_total(self):
        ledger = Ledger()
        service = OrderService(ledger)
        service.record({"id": "o1", "currency": "USD", "items": [{"unit_cents": 500, "quantity": 2}]})
        self.assertEqual(ledger.total_cents(), 1000)


if __name__ == "__main__":
    unittest.main()
