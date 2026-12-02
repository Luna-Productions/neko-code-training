import ast
import unittest
from pathlib import Path


class TestArchitecture(unittest.TestCase):
    def test_core_does_not_import_concrete_adapters(self):
        core = Path("core")
        for path in core.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("adapters"), f"{path} imports {node.module}")
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(alias.name.startswith("adapters"), f"{path} imports {alias.name}")


if __name__ == "__main__":
    unittest.main()
