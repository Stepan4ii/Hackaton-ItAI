"""Build complete alternatives and route them over the road graph."""

from math import inf

from .improvement import improve, score
from .metaheuristics import simulated_annealing, tabu_search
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


def _offer_cost(results, truck_id, route, prefer_distance):
    total_km = 0.0
    makespan = 0.0
    for key, result in results.items():
        if key == truck_id:
            total_km += route.km
            makespan = max(makespan, route.minutes)
        else:
            total_km += result.km
            makespan = max(makespan, result.minutes)
    if prefer_distance:
        return round(total_km, 9), round(makespan, 9)
    return round(makespan, 9), round(total_km, 9)


def _best_insertion(scenario, simulator, transfer, plans, results, mode, prefer_distance):
    """Return the cheapest feasible insertion of a transfer across every truck and position."""
    best = None
    for truck_id, transfers in plans.items():
        if transfer.amount > scenario.trucks[truck_id].capacity:
            continue
        for position in range(len(transfers) + 1):
            candidate = transfers[:position] + (transfer,) + transfers[position:]
            try:
                route = simulator.route(truck_id, candidate, mode)
            except InfeasiblePlan:
                continue
            cost = _offer_cost(results, truck_id, route, prefer_distance)
            option = (cost, route, truck_id, position)
            if best is None or (cost, truck_id, position) < (best[0], best[2], best[3]):
                best = option
    return best


def _keep_option(options, option, limit):
    options.append(option)
    options.sort(key=lambda item: (item[0], -item[4].amount, item[2], item[5], item[4].origin))
    del options[limit:]


def _regret(options, regret_k):
    """Return the lexicographic gap from the best to the k-th option.

    The first component is the primary-objective loss. The second component is
    only populated when the k-th option ties the best on the primary objective;
    it is never traded against the first component. This matches the solver's
    distance-first ordering instead of treating a cost tuple as two independent
    scalar gaps.
    """
    if len(options) < regret_k:
        return inf, inf
    best, kth = options[0][0], options[regret_k - 1][0]
    primary_gap = kth[0] - best[0]
    if primary_gap > 0:
        return primary_gap, 0.0
    return 0.0, kth[1] - best[1]


def regret_plan(scenario, simulator, mode, prefer_distance, regret_k=2):
    """Choose the most urgent donor with Regret-k, using its best insertion."""
    if regret_k < 1:
        raise ValueError("regret_k must be positive")
    balances = {
        key: station.available - station.target
        for key, station in scenario.stations.items()
    }
    surpluses = {key: count for key, count in balances.items() if count > 0}
    needed = {key: -count for key, count in balances.items() if count < 0}
    plans = {key: () for key in scenario.trucks}
    results = {key: simulator.route(key, (), mode) for key in scenario.trucks}
    capacities = sorted({truck.capacity for truck in scenario.trucks.values()}, reverse=True)

    while needed:
        requests = []
        for destination, remaining in needed.items():
            options = []
            for origin, surplus in surpluses.items():
                # Route cost is independent of load, so enumerate only the
                # quantities implied by truck capacities; a smaller amount can
                # still win when it enables a cheaper truck or insertion.
                amounts = {min(remaining, surplus, capacity) for capacity in capacities}
                best_for_origin = None
                for amount in sorted(amounts, reverse=True):
                    if amount <= 0:
                        continue
                    transfer = Transfer(origin, destination, amount)
                    insertion = _best_insertion(
                        scenario, simulator, transfer, plans, results, mode, prefer_distance
                    )
                    if insertion is None:
                        continue
                    cost, route, truck_id, position = insertion
                    option = (cost, route, truck_id, destination, transfer, position)
                    if best_for_origin is None:
                        best_for_origin = option
                    elif (cost, -amount) < (best_for_origin[0], -best_for_origin[4].amount):
                        best_for_origin = option
                if best_for_origin is not None:
                    _keep_option(options, best_for_origin, regret_k)
            if options:
                requests.append((_regret(options, regret_k), remaining, destination, options))
        if not requests:
            raise InfeasiblePlan(f"Cannot supply {destination}")

        _, _, destination, options = max(
            requests, key=lambda item: (item[0], item[1], item[2])
        )
        _, route, truck_id, destination, transfer, position = options[0]
        plans[truck_id] = plans[truck_id][:position] + (transfer,) + plans[truck_id][position:]
        results[truck_id] = route
        needed[destination] -= transfer.amount
        surpluses[transfer.origin] -= transfer.amount
        if needed[destination] == 0:
            del needed[destination]
        if surpluses[transfer.origin] == 0:
            del surpluses[transfer.origin]

    return {key: tuple(transfers) for key, transfers in plans.items()}


def initial_plan(scenario, router, strategy="regret"):
    """Build the best of the four mode/preference combinations for one constructor."""
    simulator = Simulator(scenario, router)
    best = None
    for mode in ("time", "distance"):
        for prefer_distance in (False, True):
            try:
                if strategy == "greedy":
                    plan = greedy_plan(scenario, router, mode, prefer_distance)
                elif strategy == "regret":
                    plan = regret_plan(scenario, simulator, mode, prefer_distance)
                else:
                    raise ValueError(f"Unknown initial strategy: {strategy}")
                results = simulator.results(plan, mode)
            except InfeasiblePlan:
                continue
            if best is None or score(results) < score(best[2]):
                best = mode, plan, results, simulator
    if best is None:
        raise InfeasiblePlan("No complete initial plan meets the deadline")
    return best


def plan_routes(scenario, router, max_moves=4):
    """Choose a routing mode and a complete set of transfer assignments."""
    simulator = Simulator(scenario, router)
    best = None
    for mode in ("time", "distance"):
        for prefer_distance in (False, True):
            try:
                plan = regret_plan(scenario, simulator, mode, prefer_distance)
                results = simulator.results(plan, mode)
            except InfeasiblePlan:
                continue
            if best is None or score(results) < score(best[2]):
                best = mode, plan, results
    if best is None:
        raise InfeasiblePlan("No complete plan meets the deadline after road closures")
    mode, plan, results = best
    results = improve(simulator, plan, results, mode, max_moves)
    return mode, plan, results


def solve(
    scenario, max_moves=4, optimizer="hill-climb", initial="regret", *,
    seed=0, initial_temperature=0.01, minimum_temperature=1e-4, cooling=0.95,
    iterations_per_temperature=20, max_iterations=1000, max_evaluations=20000,
    tabu_tenure=7,
):
    """Solve a scenario with the selected constructor and optimizer."""
    if optimizer == "hill-climb":
        _, _, results = plan_routes(scenario, Router(scenario), max_moves)
        return export_results(scenario, results)
    if optimizer not in ("sa", "tabu"):
        raise ValueError(f"Unknown optimizer: {optimizer}")
    router = Router(scenario)
    mode, plan, results, simulator = initial_plan(scenario, router, initial)
    if optimizer == "sa":
        plan, _, _ = simulated_annealing(
            simulator, plan, results, mode, seed=seed,
            initial_temperature=initial_temperature,
            minimum_temperature=minimum_temperature,
            cooling=cooling,
            iterations_per_temperature=iterations_per_temperature,
            max_iterations=max_iterations,
            max_evaluations=max_evaluations,
        )
    else:
        plan, _, _ = tabu_search(
            simulator, plan, results, mode, tenure=tabu_tenure,
            max_iterations=max_iterations, max_evaluations=max_evaluations,
        )
    return export_results(scenario, simulator.results(plan, mode))
