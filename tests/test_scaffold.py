import importlib
import unittest


class ScaffoldTest(unittest.TestCase):
    def test_package_is_importable(self):
        package = importlib.import_module("scooter_rebalance")
        self.assertEqual(package.__name__, "scooter_rebalance")
