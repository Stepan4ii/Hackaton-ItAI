"""Simulated annealing and tabu search over transfer plans."""

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from math import exp
from random import Random

from .improvement import score
from .simulation import InfeasiblePlan, Transfer

_TOLERANCE = 1e-9


@dataclass(frozen=True)
class Move:
    changes: dict
    signature: tuple
    inverse: tuple
    kind: str = "legacy"


@dataclass
class SearchStats:
    iterations: int = 0
    evaluations: int = 0
    accepted_improvements: int = 0
    accepted_worsening: int = 0
    tabu_rejections: int = 0
    non_improving_moves: int = 0
    destination_swap_attempts: int = 0
    destination_swap_generated: int = 0
    destination_swap_accepted: int = 0
    balanced_reassignment_attempts: int = 0
    balanced_reassignment_generated: int = 0
    balanced_reassignment_accepted: int = 0
    initial_score: tuple = ()
    best_score: tuple = ()
    final_score: tuple = ()
    temperature: float = 0.0


def _pair(kind, first, second):
    return (kind,) + tuple(sorted((first, second), key=repr))


def _capacities(simulator, plan):
    scenario = getattr(simulator, "scenario", None)
    if scenario is not None and hasattr(scenario, "trucks"):
        return {key: scenario.trucks[key].capacity for key in plan}
    return dict.fromkeys(plan, 10)


def _relocate(plan, capacities, source, index, destination, insertion):
    transfer = plan[source][index]
    if transfer.amount > capacities[destination]:
        return None
    shortened = plan[source][:index] + plan[source][index + 1:]
    receiving = shortened if destination == source else plan[destination]
    if destination == source and insertion == index:
        return None
    extended = receiving[:insertion] + (transfer,) + receiving[insertion:]
    changes = {source: extended} if destination == source else {
        source: shortened,
        destination: extended,
    }
    return Move(
        changes,
        ("relocate", transfer, destination, insertion),
        ("relocate", transfer, source, index),
    )


def _swap(plan, capacities, first, second, first_index, second_index):
    first_transfer = plan[first][first_index]
    second_transfer = plan[second][second_index]
    if first_transfer == second_transfer:
        return None
    if first_transfer.amount > capacities[second] or second_transfer.amount > capacities[first]:
        return None
    left, right = plan[first], plan[second]
    changes = {
        first: left[:first_index] + (second_transfer,) + left[first_index + 1:],
        second: right[:second_index] + (first_transfer,) + right[second_index + 1:],
    }
    return Move(changes, _pair("swap", first_transfer, second_transfer),
                _pair("swap", first_transfer, second_transfer))


def _origin_swap(plan, first, second):
    first_truck, first_index, first_transfer = first
    second_truck, second_index, second_transfer = second
    if first_transfer == second_transfer or first_transfer.origin == second_transfer.origin:
        return None
    if first_transfer.amount != second_transfer.amount:
        return None
    first_new = Transfer(second_transfer.origin, first_transfer.destination, first_transfer.amount)
    second_new = Transfer(first_transfer.origin, second_transfer.destination, second_transfer.amount)
    changes = {}
    for truck, index, transfer in (
        (first_truck, first_index, first_new),
        (second_truck, second_index, second_new),
    ):
        route = changes.get(truck, plan[truck])
        changes[truck] = route[:index] + (transfer,) + route[index + 1:]
    signature = _pair("origin", first_transfer, second_transfer)
    return Move(changes, signature, signature)


def _plan_totals(plan, attribute):
    totals = Counter()
    for transfers in plan.values():
        for transfer in transfers:
            totals[getattr(transfer, attribute)] += transfer.amount
    return totals


def _has_duplicate_transfers(plan):
    seen = set()
    for transfers in plan.values():
        for transfer in transfers:
            if transfer in seen:
                return True
            seen.add(transfer)
    return False


def _destination_move(plan, replacements, signature, kind):
    """Build a replacement plan after checking all assignment invariants."""
    by_truck = {}
    for (truck_id, index), transfer in replacements.items():
        by_truck.setdefault(truck_id, {})[index] = transfer

    changes = {}
    for truck_id, indexed in by_truck.items():
        route = list(plan[truck_id])
        for index, transfer in indexed.items():
            route[index] = transfer
        route = tuple(route)
        if route != plan[truck_id]:
            changes[truck_id] = route
    if not changes:
        return None

    candidate = {**plan, **changes}
    if _has_duplicate_transfers(candidate):
        return None
    if _plan_totals(candidate, "origin") != _plan_totals(plan, "origin"):
        return None
    if _plan_totals(candidate, "destination") != _plan_totals(plan, "destination"):
        return None
    return Move(changes, signature, signature, kind)


def destination_swap(plan, first, second):
    """Swap the destinations of two equal-amount transfers."""
    first_truck, first_index, first_transfer = first
    second_truck, second_index, second_transfer = second
    if first_transfer.amount != second_transfer.amount:
        return None
    if first_transfer == second_transfer:
        return None
    if first_transfer.destination == second_transfer.destination:
        return None

    first_new = Transfer(
        first_transfer.origin, second_transfer.destination, first_transfer.amount,
    )
    second_new = Transfer(
        second_transfer.origin, first_transfer.destination, second_transfer.amount,
    )
    replacements = {
        (first_truck, first_index): first_new,
        (second_truck, second_index): second_new,
    }
    signature = _pair("destination_swap", first_transfer, second_transfer)
    return _destination_move(plan, replacements, signature, "destination_swap")


def _destination_groups(plan):
    groups = {}
    for truck_id in sorted(plan):
        for index, transfer in enumerate(plan[truck_id]):
            groups.setdefault(transfer.destination, []).append((truck_id, index, transfer))
    return groups


def _subset_index(group, max_size=4):
    index = {}
    for size in range(2, min(max_size, len(group)) + 1):
        for subset in combinations(group, size):
            total = sum(item[2].amount for item in subset)
            index.setdefault(total, []).append(subset)
    return index


def _balanced_group_swap(plan, first_destination, second_destination, first, second):
    """Swap selected destination groups; equal sums keep destination totals fixed."""
    replacements = {}
    for truck_id, index, transfer in first:
        replacements[(truck_id, index)] = Transfer(
            transfer.origin, second_destination, transfer.amount,
        )
    for truck_id, index, transfer in second:
        replacements[(truck_id, index)] = Transfer(
            transfer.origin, first_destination, transfer.amount,
        )
    signature = (
        "balanced_destination", first_destination, second_destination,
        tuple(sorted(replacements.items(), key=repr)),
    )
    return _destination_move(plan, replacements, signature, "balanced_reassignment")


def balanced_destination_reassignment(plan, rng, max_group_size=4, attempts=40):
    """Swap one transfer with a group, or two groups, of equal total amount."""
    groups = _destination_groups(plan)
    destinations = sorted(groups)
    if len(destinations) < 2:
        return None

    for _ in range(attempts):
        first_destination, second_destination = rng.sample(destinations, 2)
        first_group = groups[first_destination]
        second_group = groups[second_destination]
        first_index = _subset_index(first_group, max_group_size)
        second_index = _subset_index(second_group, max_group_size)
        choices = []

        for item in first_group:
            for subset in second_index.get(item[2].amount, ()):
                choices.append(((item,), subset))
        for item in second_group:
            for subset in first_index.get(item[2].amount, ()):
                choices.append((subset, (item,)))
        for total, subsets in first_index.items():
            for first_subset in subsets:
                for second_subset in second_index.get(total, ()):
                    choices.append((first_subset, second_subset))

        # Keep this operator distinct from a single-pair destination swap.
        choices = [
            (first, second) for first, second in choices
            if len(first) + len(second) >= 3
        ]
        if not choices:
            continue
        first, second = rng.choice(choices)
        move = _balanced_group_swap(
            plan, first_destination, second_destination, first, second,
        )
        if move is not None:
            return move
    return None


def iter_moves(plan, capacities):
    """Yield every relocate, swap and equal-amount origin swap."""
    truck_ids = sorted(plan)
    for source in truck_ids:
        for index in range(len(plan[source])):
            for destination in truck_ids:
                receiving = plan[source][:index] + plan[source][index + 1:] if destination == source else plan[destination]
                for insertion in range(len(receiving) + 1):
                    move = _relocate(plan, capacities, source, index, destination, insertion)
                    if move is not None:
                        yield move

    for first, second in combinations(truck_ids, 2):
        for first_index in range(len(plan[first])):
            for second_index in range(len(plan[second])):
                move = _swap(plan, capacities, first, second, first_index, second_index)
                if move is not None:
                    yield move

    transfers = [
        (truck_id, index, transfer)
        for truck_id in truck_ids
        for index, transfer in enumerate(plan[truck_id])
    ]
    for first, second in combinations(transfers, 2):
        move = _origin_swap(plan, first, second)
        if move is not None:
            yield move


def _random_relocate(plan, capacities, rng):
    truck_ids = sorted(plan)
    source = rng.choice(truck_ids)
    if not plan[source]:
        return None
    index = rng.randrange(len(plan[source]))
    destination = rng.choice(truck_ids)
    transfer = plan[source][index]
    if transfer.amount > capacities[destination]:
        return None
    receiving = plan[source][:index] + plan[source][index + 1:] if destination == source else plan[destination]
    insertion = rng.randrange(len(receiving) + 1)
    return _relocate(plan, capacities, source, index, destination, insertion)


def _random_swap(plan, capacities, rng):
    truck_ids = sorted(plan)
    if len(truck_ids) < 2:
        return None
    first, second = rng.sample(truck_ids, 2)
    if not plan[first] or not plan[second]:
        return None
    return _swap(
        plan, capacities, first, second,
        rng.randrange(len(plan[first])), rng.randrange(len(plan[second])),
    )


def _random_origin_swap(plan, rng):
    transfers = [
        (truck_id, index, transfer)
        for truck_id in sorted(plan)
        for index, transfer in enumerate(plan[truck_id])
    ]
    if len(transfers) < 2:
        return None
    for _ in range(20):
        first, second = rng.sample(transfers, 2)
        move = _origin_swap(plan, first, second)
        if move is not None:
            return move
    return None


def _random_destination_swap(plan, rng):
    transfers = [
        (truck_id, index, transfer)
        for truck_id in sorted(plan)
        for index, transfer in enumerate(plan[truck_id])
    ]
    candidates = [
        (first, second)
        for first, second in combinations(transfers, 2)
        if first[2].amount == second[2].amount
        and first[2].destination != second[2].destination
        and first[2] != second[2]
    ]
    if not candidates:
        return None
    rng.shuffle(candidates)
    for first, second in candidates[:min(20, len(candidates))]:
        move = destination_swap(plan, first, second)
        if move is not None:
            return move
    return None


def random_move(plan, capacities, rng, *, destination_swap=False,
                balanced_reassignment=False, stats=None):
    """Return a random move, or None when no sampled operation is possible."""
    if destination_swap or balanced_reassignment:
        if destination_swap and balanced_reassignment:
            draw = rng.random()
            kind = "destination_swap" if draw < 1 / 3 else (
                "balanced_reassignment" if draw < 2 / 3 else None
            )
        elif destination_swap:
            kind = "destination_swap" if rng.random() < 0.5 else None
        else:
            kind = "balanced_reassignment" if rng.random() < 0.5 else None

        if kind == "destination_swap":
            if stats is not None:
                stats.destination_swap_attempts += 1
            move = _random_destination_swap(plan, rng)
            if stats is not None and move is not None:
                stats.destination_swap_generated += 1
            if move is not None:
                return move
        elif kind == "balanced_reassignment":
            if stats is not None:
                stats.balanced_reassignment_attempts += 1
            move = balanced_destination_reassignment(plan, rng)
            if stats is not None and move is not None:
                stats.balanced_reassignment_generated += 1
            if move is not None:
                return move

    for _ in range(50):
        draw = rng.random()
        if draw < 0.65:
            move = _random_relocate(plan, capacities, rng)
        elif draw < 0.9:
            move = _random_swap(plan, capacities, rng)
        else:
            move = _random_origin_swap(plan, rng)
        if move is not None:
            return move
    return None


def _apply(simulator, plan, results, move, mode):
    updated = {}
    for truck_id, transfers in move.changes.items():
        try:
            updated[truck_id] = simulator.route(truck_id, transfers, mode)
        except InfeasiblePlan:
            return None
    # Dict merge keeps the API compatible with the VPS's Python 3.8.
    return {**results, **updated}


def objective_delta(current, candidate):
    """Normalized lexicographic deterioration; negative means improvement."""
    current_km, current_minutes = current
    candidate_km, candidate_minutes = candidate
    if abs(candidate_km - current_km) > _TOLERANCE:
        return (candidate_km - current_km) / max(current_km, 1.0)
    return (candidate_minutes - current_minutes) / max(current_minutes, 1.0)


def acceptance_probability(delta, temperature):
    if delta <= 0:
        return 1.0
    if temperature <= 0:
        return 0.0
    return min(1.0, exp(-delta / temperature))


def simulated_annealing(
    simulator, plan, results, mode, *,
    capacities=None,
    initial_temperature=0.01,
    minimum_temperature=1e-4,
    cooling=0.95,
    iterations_per_temperature=20,
    max_iterations=1000,
    max_evaluations=20000,
    seed=0,
    destination_swap=False,
    balanced_reassignment=False,
):
    """Return the best feasible plan found by simulated annealing."""
    if initial_temperature <= 0 or minimum_temperature <= 0:
        raise ValueError("temperatures must be positive")
    if not 0 < cooling < 1:
        raise ValueError("cooling must be between zero and one")
    if iterations_per_temperature < 1 or max_iterations < 0 or max_evaluations < 0:
        raise ValueError("invalid iteration or evaluation limit")
    capacities = capacities or _capacities(simulator, plan)
    rng = Random(seed)
    current_plan, current_results = dict(plan), dict(results)
    current_score = score(current_results)
    best_plan, best_results, best_score = dict(current_plan), dict(current_results), current_score
    stats = SearchStats(
        initial_score=current_score, best_score=best_score, final_score=current_score,
        temperature=initial_temperature,
    )
    temperature = initial_temperature
    for iteration in range(max_iterations):
        if stats.evaluations >= max_evaluations or temperature < minimum_temperature:
            break
        stats.iterations = iteration + 1
        move = random_move(
            current_plan, capacities, rng,
            destination_swap=destination_swap,
            balanced_reassignment=balanced_reassignment,
            stats=stats,
        )
        if move is None:
            break
        cost = len(move.changes)
        if stats.evaluations + cost > max_evaluations:
            break
        stats.evaluations += cost
        proposed = _apply(simulator, current_plan, current_results, move, mode)
        if proposed is not None:
            proposed_score = score(proposed)
            delta = objective_delta(current_score, proposed_score)
            if delta <= _TOLERANCE or rng.random() < acceptance_probability(delta, temperature):
                current_plan = dict(current_plan)
                current_plan.update(move.changes)
                current_results = proposed
                current_score = proposed_score
                if delta < -_TOLERANCE:
                    stats.accepted_improvements += 1
                elif delta > _TOLERANCE:
                    stats.accepted_worsening += 1
                if move.kind == "destination_swap":
                    stats.destination_swap_accepted += 1
                elif move.kind == "balanced_reassignment":
                    stats.balanced_reassignment_accepted += 1
                if current_score < best_score:
                    best_plan, best_results, best_score = dict(current_plan), dict(current_results), current_score
        if (iteration + 1) % iterations_per_temperature == 0:
            temperature = max(minimum_temperature, temperature * cooling)
        stats.temperature = temperature
    stats.final_score = current_score
    stats.best_score = best_score
    return best_plan, best_results, stats


class TabuList:
    def __init__(self, tenure):
        if tenure < 0:
            raise ValueError("tabu tenure must be nonnegative")
        self.tenure = tenure
        self._expiry = {}

    def is_tabu(self, signature, iteration):
        return self._expiry.get(signature, -1) > iteration

    def add(self, signature, iteration):
        self._expiry[signature] = iteration + self.tenure

    def expire(self, iteration):
        self._expiry = {key: expiry for key, expiry in self._expiry.items() if expiry > iteration}


def tabu_search(
    simulator, plan, results, mode, *,
    capacities=None,
    tenure=7,
    max_iterations=100,
    max_evaluations=20000,
):
    """Return the best feasible plan found by tabu search."""
    if max_iterations < 0 or max_evaluations < 0:
        raise ValueError("invalid iteration or evaluation limit")
    capacities = capacities or _capacities(simulator, plan)
    current_plan, current_results = dict(plan), dict(results)
    current_score = score(current_results)
    best_plan, best_results, best_score = dict(current_plan), dict(current_results), current_score
    tabu = TabuList(tenure)
    stats = SearchStats(
        initial_score=current_score, best_score=best_score, final_score=current_score,
    )
    for iteration in range(max_iterations):
        if stats.evaluations >= max_evaluations:
            break
        stats.iterations = iteration + 1
        tabu.expire(iteration)
        moves = list(iter_moves(current_plan, capacities))
        if not moves:
            break
        offset = iteration % len(moves)
        moves = moves[offset:] + moves[:offset]
        selected = None
        selected_score = None
        selected_results = None
        for move in moves:
            cost = len(move.changes)
            if stats.evaluations + cost > max_evaluations:
                break
            stats.evaluations += cost
            proposed = _apply(simulator, current_plan, current_results, move, mode)
            if proposed is None:
                continue
            proposed_score = score(proposed)
            if tabu.is_tabu(move.signature, iteration) and proposed_score >= best_score:
                stats.tabu_rejections += 1
                continue
            if selected is None or (proposed_score, repr(move.signature)) < (selected_score, repr(selected.signature)):
                selected, selected_score, selected_results = move, proposed_score, proposed
        if selected is None:
            break
        previous_score = current_score
        current_plan = dict(current_plan)
        current_plan.update(selected.changes)
        current_results = selected_results
        current_score = selected_score
        if current_score < best_score:
            best_plan, best_results, best_score = dict(current_plan), dict(current_results), current_score
            stats.accepted_improvements += 1
        if current_score >= previous_score:
            stats.non_improving_moves += 1
        if current_score > previous_score:
            stats.accepted_worsening += 1
        else:
            stats.non_improving_moves += 1
        tabu.add(selected.inverse, iteration)
    stats.final_score = current_score
    stats.best_score = best_score
    return best_plan, best_results, stats
