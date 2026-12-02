import unittest
from dataclasses import replace

from scooter_rebalance.improvement import improve

from scooter_rebalance.model import Closure, Road, Scenario, Station, Truck
from scooter_rebalance.routing import Router
from scooter_rebalance.simulation import Simulator, Transfer
from scooter_rebalance.solver import solve
from scooter_rebalance.stress import stress_test


def scenario(closure_minute):
    roads = [
        Road("AX", "A", "X", 1, 2),
        Road("XD", "X", "D", 1, 2),
        Road("XC", "X", "C", 2, 3),
        Road("CD", "C", "D", 2, 3),
        Road("DA", "D", "A", 2, 3),
    ]
    return Scenario(
        "test", "morning", 30, frozenset("AXCD"), {road.id: road for road in roads},
        {"source": Station("A", 6, 0), "target": Station("D", 144, 150)},
        {"v0": Truck("A", 10), "v1": Truck("D", 10)},
        (Closure(closure_minute, frozenset({"XD"})),),
    )


class RoutingTest(unittest.TestCase):
    def test_closure_at_edge_entry_requires_detour(self):
        case = scenario(closure_minute=2)
        solution, reroutes, report = solve(case)
        stops = solution["routes"][0]["stops"]
        self.assertEqual(stops[0]["edge_ids"], [])
        self.assertEqual(stops[1]["edge_ids"], ["AX", "XC", "CD"])
        self.assertEqual(report["makespan_minutes"], 8)
        self.assertEqual(report["distance_km"], 5)
        event, = reroutes["reroutes"]
        self.assertEqual((event["at_minute"], event["node_id"]), (2, "X"))
        self.assertEqual(event["old_edge_ids"], ["XD"])
        self.assertEqual(event["new_edge_ids"], ["XC", "CD"])

    def test_truck_finishes_road_entered_before_closure(self):
        case = scenario(closure_minute=3)
        simulator = Simulator(case, Router(case))
        route = simulator.route("v0", (Transfer("source", "target", 6),), "time")
        self.assertEqual(route.stops[1]["edge_ids"], ["AX", "XD"])
        self.assertEqual(route.minutes, 4)
        self.assertEqual(route.reroutes, [])

    def test_local_search_can_exchange_transfers_between_trucks(self):
        roads = [
            Road("AB", "A", "B", 2, 2), Road("BA", "B", "A", 2, 2),
            Road("AD", "A", "D", 1, 1), Road("BC", "B", "C", 1, 1),
        ]
        case = Scenario(
            "swap", "morning", 30, frozenset("ABCD"), {road.id: road for road in roads},
            {key: Station(key, *stock) for key, stock in {
                "A": (6, 0), "B": (6, 0), "C": (100, 106), "D": (38, 44),
            }.items()},
            {"v0": Truck("A", 10), "v1": Truck("B", 10)}, (),
        )
        plan = {"v0": (Transfer("B", "C", 6),), "v1": (Transfer("A", "D", 6),)}
        simulator = Simulator(case, Router(case))
        original = simulator.results(plan, "time")
        result = improve(simulator, plan, original, "time", max_moves=1)
        self.assertEqual(sum(route.km for route in original.values()), 6)
        self.assertEqual(sum(route.km for route in result.values()), 2)
        self.assertEqual(result["v0"].stops[1]["station_id"], "D")
        self.assertEqual(result["v1"].stops[1]["station_id"], "C")

    def test_stress_test_checks_entry_at_closure_time_and_preserves_input(self):
        case = replace(scenario(closure_minute=2), closures=())
        report = stress_test(case, at_minute=2)
        self.assertEqual(report["baseline_finish_minutes"], 4)
        self.assertEqual(report["trials"], [{
            "edge_id": "XD", "complete": True, "distance_delta_km": 3, "finish_delta_minutes": 4,
        }])
        self.assertEqual(stress_test(case, at_minute=3)["trials"], [])
        self.assertEqual(case.closures, ())

    def test_stress_test_reports_deadline_or_missing_detour(self):
        base = replace(scenario(closure_minute=2), closures=())
        for case, reason in (
            (replace(base, deadline=5), "deadline exceeded"),
            (replace(base, roads={key: road for key, road in base.roads.items() if key != "XC"}), "no open path"),
        ):
            with self.subTest(reason=reason):
                trial, = stress_test(case, at_minute=2)["trials"]
                self.assertEqual(trial["edge_id"], "XD")
                self.assertFalse(trial["complete"])
                self.assertIn(reason, trial["reason"])

    def test_stress_test_keeps_existing_closures(self):
        case = scenario(closure_minute=2)
        report = stress_test(case, at_minute=2)
        self.assertEqual(report["baseline_finish_minutes"], 8)
        self.assertEqual([trial["edge_id"] for trial in report["trials"]], ["CD", "XC"])
        self.assertTrue(all(not trial["complete"] for trial in report["trials"]))
