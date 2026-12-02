import unittest

from app.factory import build_service
from core.entities import Notification


class TestBehaviour(unittest.TestCase):
    def test_default_service_keeps_message_format(self):
        service = build_service()
        message = service.send(Notification("a@example.test", "hello", "body"))
        self.assertEqual(message, "email:a@example.test:hello:body")


if __name__ == "__main__":
    unittest.main()
