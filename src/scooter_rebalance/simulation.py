"""Simulate routes against closures revealed at their event times."""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from .model import EPSILON, Scenario
from .routing import OPEN, Router


class InfeasiblePlan(ValueError):
    """A plan cannot complete all deliveries under the stated constraints."""


@dataclass(frozen=True)
class Transfer:
    origin: str
    destination: str
    amount: int


@dataclass(frozen=True)
class RouteResult:
    stops: list[dict]
    visits: list[dict]
    traversals: list[dict]
    reroutes: list[dict]
    minutes: float
    km: float


class Simulator:
    def __init__(self, scenario: Scenario, router: Router):
        self.scenario = scenario
        self.router = router
        self.closure_minutes = []
        self.closure_snapshots = [OPEN]
        for event in scenario.closures:
            self.closure_minutes.append(event.minute)
            self.closure_snapshots.append(self.closure_snapshots[-1] | event.roads)
        self.route = lru_cache(maxsize=4096)(self.route)

    def _closed_at(self, minute):
        return self.closure_snapshots[bisect_right(self.closure_minutes, minute + EPSILON)]

    def _leg(self, source, station_id, minute, mode, truck, traversals, reroutes):
        goal = self.scenario.stations[station_id].node
        remaining = ()
        driven = []
        km = 0.0
        while source != goal:
            closed = self._closed_at(minute)
            affected = closed.intersection(remaining)
            if not remaining or affected:
                path = self.router.path(source, goal, mode, closed)
                if path is None:
                    raise InfeasiblePlan(f"{truck}: no open path from {source} to {station_id}")
                if affected:
                    reroutes.append({
                        "at_minute": minute, "truck_id": truck, "node_id": source, "station_id": station_id,
                        "closed_edge_ids": sorted(affected), "old_edge_ids": list(remaining),
                        "new_edge_ids": list(path.roads),
                    })
                remaining = path.roads
            road = self.scenario.roads[remaining[0]]
            arrival = minute + road.minutes
            if arrival > self.scenario.deadline + EPSILON:
                raise InfeasiblePlan(f"{truck}: deadline exceeded on {road.id}")
            traversals.append({"edge_id": road.id, "depart_minute": minute, "arrive_minute": arrival})
            driven.append(road.id)
            remaining = remaining[1:]
            source, minute, km = road.target, arrival, km + road.km
        return minute, km, driven

    def route(self, truck_id: str, transfers: tuple[Transfer, ...], mode: str) -> RouteResult:
        truck = self.scenario.trucks[truck_id]
        source, minute, km = truck.node, 0.0, 0.0
        stops, visits, traversals, reroutes = [], [], [], []
        for transfer in transfers:
            if not 0 < transfer.amount <= truck.capacity:
                raise InfeasiblePlan(f"{truck_id}: transfer exceeds capacity")
            for station_id, action, load in (
                (transfer.origin, "pickup", transfer.amount),
                (transfer.destination, "drop", 0),
            ):
                minute, leg_km, edges = self._leg(source, station_id, minute, mode, truck_id, traversals, reroutes)
                stop = {"station_id": station_id, action: transfer.amount, "edge_ids": edges}
                stops.append(stop)
                visits.append({"station_id": station_id, action: transfer.amount,
                               "at_minute": minute, "load_after": load})
                source = self.scenario.stations[station_id].node
                km += leg_km
        return RouteResult(stops, visits, traversals, reroutes, minute, km)

    def results(self, plan, mode):
        # Pickups come exclusively from initial surpluses and drops go only to
        # deficits. The total constraint makes the order between trucks irrelevant.
        picked_up, delivered = Counter(), Counter()
        for transfers in plan.values():
            for transfer in transfers:
                picked_up[transfer.origin] += transfer.amount
                delivered[transfer.destination] += transfer.amount
        for key, station in self.scenario.stations.items():
            delta = station.available - station.target
            if picked_up[key] != max(0, delta) or delivered[key] != max(0, -delta):
                raise InfeasiblePlan(f"Transfers do not balance station {key}")
        return {key: self.route(key, plan[key], mode) for key in self.scenario.trucks}


def export_results(scenario, results):
    ordered = sorted(results.items())
    solution = {"routes": [{"truck_id": key, "stops": route.stops} for key, route in ordered]}
    reroutes = sorted((event for route in results.values() for event in route.reroutes),
                      key=lambda event: (event["at_minute"], event["truck_id"]))
    report = {
        "case_id": scenario.id, "complete": True, "unmet_target": 0,
        "distance_km": sum(route.km for route in results.values()),
        "makespan_minutes": max(route.minutes for route in results.values()),
        "reroute_count": len(reroutes),
        "routes": [{"truck_id": key, "minutes": route.minutes, "distance_km": route.km,
                    "visits": route.visits, "traversals": route.traversals} for key, route in ordered],
    }
    return solution, {"reroutes": reroutes}, report
