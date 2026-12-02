import inspect
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scooter_rebalance import api, solver
from scooter_rebalance.__main__ import main
from scooter_rebalance.model import parse_case


CASE_PATH = Path(__file__).resolve().parents[1] / "web" / "demo" / "case.json"
CASE = parse_case(json.loads(CASE_PATH.read_text(encoding="utf-8-sig")))
REPORT = {
    "case_id": "riverside_morning",
    "distance_km": 6.5,
    "makespan_minutes": 7.5,
    "reroute_count": 1,
}


class DefaultConfigurationTest(unittest.TestCase):
    def test_solver_defaults_to_greedy_sa(self):
        parameters = inspect.signature(solver.solve).parameters
        self.assertEqual(parameters["optimizer"].default, "sa")
        self.assertEqual(parameters["initial"].default, "greedy")

    def test_default_solve_dispatches_to_sa_with_greedy_initial(self):
        holder = {}
        real_initial = solver.initial_plan

        def initial(*args, **kwargs):
            result = real_initial(*args, **kwargs)
            holder["initial_args"] = args
            holder["initial_result"] = result
            return result

        def search(*args, **kwargs):
            holder["search_called"] = True
            return holder["initial_result"][1], None, None

        with patch.object(solver, "initial_plan", side_effect=initial), \
                patch.object(solver, "simulated_annealing", side_effect=search), \
                patch.object(solver, "tabu_search") as tabu:
            _, _, report = solver.solve(CASE)

        self.assertEqual(holder["initial_args"][2], "greedy")
        self.assertTrue(holder["search_called"])
        tabu.assert_not_called()
        self.assertTrue(report["complete"])

    def test_cli_defaults_to_greedy_sa_and_accepts_an_override(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "solution.json"
            with patch("scooter_rebalance.__main__.solve") as solve:
                solve.return_value = ({}, [], REPORT)
                main([str(CASE_PATH), "--output", str(output)])
                defaults = solve.call_args.kwargs
                self.assertEqual(defaults["optimizer"], "sa")
                self.assertEqual(defaults["initial"], "greedy")

                main([
                    str(CASE_PATH), "--output", str(output),
                    "--optimizer", "hill-climb", "--initial", "regret",
                ])
                override = solve.call_args.kwargs
                self.assertEqual(override["optimizer"], "hill-climb")
                self.assertEqual(override["initial"], "regret")

    def test_api_uses_the_same_solver_defaults(self):
        self.assertIs(api.solve, solver.solve)
