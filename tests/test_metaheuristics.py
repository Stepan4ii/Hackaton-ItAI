"""Focused tests for the shared neighborhood, SA and tabu search."""

import unittest
from collections import Counter
from math import exp
from random import Random
from types import SimpleNamespace

from scooter_rebalance.improvement import score
from scooter_rebalance.metaheuristics import (
    TabuList,
    _apply,
    acceptance_probability,
    balanced_destination_reassignment,
    destination_swap,
    iter_moves,
    objective_delta,
    random_move,
    simulated_annealing,
    tabu_search,
)
from scooter_rebalance.model import Road, Scenario, Station, Truck
from scooter_rebalance.routing import Router
from scooter_rebalance.simulation import InfeasiblePlan, Simulator, Transfer


def _result(km):
    return SimpleNamespace(km=km, minutes=km)


class FakeSimulator:
    def __init__(self, route_km, fails=False):
        self.scenario = SimpleNamespace(
            trucks={"v0": SimpleNamespace(capacity=10), "v1": SimpleNamespace(capacity=10)}
        )
        self._route_km = route_km
        self._fails = fails
        self.calls = 0

    def route(self, truck_id, transfers, mode):
        self.calls += 1
        if self._fails:
            raise InfeasiblePlan("fake")
        return _result(self._route_km(truck_id, transfers))


def two_truck_plan():
    return {
        "v0": (Transfer("A", "C", 1), Transfer("B", "D", 1)),
        "v1": (),
    }


def two_truck_results(km=1.0):
    return {"v0": _result(km), "v1": _result(0.0)}


class ObjectiveTests(unittest.TestCase):
    def test_distance_has_priority_over_makespan(self):
        self.assertGreater(objective_delta((10, 10), (11, 1)), 0)
        self.assertLess(objective_delta((10, 10), (9, 100)), 0)

    def test_makespan_only_breaks_distance_ties(self):
        self.assertGreater(objective_delta((10, 10), (10, 11)), 0)
        self.assertLess(objective_delta((10, 10), (10, 9)), 0)
        self.assertEqual(objective_delta((10, 10), (10, 10)), 0)

    def test_acceptance_probability_is_stable(self):
        self.assertEqual(acceptance_probability(0, 0), 1.0)
        self.assertEqual(acceptance_probability(0.1, 0), 0.0)
        self.assertAlmostEqual(acceptance_probability(0.1, 0.1), exp(-1))
        self.assertGreater(acceptance_probability(0.1, 1), acceptance_probability(0.1, 0.1))





def _totals(plan, attribute):
    totals = Counter()
    for transfers in plan.values():
        for transfer in transfers:
            totals[getattr(transfer, attribute)] += transfer.amount
    return totals


class DestinationNeighborhoodTests(unittest.TestCase):
    def scenario(self, a_stock=7, b_stock=3):
        nodes = frozenset("ABCD")
        roads = {
            f"{source}{target}": Road(f"{source}{target}", source, target, 1.0, 1.0)
            for source in nodes for target in nodes if source != target
        }
        stations = {
            "A": Station("A", a_stock, 0), "B": Station("B", b_stock, 0),
            "C": Station("C", 0, 5), "D": Station("D", 0, 5),
        }
        return Scenario(
            "operators", "morning", 60.0, nodes, roads, stations,
            {"v0": Truck("A", 10), "v1": Truck("B", 10)}, (),
        )

    def swap_plan(self):
        return {
            "v0": (
                Transfer("A", "C", 2), Transfer("B", "D", 2),
                Transfer("A", "D", 3), Transfer("B", "C", 3),
            ),
            "v1": (),
        }

    def compound_plan(self):
        return {
            "v0": (
                Transfer("A", "C", 2), Transfer("B", "C", 3),
                Transfer("A", "D", 5),
            ),
            "v1": (),
        }

    def test_destination_swap_preserves_origin_and_destination_totals(self):
        plan = self.swap_plan()
        move = destination_swap(plan, ("v0", 0, plan["v0"][0]), ("v0", 1, plan["v0"][1]))
        self.assertIsNotNone(move)
        self.assertEqual(move.kind, "destination_swap")
        updated = plan | move.changes
        self.assertEqual(_totals(updated, "origin"), _totals(plan, "origin"))
        self.assertEqual(_totals(updated, "destination"), _totals(plan, "destination"))
        self.assertEqual(sum(t.amount for r in updated.values() for t in r),
                         sum(t.amount for r in plan.values() for t in r))

    def test_destination_swap_rejects_noop_invalid_and_duplicate(self):
        same = {"v0": (Transfer("A", "C", 2), Transfer("B", "C", 2))}
        self.assertIsNone(destination_swap(same, ("v0", 0, same["v0"][0]),
                                           ("v0", 1, same["v0"][1])))
        unequal = {"v0": (Transfer("A", "C", 2), Transfer("B", "D", 3))}
        self.assertIsNone(destination_swap(unequal, ("v0", 0, unequal["v0"][0]),
                                           ("v0", 1, unequal["v0"][1])))
        duplicate = {"v0": (
            Transfer("A", "C", 2), Transfer("B", "D", 2), Transfer("A", "D", 2),
        )}
        self.assertIsNone(destination_swap(duplicate, ("v0", 0, duplicate["v0"][0]),
                                           ("v0", 1, duplicate["v0"][1])))

    def test_compound_reassignment_preserves_totals_and_changes_multiple(self):
        plan = self.compound_plan()
        move = balanced_destination_reassignment(plan, Random(0))
        self.assertIsNotNone(move)
        self.assertEqual(move.kind, "balanced_reassignment")
        updated = plan | move.changes
        self.assertEqual(_totals(updated, "origin"), _totals(plan, "origin"))
        self.assertEqual(_totals(updated, "destination"), _totals(plan, "destination"))
        changed = sum(
            1 for truck in plan for before, after in zip(plan[truck], updated[truck])
            if before != after
        )
        self.assertGreaterEqual(changed, 3)

    def test_compound_reassignment_returns_none_when_no_balanced_group(self):
        plan = {"v0": (Transfer("A", "C", 2), Transfer("B", "D", 3))}
        self.assertIsNone(balanced_destination_reassignment(plan, Random(0)))

    def test_infeasible_candidate_is_rejected_by_route_validation(self):
        plan = self.swap_plan()
        move = destination_swap(plan, ("v0", 0, plan["v0"][0]), ("v0", 1, plan["v0"][1]))
        self.assertIsNotNone(move)
        self.assertIsNone(_apply(FakeSimulator(lambda truck, transfers: 1.0, fails=True),
                                 plan, two_truck_results(), move, "distance"))

    def test_generated_destination_moves_pass_simulator_feasibility(self):
        for plan, scenario in (
            (self.swap_plan(), self.scenario(5, 5)),
            (self.compound_plan(), self.scenario(7, 3)),
        ):
            simulator = Simulator(scenario, Router(scenario))
            moves = []
            if plan is self.swap_plan():
                moves.append(destination_swap(plan, ("v0", 0, plan["v0"][0]),
                                              ("v0", 1, plan["v0"][1])))
            else:
                moves.append(balanced_destination_reassignment(plan, Random(0)))
            for move in moves:
                self.assertIsNotNone(move)
                proposed = plan | move.changes
                self.assertTrue(simulator.results(proposed, "distance"))

    def test_existing_sa_is_unchanged_when_new_operators_are_disabled(self):
        def route(truck, transfers):
            return 1.0 + len(transfers) * (0.1 if truck == "v0" else 0.2)

        args = dict(
            simulator=FakeSimulator(route), plan=two_truck_plan(),
            results=two_truck_results(), mode="distance", seed=7,
            max_iterations=20, max_evaluations=20,
        )
        first = simulated_annealing(**args)
        second = simulated_annealing(**args, destination_swap=False,
                                     balanced_reassignment=False)
        self.assertEqual(score(first[1]), score(second[1]))
        self.assertEqual(first[2].iterations, second[2].iterations)
        self.assertEqual(first[2].destination_swap_attempts, 0)
        self.assertEqual(first[2].balanced_reassignment_attempts, 0)

    def test_new_operators_fall_back_when_no_candidate_exists(self):
        plan = {"v0": (Transfer("A", "C", 1), Transfer("B", "D", 2)), "v1": ()}
        _, results, stats = simulated_annealing(
            FakeSimulator(lambda truck, transfers: 1.0), plan, two_truck_results(),
            "distance", seed=4, max_iterations=20, max_evaluations=100,
            destination_swap=True, balanced_reassignment=True,
        )
        self.assertTrue(results)
        self.assertGreater(stats.destination_swap_attempts
                           + stats.balanced_reassignment_attempts, 0)
        self.assertEqual(stats.destination_swap_generated
                         + stats.balanced_reassignment_generated, 0)
        self.assertEqual(stats.iterations, 20)

    def test_sa_with_new_operators_ends_feasible(self):
        scenario = self.scenario(5, 5)
        simulator = Simulator(scenario, Router(scenario))
        initial = self.swap_plan()
        initial_results = simulator.results(initial, "distance")
        plan, results, _ = simulated_annealing(
            simulator, initial, initial_results, "distance", seed=0,
            max_iterations=20, max_evaluations=100,
            destination_swap=True, balanced_reassignment=True,
        )
        self.assertTrue(results)
        self.assertTrue(simulator.results(plan, "distance"))

    def test_new_operator_attempts_are_recorded_without_early_termination(self):
        def route(truck, transfers):
            return 1.0 + len(transfers) * 0.1

        _, results, stats = simulated_annealing(
            FakeSimulator(route), two_truck_plan(), two_truck_results(), "distance",
            seed=3, max_iterations=50, max_evaluations=500,
            destination_swap=True, balanced_reassignment=True,
        )
        self.assertGreater(stats.destination_swap_attempts
                           + stats.balanced_reassignment_attempts, 0)
        self.assertTrue(results)


class NeighborhoodTests(unittest.TestCase):
    def scenario(self, a_stock=7, b_stock=3):
        nodes = frozenset("ABCD")
        roads = {
            f"{source}{target}": Road(f"{source}{target}", source, target, 1.0, 1.0)
            for source in nodes for target in nodes if source != target
        }
        stations = {
            "A": Station("A", 4, 0), "B": Station("B", 4, 0),
            "C": Station("C", 0, 4), "D": Station("D", 0, 4),
        }
        return Scenario(
            "small", "morning", 60.0, nodes, roads, stations,
            {"v0": Truck("A", 10), "v1": Truck("B", 10)}, (),
        )

    def plan(self):
        return {
            "v0": (Transfer("A", "C", 2), Transfer("B", "D", 2)),
            "v1": (Transfer("A", "D", 2), Transfer("B", "C", 2)),
        }

    def test_every_generated_move_preserves_balances_and_is_feasible(self):
        scenario = self.scenario()
        simulator = Simulator(scenario, Router(scenario))
        plan = self.plan()
        capacities = {key: truck.capacity for key, truck in scenario.trucks.items()}
        moves = list(iter_moves(plan, capacities))
        self.assertTrue(moves)
        for move in moves:
            proposed = plan | move.changes
            results = simulator.results(proposed, "distance")
            self.assertTrue(all(transfer.amount > 0 for route in proposed.values() for transfer in route))
            self.assertTrue(all(transfer.amount <= capacities[truck] for truck, route in proposed.items() for transfer in route))
            self.assertEqual(set(results), set(plan))

    def test_random_move_is_valid(self):
        scenario = self.scenario()
        capacities = {key: truck.capacity for key, truck in scenario.trucks.items()}
        from random import Random
        move = random_move(self.plan(), capacities, Random(3))
        self.assertIsNotNone(move)
        self.assertTrue(move.changes)


class AnnealingTests(unittest.TestCase):
    def test_improving_candidate_is_accepted_and_best_is_kept(self):
        simulator = FakeSimulator(lambda truck, transfers: 0.5)
        plan, results, stats = simulated_annealing(
            simulator, two_truck_plan(), two_truck_results(), "distance",
            max_iterations=5, max_evaluations=100, initial_temperature=1,
        )
        self.assertGreater(stats.accepted_improvements, 0)
        self.assertEqual(score(results), (0.5, 0.5))
        self.assertLess(score(results), (1.0, 1.0))

    def test_worse_candidates_can_be_accepted(self):
        simulator = FakeSimulator(lambda truck, transfers: 2.0)
        _, results, stats = simulated_annealing(
            simulator, two_truck_plan(), two_truck_results(1.0), "distance",
            max_iterations=5, max_evaluations=100,
            initial_temperature=100, minimum_temperature=1, iterations_per_temperature=100,
        )
        self.assertGreater(stats.accepted_worsening, 0)
        self.assertEqual(score(results), (1.0, 1.0))

    def test_lower_temperature_reduces_worse_acceptance(self):
        self.assertGreater(acceptance_probability(0.1, 0.01),
                           acceptance_probability(0.1, 0.001))

    def test_cooling_schedule_and_infeasible_rejection(self):
        simulator = FakeSimulator(lambda truck, transfers: 2.0, fails=True)
        _, results, stats = simulated_annealing(
            simulator, two_truck_plan(), two_truck_results(1.0), "distance",
            max_iterations=3, max_evaluations=100, iterations_per_temperature=1,
            initial_temperature=1, minimum_temperature=1e-9, cooling=0.5,
        )
        self.assertAlmostEqual(stats.temperature, 0.125)
        self.assertEqual(stats.accepted_improvements + stats.accepted_worsening, 0)
        self.assertEqual(score(results), (1.0, 1.0))

    def test_fixed_seed_is_reproducible_and_limits_stop(self):
        def route(truck, transfers):
            return 1.0 + len(transfers) * (0.1 if truck == "v0" else 0.2)

        first = simulated_annealing(
            FakeSimulator(route), two_truck_plan(), two_truck_results(1.0), "distance",
            max_iterations=20, max_evaluations=20, seed=7,
        )
        second = simulated_annealing(
            FakeSimulator(route), two_truck_plan(), two_truck_results(1.0), "distance",
            max_iterations=20, max_evaluations=20, seed=7,
        )
        self.assertEqual(score(first[1]), score(second[1]))
        self.assertEqual(first[2].iterations, second[2].iterations)
        stopped = simulated_annealing(
            FakeSimulator(route), two_truck_plan(), two_truck_results(1.0), "distance",
            max_iterations=20, max_evaluations=0,
        )
        self.assertEqual(stopped[2].iterations, 0)
        self.assertEqual(stopped[2].evaluations, 0)


class TabuTests(unittest.TestCase):
    def test_tabu_list_expires(self):
        tabu = TabuList(2)
        tabu.add("move", 0)
        self.assertTrue(tabu.is_tabu("move", 0))
        self.assertTrue(tabu.is_tabu("move", 1))
        tabu.expire(2)
        self.assertFalse(tabu.is_tabu("move", 2))

    def test_tabu_rejects_immediate_reversal(self):
        def route(truck, transfers):
            if truck == "v0":
                return 10.0 if len(transfers) == 2 else 5.0
            return 1.0 if transfers else 0.0

        _, results, stats = tabu_search(
            FakeSimulator(route), two_truck_plan(), two_truck_results(10.0), "distance",
            tenure=5, max_iterations=3, max_evaluations=500,
        )
        self.assertGreater(stats.tabu_rejections, 0)
        self.assertLess(score(results), (10.0, 10.0))

    def test_infeasible_and_always_worse_keep_initial_best(self):
        for fails, route in ((True, lambda truck, transfers: 2.0),
                             (False, lambda truck, transfers: 2.0)):
            _, results, stats = tabu_search(
                FakeSimulator(route, fails=fails), two_truck_plan(),
                two_truck_results(1.0), "distance", tenure=2, max_iterations=3,
                max_evaluations=500,
            )
            self.assertEqual(score(results), (1.0, 1.0))

    def test_tabu_is_deterministic_and_stops(self):
        def route(truck, transfers):
            if truck == "v0":
                return 10.0 if len(transfers) == 2 else 5.0
            return 1.0 if transfers else 0.0

        first = tabu_search(
            FakeSimulator(route), two_truck_plan(), two_truck_results(10.0), "distance",
            tenure=2, max_iterations=2, max_evaluations=500,
        )
        second = tabu_search(
            FakeSimulator(route), two_truck_plan(), two_truck_results(10.0), "distance",
            tenure=2, max_iterations=2, max_evaluations=500,
        )
        self.assertEqual(score(first[1]), score(second[1]))
        stopped = tabu_search(
            FakeSimulator(route), two_truck_plan(), two_truck_results(10.0), "distance",
            tenure=2, max_iterations=20, max_evaluations=0,
        )
        self.assertEqual(stopped[2].iterations, 0)


if __name__ == "__main__":
    unittest.main()
