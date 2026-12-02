"""Command-line entry point for the scooter rebalancing prototype."""

import argparse
import json
from pathlib import Path

from .model import parse_case
from .solver import solve


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Rebalance scooter stations with road closures.")
    parser.add_argument("case", type=Path, help="benchmarks_v2 scenario JSON")
    parser.add_argument("--output", type=Path, required=True, help="Path for the evaluator solution JSON")
    parser.add_argument("--reroutes", type=Path, help="Optional separate JSON log of actual reroutes")
    parser.add_argument("--report", type=Path, help="Optional JSON with route sheets and score")
    parser.add_argument("--moves", type=int, default=4, help="Maximum accepted hill-climbing moves (hill-climb only; default: 4)")
    parser.add_argument("--optimizer", choices=("hill-climb", "sa", "tabu"), default="hill-climb",
                        help="Search method (default: hill-climb)")
    parser.add_argument("--initial", choices=("greedy", "regret"), default="regret",
                        help="Initial constructor for sa/tabu (default: regret)")
    parser.add_argument("--seed", type=int, default=0, help="Random seed for sa (default: 0)")
    parser.add_argument("--temperature", type=float, default=0.01, help="SA initial temperature")
    parser.add_argument("--min-temperature", type=float, default=1e-4, help="SA minimum temperature")
    parser.add_argument("--cooling", type=float, default=0.95, help="SA cooling factor")
    parser.add_argument("--iterations-per-temperature", type=int, default=20,
                        help="SA iterations before each cooling step")
    parser.add_argument("--iterations", type=int, default=1000, help="Maximum SA/tabu iterations")
    parser.add_argument("--budget", type=int, default=20000, help="Maximum SA/tabu route evaluations")
    parser.add_argument("--tabu-tenure", type=int, default=7, help="Tabu tenure")
    args = parser.parse_args(argv)
    if args.moves < 0 or args.iterations < 0 or args.budget < 0 or args.tabu_tenure < 0:
        parser.error("--moves, --iterations, --budget and --tabu-tenure must be nonnegative")
    if args.temperature <= 0 or args.min_temperature <= 0:
        parser.error("temperatures must be positive")
    if not 0 < args.cooling < 1:
        parser.error("--cooling must be between zero and one")
    if args.iterations_per_temperature < 1:
        parser.error("--iterations-per-temperature must be positive")
    paths = [path.resolve() for path in (args.case, args.output, args.reroutes, args.report) if path]
    if len(set(paths)) != len(paths):
        parser.error("Input, solution, reroute and report paths must be different")
    try:
        scenario = parse_case(json.loads(args.case.read_text(encoding="utf-8-sig")))
        solution, reroutes, report = solve(
            scenario, max_moves=args.moves, optimizer=args.optimizer, initial=args.initial,
            seed=args.seed, initial_temperature=args.temperature,
            minimum_temperature=args.min_temperature, cooling=args.cooling,
            iterations_per_temperature=args.iterations_per_temperature,
            max_iterations=args.iterations, max_evaluations=args.budget,
            tabu_tenure=args.tabu_tenure,
        )
        write_json(args.output, solution)
        if args.reroutes:
            write_json(args.reroutes, reroutes)
        if args.report:
            write_json(args.report, report)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(f'{report["case_id"]}: {report["distance_km"]:.2f} km, '
          f'{report["makespan_minutes"]:.2f} min, {report["reroute_count"]} reroute(s)')


if __name__ == "__main__":
    main()
