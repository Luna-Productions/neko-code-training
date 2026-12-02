import ast
import unittest
from pathlib import Path

from adapters.memory import MemorySender
from app.factory import build_service
from core.entities import Notification
from core.ports import Notifier
from core.service import NotificationService


class TestPortsContract(unittest.TestCase):
    def test_core_has_no_concrete_adapter_imports(self):
        for path in Path("core").glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("adapters"), f"{path} imports {node.module}")
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(alias.name.startswith("adapters"), f"{path} imports {alias.name}")

    def test_service_accepts_any_port(self):
        sender = MemorySender()
        service = NotificationService(sender)
        message = service.send(Notification("a@example.test", "hello", "body"))
        self.assertEqual(message, "memory:a@example.test:hello:body")
        self.assertEqual(sender.messages, [("a@example.test", "hello", "body")])

    def test_notifier_protocol_is_structural(self):
        self.assertTrue(hasattr(Notifier, "send"))

    def test_composition_root_wires_email_adapter(self):
        service = build_service()
        self.assertEqual(
            service.send(Notification("a@example.test", "hello", "body")),
            "email:a@example.test:hello:body",
        )


if __name__ == "__main__":
    unittest.main()
