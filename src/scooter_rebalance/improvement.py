"""Hill climbing over capacity-safe transfer sequences."""

from itertools import combinations

from .simulation import InfeasiblePlan


def score(results):
    return (
        round(sum(route.km for route in results.values()), 9),
        round(max(route.minutes for route in results.values()), 9),
    )


def _neighbours(plan):
    truck_ids = sorted(plan)
    for source in truck_ids:
        original = plan[source]
        for index, transfer in enumerate(original):
            shortened = original[:index] + original[index + 1:]
            for destination in truck_ids:
                receiving = shortened if destination == source else plan[destination]
                for insertion in range(len(receiving) + 1):
                    if destination == source and insertion == index:
                        continue
                    extended = receiving[:insertion] + (transfer,) + receiving[insertion:]
                    if destination == source:
                        yield {source: extended}
                    else:
                        yield {source: shortened, destination: extended}

    for first, second in combinations(truck_ids, 2):
        left, right = plan[first], plan[second]
        for i, first_transfer in enumerate(left):
            for j, second_transfer in enumerate(right):
                if first_transfer != second_transfer:
                    yield {
                        first: left[:i] + (second_transfer,) + left[i + 1:],
                        second: right[:j] + (first_transfer,) + right[j + 1:],
                    }


def improve(simulator, plan, results, mode, max_moves):
    best_score = score(results)
    for _ in range(max_moves):
        best_changes = None
        for changes in _neighbours(plan):
            try:
                updated = {key: simulator.route(key, route, mode) for key, route in changes.items()}
            except InfeasiblePlan:
                continue
            proposed = {**results, **updated}
            proposed_score = score(proposed)
            if proposed_score < best_score:
                best_changes, best_results, best_score = changes, proposed, proposed_score
        if best_changes is None:
            break
        plan.update(best_changes)
        results = best_results
    return results
