import unittest

from src.model import Package
from src.registry import build_graph
from src.resolver import DependencyCycle, resolve


class TestResolver(unittest.TestCase):
    def test_dependencies_precede_dependents(self):
        graph = {"app": ("web", "db"), "web": ("core",), "db": ("core",), "core": ()}
        order = resolve(graph)
        self.assertLess(order.index("core"), order.index("web"))
        self.assertLess(order.index("core"), order.index("db"))
        self.assertLess(order.index("web"), order.index("app"))
        self.assertLess(order.index("db"), order.index("app"))

    def test_cycle_reports_the_path(self):
        with self.assertRaises(DependencyCycle) as raised:
            resolve({"a": ("b",), "b": ("c",), "c": ("a",)})
        self.assertEqual(raised.exception.path, ("a", "b", "c", "a"))

    def test_order_is_stable_when_input_is_reordered(self):
        graph = {"app": ("web", "db"), "web": ("core",), "db": ("core",), "core": ()}
        reordered = dict(reversed(list(graph.items())))
        self.assertEqual(resolve(graph), resolve(reordered))
        self.assertEqual(resolve(graph), ["core", "db", "web", "app"])

    def test_optional_dependencies_are_opt_in(self):
        packages = [Package("app", ("core",), ("docs",)), Package("core"), Package("docs")]
        self.assertEqual(build_graph(packages)["app"], ("core",))
        self.assertEqual(build_graph(packages, {"docs"})["app"], ("core", "docs"))


if __name__ == "__main__":
    unittest.main()
