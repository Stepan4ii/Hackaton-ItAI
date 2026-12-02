"""Evaluate project routes and the supplied greedy baseline on the same roads."""

import argparse
import csv
from collections import defaultdict
from fnmatch import fnmatch
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from math import isclose
from pathlib import Path
from statistics import median
from time import perf_counter

from .__main__ import write_json
from .model import parse_case
from .solver import solve


def make_paths_explicit(solution, replay):
    by_truck = {route["truck_id"]: route for route in replay["routes"]}
    routes = []
    for route in solution["routes"]:
        truck = by_truck[route["truck_id"]]
        stops, start = [], 0
        for stop, visit in zip(route["stops"], truck["visits"], strict=True):
            end = visit["edges_traversed"]
            stops.append({**stop, "edge_ids": truck["edge_ids"][start:end]})
            start = end
        routes.append({"truck_id": route["truck_id"], "stops": stops})
    return {"routes": routes}


def compare(evaluator, root, entry, max_moves):
    case_path = root / entry["file"]
    if sha256(case_path.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError(f"{entry['id']}: SHA-256 does not match the manifest")
    case = evaluator.read_json(case_path)
    scenario = parse_case(case)
    started = perf_counter()
    solution, _, report = solve(scenario, max_moves)
    runtime_ms = (perf_counter() - started) * 1000
    result = evaluator.evaluate(case, solution)

    baseline_path = root / "results" / "solutions" / f"{scenario.id}.greedy.json"
    baseline = evaluator.read_json(baseline_path) if baseline_path.is_file() else evaluator.greedy(case)
    automatic = evaluator.evaluate(case, baseline)
    baseline = evaluator.evaluate(case, make_paths_explicit(baseline, automatic))
    for metrics in (result, baseline):
        if not metrics["complete"] or metrics["unmet_target"] != 0:
            raise ValueError(f"{scenario.id}: evaluator found an incomplete solution")
    for metric in ("distance_km", "makespan_minutes"):
        if not isclose(result[metric], report[metric], abs_tol=1e-8):
            raise ValueError(f"{scenario.id}: evaluator and solver disagree on {metric}")
        if not isclose(baseline[metric], automatic[metric], abs_tol=1e-8):
            raise ValueError(f"{scenario.id}: explicit greedy replay changed {metric}")

    return {
        "id": scenario.id, "difficulty": entry["difficulty"], "period": scenario.period,
        "complete": result["complete"], "unmet_target": result["unmet_target"],
        "distance_km": result["distance_km"], "makespan_minutes": result["makespan_minutes"],
        "greedy_km": baseline["distance_km"], "greedy_minutes": baseline["makespan_minutes"],
        "reroutes": report["reroute_count"], "runtime_ms": runtime_ms,
    }


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["difficulty"]].append(row)
    groups["all"] = rows
    output = {}
    for label, group in groups.items():
        km = sum(row["distance_km"] for row in group)
        greedy_km = sum(row["greedy_km"] for row in group)
        deltas = [row["distance_km"] - row["greedy_km"] for row in group]
        output[label] = {
            "cases": len(group),
            "distance_km": km,
            "greedy_km": greedy_km,
            "distance_reduction_pct": (1 - km / greedy_km) * 100 if greedy_km else 0,
            "mean_makespan_minutes": sum(row["makespan_minutes"] for row in group) / len(group),
            "greedy_mean_makespan_minutes": sum(row["greedy_minutes"] for row in group) / len(group),
            "shorter": sum(delta < -1e-8 for delta in deltas),
            "tied": sum(abs(delta) <= 1e-8 for delta in deltas),
            "longer": sum(delta > 1e-8 for delta in deltas),
            "reroutes": sum(row["reroutes"] for row in group),
            "median_runtime_ms": median(row["runtime_ms"] for row in group),
        }
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("benchmarks", type=Path, help="Unpacked benchmarks_v2 directory")
    parser.add_argument("--output", type=Path, default=Path("results/comparison.csv"))
    parser.add_argument("--summary", type=Path, default=Path("results/summary.json"))
    parser.add_argument("--pattern", default="*", help="Shell pattern for case IDs, e.g. 'edge_*'")
    parser.add_argument("--moves", type=int, default=4)
    args = parser.parse_args(argv)
    if args.moves < 0 or args.output.resolve() == args.summary.resolve():
        parser.error("Use a nonnegative move count and separate CSV and JSON paths")
    try:
        spec = spec_from_file_location("course_benchmark", args.benchmarks / "benchmark.py")
        evaluator = module_from_spec(spec)
        spec.loader.exec_module(evaluator)
        manifest = evaluator.read_json(args.benchmarks / "manifest.json")
        entries = [entry for entry in manifest["cases"] if fnmatch(entry["id"], args.pattern)]
        if not entries:
            raise ValueError("No matching scenarios in manifest")
        rows = []
        for number, entry in enumerate(entries, 1):
            rows.append(compare(evaluator, args.benchmarks, entry, args.moves))
            if number % 100 == 0:
                print(f"{number}/{len(entries)} validated", flush=True)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        summary = summarize(rows)
        write_json(args.summary, summary)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    overall = summary["all"]
    print(f'{overall["cases"]} complete cases, {overall["distance_reduction_pct"]:.2f}% distance reduction')


if __name__ == "__main__":
    main()
