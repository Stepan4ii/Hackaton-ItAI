import unittest
from types import SimpleNamespace

from scooter_rebalance.model import Closure, Road, Scenario, Station, Truck
from scooter_rebalance.routing import Router
from scooter_rebalance.simulation import InfeasiblePlan, Simulator, Transfer
from scooter_rebalance.solver import _best_insertion, _regret, regret_plan


class RegretPlanTest(unittest.TestCase):
    def test_regret_2_serves_the_deficit_with_only_one_option_first(self):
        case = Scenario(
            "regret-urgent", "morning", 100, frozenset({"s1", "s2", "t1", "t2"}), {},
            {"s1": Station("s1", 10, 0), "s2": Station("s2", 10, 0),
             "t1": Station("t1", 0, 5), "t2": Station("t2", 0, 5)},
            {"v0": Truck("s1", 10)}, (),
        )

        class FakeSimulator:
            def route(self, truck_id, transfers, mode):
                if any(t.origin == "s2" and t.destination == "t2" for t in transfers):
                    raise InfeasiblePlan("no path")
                cost = sum(1 for _ in transfers)
                if transfers and transfers[0].destination == "t1":
                    cost += 100
                return SimpleNamespace(km=cost, minutes=cost)

        plan = regret_plan(case, FakeSimulator(), "time", True)

        self.assertEqual(plan["v0"][0].destination, "t2")

    def test_regret_plan_evaluates_front_and_back_insertion_positions(self):
        case = Scenario(
            "regret-position", "morning", 100, frozenset({"s", "a", "b"}), {},
            {"s": Station("s", 10, 0), "a": Station("a", 0, 5), "b": Station("b", 0, 5)},
            {"v0": Truck("s", 10)}, (),
        )

        class FakeSimulator:
            def route(self, truck_id, transfers, mode):
                cost = len(transfers)
                if transfers and transfers[0].destination == "b":
                    cost += 100
                return SimpleNamespace(km=cost, minutes=cost)

        plan = regret_plan(case, FakeSimulator(), "time", True)

        self.assertEqual([transfer.destination for transfer in plan["v0"]], ["a", "b"])

    def test_best_insertion_checks_every_truck_and_position(self):
        case = Scenario(
            "regret-insertion", "morning", 100, frozenset({"s", "d"}), {},
            {"s": Station("s", 10, 0), "d": Station("d", 0, 10)},
            {"v0": Truck("s", 10), "v1": Truck("s", 10)}, (),
        )
        transfer = Transfer("s", "d", 5)
        plans = {"v0": (Transfer("s", "d", 1),), "v1": ()}

        class FakeSimulator:
            def route(self, truck_id, transfers, mode):
                if not transfers:
                    return SimpleNamespace(km=0, minutes=0)
                if truck_id == "v0" and transfers[0].amount == 5:
                    return SimpleNamespace(km=1, minutes=1)
                if truck_id == "v0":
                    return SimpleNamespace(km=100, minutes=100)
                return SimpleNamespace(km=50, minutes=50)

        simulator = FakeSimulator()
        results = {
            "v0": simulator.route("v0", plans["v0"], "time"),
            "v1": simulator.route("v1", plans["v1"], "time"),
        }

        cost, route, truck_id, position = _best_insertion(
            case, simulator, transfer, plans, results, "time", True
        )

        self.assertEqual((truck_id, position), ("v0", 0))
        self.assertEqual(cost, (1, 1))
        self.assertEqual(route.km, 1)

    def test_regret_does_not_subtract_secondary_gap_when_primary_differs(self):
        options = [
            ((10.0, 100.0),),
            ((11.0, 0.0),),
            ((10.0, 150.0),),
        ]

        self.assertEqual(_regret(options[:2], 2), (1.0, 0.0))
        self.assertEqual(_regret([options[0], options[2]], 2), (0.0, 50.0))

    def test_regret_plan_uses_capacity_sized_quantity_when_it_is_cheaper(self):
        case = Scenario(
            "regret-quantity", "morning", 100, frozenset({"s", "d"}), {},
            {"s": Station("s", 10, 0), "d": Station("d", 0, 10)},
            {"v0": Truck("s", 10), "v1": Truck("s", 5)}, (),
        )

        class FakeSimulator:
            def route(self, truck_id, transfers, mode):
                if not transfers:
                    return SimpleNamespace(km=0, minutes=0)
                if any(transfer.amount > 5 for transfer in transfers):
                    return SimpleNamespace(km=100, minutes=100)
                if truck_id == "v1":
                    return SimpleNamespace(km=1, minutes=1)
                return SimpleNamespace(km=50, minutes=50)

        plan = regret_plan(case, FakeSimulator(), "time", True)
        transfers = [transfer for route in plan.values() for transfer in route]

        self.assertEqual(transfers[0].amount, 5)
        self.assertEqual(sum(transfer.amount for transfer in transfers), 10)
        self.assertEqual(plan["v1"][0].amount, 5)

    def test_regret_plan_respects_truck_capacity_and_balances_stock(self):
        case = Scenario(
            "regret-capacity", "morning", 100, frozenset({"a", "b"}),
            {"ab": Road("ab", "a", "b", 1, 1), "ba": Road("ba", "b", "a", 1, 1)},
            {"a": Station("a", 7, 0), "b": Station("b", 0, 7)},
            {"v0": Truck("a", 3), "v1": Truck("b", 3)}, (),
        )
        simulator = Simulator(case, Router(case))

        plan = regret_plan(case, simulator, "time", True)
        transfers = [transfer for route in plan.values() for transfer in route]

        self.assertEqual(sum(transfer.amount for transfer in transfers), 7)
        self.assertLessEqual(max(transfer.amount for transfer in transfers), 3)
        simulator.results(plan, "time")

    def test_regret_plan_keeps_closures_feasible(self):
        roads = [
            Road("ax", "a", "x", 1, 2), Road("xd", "x", "d", 1, 2),
            Road("xc", "x", "c", 2, 3), Road("cd", "c", "d", 2, 3),
            Road("da", "d", "a", 2, 3),
        ]
        case = Scenario(
            "regret-closure", "morning", 30, frozenset("axcd"), {road.id: road for road in roads},
            {"source": Station("a", 6, 0), "target": Station("d", 144, 150)},
            {"v0": Truck("a", 10), "v1": Truck("d", 10)},
            (Closure(2, frozenset({"xd"})),),
        )
        simulator = Simulator(case, Router(case))

        plan = regret_plan(case, simulator, "time", True)
        results = simulator.results(plan, "time")

        self.assertTrue(any(result.reroutes for result in results.values()))

    def test_regret_plan_rejects_nonpositive_k(self):
        case = Scenario(
            "regret-k", "morning", 100, frozenset({"a", "b"}), {},
            {"a": Station("a", 1, 0), "b": Station("b", 0, 1)},
            {"v0": Truck("a", 10)}, (),
        )
        with self.assertRaises(ValueError):
            regret_plan(case, None, "time", True, regret_k=0)


if __name__ == "__main__":
    unittest.main()
