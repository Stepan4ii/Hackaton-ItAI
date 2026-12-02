import unittest

from scooter_rebalance.model import Closure, Road, Scenario, Station, Truck
from scooter_rebalance.routing import Router
from scooter_rebalance.simulation import Simulator, Transfer
from scooter_rebalance.solver import solve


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
