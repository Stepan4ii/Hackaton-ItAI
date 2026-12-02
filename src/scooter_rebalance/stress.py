"""Replay a dispatch plan with an extra road closure, one direction at a time."""

import argparse
import json
from dataclasses import replace
from math import isfinite
from pathlib import Path

from .__main__ import write_json
from .improvement import score
from .model import EPSILON, Closure, parse_case
from .routing import Router
from .simulation import InfeasiblePlan, Simulator
from .solver import plan_routes


def stress_test(scenario, at_minute, max_moves=4):
    if not isfinite(at_minute) or not 0 < at_minute < scenario.deadline:
        raise ValueError("Closure must occur after minute zero and before the deadline")

    router = Router(scenario)
    mode, plan, baseline = plan_routes(scenario, router, max_moves)
    base_distance, base_finish = score(baseline)
    candidates = {
        step["edge_id"]
        for route in baseline.values()
        for step in route.traversals
        if step["depart_minute"] + EPSILON >= at_minute
    }

    trials = []
    for edge_id in sorted(candidates):
        extra_closure = Closure(at_minute, frozenset({edge_id}))
        closures = tuple(sorted((*scenario.closures, extra_closure), key=lambda event: event.minute))
        simulator = Simulator(replace(scenario, closures=closures), router)
        try:
            results = simulator.results(plan, mode)
        except InfeasiblePlan as error:
            trials.append({"edge_id": edge_id, "complete": False, "reason": str(error)})
            continue
        distance, finish = score(results)
        trials.append({
            "edge_id": edge_id,
            "complete": True,
            "distance_delta_km": round(distance - base_distance, 9),
            "finish_delta_minutes": round(finish - base_finish, 9),
        })

    return {
        "case_id": scenario.id,
        "at_minute": at_minute,
        "deadline_minutes": scenario.deadline,
        "baseline_distance_km": base_distance,
        "baseline_finish_minutes": base_finish,
        "trials": trials,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path, help="benchmarks_v2 scenario JSON")
    parser.add_argument("--at-minute", type=float, required=True, help="Minute when each trial closure starts")
    parser.add_argument("--moves", type=int, default=4, help="Maximum accepted hill-climbing moves")
    parser.add_argument("--output", type=Path, help="Optional path for the full JSON report")
    args = parser.parse_args(argv)
    if args.moves < 0:
        parser.error("--moves must be nonnegative")
    if args.output and args.output.resolve() == args.case.resolve():
        parser.error("Input and report paths must be different")

    try:
        scenario = parse_case(json.loads(args.case.read_text(encoding="utf-8-sig")))
        report = stress_test(scenario, args.at_minute, args.moves)
        if args.output:
            write_json(args.output, report)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")

    trials = report["trials"]
    completed = sum(trial["complete"] for trial in trials)
    print(f'{scenario.id}: {completed}/{len(trials)} closure trials finished by the deadline')
    for trial in trials:
        if trial["complete"]:
            outcome = f'{trial["distance_delta_km"]:+.2f} km, {trial["finish_delta_minutes"]:+.2f} min'
        else:
            outcome = trial["reason"]
        print(f'{trial["edge_id"]}: {outcome}')


if __name__ == "__main__":
    main()
