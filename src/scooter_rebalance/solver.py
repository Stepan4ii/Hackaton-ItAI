"""Build complete alternatives and route them over the road graph."""

from .routing import Router
from .simulation import InfeasiblePlan, Simulator, Transfer, export_results


def greedy_plan(scenario, router, mode, prefer_distance):
    balances = {key: station.available - station.target for key, station in scenario.stations.items()}
    surpluses = {key: count for key, count in balances.items() if count > 0}
    deficits = sorted((count, key) for key, count in balances.items() if count < 0)
    positions = {key: truck.node for key, truck in scenario.trucks.items()}
    times = dict.fromkeys(positions, 0.0)
    plan = {key: [] for key in positions}
    for count, destination in deficits:
        needed = -count
        goal = scenario.stations[destination].node
        while needed:
            best = None
            for origin, surplus in surpluses.items():
                if not surplus:
                    continue
                source = scenario.stations[origin].node
                loaded = router.path(source, goal, mode)
                if loaded is None:
                    continue
                for truck_id, start in positions.items():
                    empty = router.path(start, source, mode)
                    if empty is None:
                        continue
                    amount = min(needed, surplus, scenario.trucks[truck_id].capacity)
                    finish = times[truck_id] + empty.minutes + loaded.minutes
                    cost_per_scooter = (empty.km + loaded.km) / amount
                    rank = (cost_per_scooter, finish) if prefer_distance else (finish, cost_per_scooter)
                    candidate = (rank, truck_id, origin, amount, finish)
                    if best is None or candidate < best:
                        best = candidate
            if best is None:
                raise InfeasiblePlan(f"Cannot supply {destination}")
            _, truck_id, origin, amount, finish = best
            needed -= amount
            surpluses[origin] -= amount
            positions[truck_id], times[truck_id] = goal, finish
            plan[truck_id].append(Transfer(origin, destination, amount))
    return {key: tuple(transfers) for key, transfers in plan.items()}


def score(results):
    return round(sum(route.km for route in results.values()), 9), round(max(
        route.minutes for route in results.values()), 9
    )


def solve(scenario):
    router = Router(scenario)
    simulator = Simulator(scenario, router)
    best = None
    for mode in ("time", "distance"):
        for prefer_distance in (False, True):
            try:
                plan = greedy_plan(scenario, router, mode, prefer_distance)
                results = simulator.results(plan, mode)
            except InfeasiblePlan:
                continue
            if best is None or score(results) < score(best):
                best = results
    if best is None:
        raise InfeasiblePlan("No complete plan meets the deadline after road closures")
    return export_results(scenario, best)
