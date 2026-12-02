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
    parser.add_argument("--moves", type=int, default=4, help="Maximum accepted hill-climbing moves (default: 4)")
    args = parser.parse_args(argv)
    if args.moves < 0:
        parser.error("--moves must be nonnegative")
    paths = [path.resolve() for path in (args.case, args.output, args.reroutes, args.report) if path]
    if len(set(paths)) != len(paths):
        parser.error("Input, solution, reroute and report paths must be different")
    try:
        scenario = parse_case(json.loads(args.case.read_text(encoding="utf-8-sig")))
        solution, reroutes, report = solve(scenario, max_moves=args.moves)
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
