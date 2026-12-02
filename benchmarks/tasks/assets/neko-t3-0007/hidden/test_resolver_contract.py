import unittest

from src.resolver import DependencyCycle, resolve


class TestResolverContract(unittest.TestCase):
    def test_self_cycle_reports_the_node_twice(self):
        with self.assertRaises(DependencyCycle) as raised:
            resolve({"a": ("a",)})
        self.assertEqual(raised.exception.path, ("a", "a"))

    def test_diamond_is_dependency_first_and_deterministic(self):
        graph = {"app": ("web", "db"), "web": ("core",), "db": ("core",), "core": ()}
        self.assertEqual(resolve(graph), ["core", "db", "web", "app"])

    def test_duplicate_edges_do_not_duplicate_nodes(self):
        self.assertEqual(resolve({"app": ("core", "core"), "core": ()}), ["core", "app"])

    def test_missing_dependency_is_still_ordered_first(self):
        self.assertEqual(resolve({"app": ("missing",)}), ["missing", "app"])

    def test_cycle_through_a_shared_dependency_is_rejected(self):
        with self.assertRaises(DependencyCycle):
            resolve({"app": ("web", "db"), "web": ("core",), "db": ("core",), "core": ("app",)})


if __name__ == "__main__":
    unittest.main()
