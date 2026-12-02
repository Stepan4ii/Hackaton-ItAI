"""A* search with admissible lower bounds from the unblocked graph."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush
from math import inf

from .model import Scenario

OPEN = frozenset()


@dataclass(frozen=True)
class Path:
    roads: tuple[str, ...]
    minutes: float
    km: float


class Router:
    def __init__(self, scenario: Scenario):
        self.outgoing = defaultdict(list)
        self.incoming = defaultdict(list)
        for road in scenario.roads.values():
            self.outgoing[road.source].append(road)
            self.incoming[road.target].append(road)
        self._lower_bounds = lru_cache(maxsize=None)(self._lower_bounds)
        self.path = lru_cache(maxsize=16384)(self.path)

    @staticmethod
    def _cost(road, mode):
        if mode == "distance":
            return road.km, road.minutes
        return road.minutes, road.km

    def _lower_bounds(self, goal, mode):
        bounds = {goal: 0.0}
        queue = [(0.0, goal)]
        while queue:
            length, node = heappop(queue)
            if length != bounds[node]:
                continue
            for road in self.incoming[node]:
                next_length = length + self._cost(road, mode)[0]
                if next_length < bounds.get(road.source, inf):
                    bounds[road.source] = next_length
                    heappush(queue, (next_length, road.source))
        return bounds

    def path(self, source, goal, mode="time", closed=OPEN):
        if source == goal:
            return Path((), 0.0, 0.0)
        lower = self._lower_bounds(goal, mode)
        if source not in lower:
            return None

        costs = {source: (0.0, 0.0)}
        previous = {}
        queue = [(lower[source], 0.0, 0.0, source)]
        while queue:
            _, cost, secondary, node = heappop(queue)
            if costs[node] != (cost, secondary):
                continue
            if node == goal:
                roads = []
                while node != source:
                    road = previous[node]
                    roads.append(road.id)
                    node = road.source
                minutes, km = (secondary, cost) if mode == "distance" else (cost, secondary)
                return Path(tuple(reversed(roads)), minutes, km)

            for road in self.outgoing[node]:
                if road.id in closed or road.target not in lower:
                    continue
                primary_weight, secondary_weight = self._cost(road, mode)
                new_cost = cost + primary_weight, secondary + secondary_weight
                if new_cost < costs.get(road.target, (inf, inf)):
                    costs[road.target] = new_cost
                    previous[road.target] = road
                    heappush(queue, (new_cost[0] + lower[road.target], *new_cost, road.target))
        return None
