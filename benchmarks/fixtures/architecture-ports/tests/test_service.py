import unittest

from core.entities import Notification
from core.service import NotificationService


class FakeNotifier:
    def send(self, recipient: str, subject: str, body: str) -> str:
        return f"fake:{recipient}:{subject}"


class TestService(unittest.TestCase):
    def test_service_accepts_injected_notifier(self):
        service = NotificationService(FakeNotifier())
        message = service.send(Notification("a@example.test", "hello", "body"))
        self.assertEqual(message, "fake:a@example.test:hello")


if __name__ == "__main__":
    unittest.main()
