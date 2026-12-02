"""Read and validate a benchmarks_v2 scenario."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

PERIOD_WINDOWS = {"morning": 180, "daytime": 420, "evening": 300, "night": 540}
EPSILON = 1e-9


@dataclass(frozen=True)
class Road:
    id: str
    source: str
    target: str
    km: float
    minutes: float


@dataclass(frozen=True)
class Station:
    node: str
    available: int
    target: int


@dataclass(frozen=True)
class Truck:
    node: str
    capacity: int


@dataclass(frozen=True)
class Closure:
    minute: float
    roads: frozenset[str]


@dataclass(frozen=True)
class Scenario:
    id: str
    period: str
    deadline: float
    nodes: frozenset[str]
    roads: dict[str, Road]
    stations: dict[str, Station]
    trucks: dict[str, Truck]
    closures: tuple[Closure, ...]


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _by_id(records: list[dict]) -> dict[str, dict]:
    result = {}
    for record in records:
        key = record["id"]
        _check(isinstance(key, str) and bool(key) and key not in result, f"Invalid or duplicate ID: {key}")
        result[key] = record
    return result


def _positive_number(value: object) -> bool:
    return type(value) in (float, int) and isfinite(value) and value > 0


def parse_case(data: dict) -> Scenario:
    _check(data["version"] == 2 and data["distance_model"] == "weighted_graph", "Expected a v2 weighted graph")
    period = data["period"]
    _check(period in PERIOD_WINDOWS and data["day_type"] == "weekday", "Expected a valid weekday period")
    deadline = data["deadline_minutes"]
    _check(_positive_number(deadline) and deadline <= PERIOD_WINDOWS[period], "Invalid deadline")
    nodes = frozenset(_by_id(data["nodes"]))

    roads = {}
    for key, record in _by_id(data["edges"]).items():
        source, target = record["from"], record["to"]
        times, km = record["travel_minutes"], record["distance_km"]
        _check(source in nodes and target in nodes and source != target, f"Invalid endpoints: {key}")
        _check(_positive_number(km), f"Invalid distance: {key}")
        _check(times.keys() == PERIOD_WINDOWS.keys() and all(map(_positive_number, times.values())),
               f"Invalid period travel times: {key}")
        roads[key] = Road(key, source, target, km, times[period])

    stations = {}
    for key, record in _by_id(data["stations"]).items():
        node, available, target = record["node_id"], record["available"], record["target"]
        _check(node in nodes, f"Unknown station node: {key}")
        _check(all(type(count) is int and count >= 0 for count in (available, target)), f"Invalid stock: {key}")
        stations[key] = Station(node, available, target)
    stock = sum(station.available for station in stations.values())
    _check(150 <= stock <= 200 and stock == sum(station.target for station in stations.values()),
           "Expected 150–200 scooters and equal current and target totals")

    trucks = {}
    for key, record in _by_id(data["trucks"]).items():
        node, capacity = record["start_node_id"], record["capacity"]
        _check(node in nodes and capacity == 10 and record["initial_load"] == 0,
               f"Expected an empty ten-scooter truck at a known node: {key}")
        trucks[key] = Truck(node, capacity)
    _check(2 <= len(trucks) <= 5, "Expected two to five trucks")

    closures = []
    for event in data["events"]:
        minute, road_ids = event["at_minute"], event["edge_ids"]
        closed = frozenset(road_ids)
        _check(_positive_number(minute) and minute < deadline, "Invalid closure time")
        _check(closed and len(closed) == len(road_ids) and closed <= roads.keys(), "Invalid closure roads")
        closures.append(Closure(minute, closed))

    return Scenario(data["id"], period, deadline, nodes, roads, stations, trucks,
                    tuple(sorted(closures, key=lambda event: event.minute)))
