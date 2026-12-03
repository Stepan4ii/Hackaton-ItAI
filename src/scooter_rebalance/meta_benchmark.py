"""Preliminary 12-case comparison of greedy, regret, hill climbing, SA and tabu."""

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, median, pstdev
from time import perf_counter

from .__main__ import write_json
from .improvement import _neighbours, score
from .metaheuristics import simulated_annealing, tabu_search
from .model import parse_case
from .routing import Router
from .simulation import InfeasiblePlan, Simulator
from .solver import greedy_plan, regret_plan

DIAGNOSTIC_IDS = (
    "easy_morning_s11", "medium_morning_s11", "hard_morning_s11",
    "easy_daytime_s11", "medium_daytime_s11", "hard_daytime_s11",
    "easy_evening_s11", "medium_evening_s11", "hard_evening_s11",
    "easy_night_s11", "medium_night_s11", "hard_night_s11",
)
SA = {
    "initial_temperature": 0.01, "minimum_temperature": 1e-4, "cooling": 0.95,
    "iterations_per_temperature": 20,
}
TABU_TENURE = 7


@dataclass
class Initial:
    mode: str
    plan: dict
    results: dict
    simulator: Simulator
    runtime_ms: float
    route_calls: int


class CountingSimulator:
    def __init__(self, simulator):
        self.simulator = simulator
        self.scenario = simulator.scenario
        self.route_calls = 0

    def route(self, truck_id, transfers, mode):
        self.route_calls += 1
        return self.simulator.route(truck_id, transfers, mode)

    def results(self, plan, mode):
        return self.simulator.results(plan, mode)


def build_initial(scenario, strategy):
    router = Router(scenario)
    simulator = Simulator(scenario, router)
    counter = CountingSimulator(simulator)
    started = perf_counter()
    best = None
    for mode in ("time", "distance"):
        for prefer_distance in (False, True):
            try:
                if strategy == "greedy":
                    plan = greedy_plan(scenario, router, mode, prefer_distance)
                else:
                    plan = regret_plan(scenario, counter, mode, prefer_distance)
                results = simulator.results(plan, mode)
            except InfeasiblePlan:
                continue
            if best is None or score(results) < score(best[2]):
                best = mode, plan, results
    if best is None:
        raise InfeasiblePlan(f"No {strategy} plan for {scenario.id}")
    return Initial(best[0], best[1], best[2], simulator,
                   (perf_counter() - started) * 1000, counter.route_calls)


def hill_climb(initial, max_moves, budget=None):
    """Mirror improvement.improve while retaining the plan and route count."""
    simulator = CountingSimulator(initial.simulator)
    plan, results = dict(initial.plan), dict(initial.results)
    best_score = score(results)
    accepted = 0
    started = perf_counter()
    for _ in range(max_moves):
        best_changes = None
        for changes in _neighbours(plan):
            if budget is not None and simulator.route_calls >= budget:
                break
            try:
                updated = {key: simulator.route(key, route, initial.mode) for key, route in changes.items()}
            except InfeasiblePlan:
                continue
            proposed = {**results, **updated}
            proposed_score = score(proposed)
            if proposed_score < best_score:
                best_changes, best_results, best_score = changes, proposed, proposed_score
        if best_changes is None:
            break
        plan = {**plan, **best_changes}
        results = best_results
        accepted += 1
    return plan, results, {
        "accepted_improvements": accepted, "accepted_worsening": 0,
        "tabu_rejections": 0, "non_improving_moves": 0,
        "evaluations": simulator.route_calls, "iterations": accepted,
        "search_ms": (perf_counter() - started) * 1000,
    }


def make_row(case_id, approach, initial_strategy, seed, initial, results, runtime_ms,
             construction_ms, stats, complete):
    initial_score = score(initial.results)
    final_score = score(results)
    return {
        "case": case_id, "approach": approach, "initial": initial_strategy, "seed": seed,
        "complete": complete, "feasible": complete,
        "distance_km": final_score[0], "makespan_minutes": final_score[1],
        "initial_distance_km": initial_score[0], "initial_makespan_minutes": initial_score[1],
        "improvement_pct": (1 - final_score[0] / initial_score[0]) * 100 if initial_score[0] else 0.0,
        "runtime_ms": runtime_ms, "construction_ms": construction_ms,
        "search_ms": stats["search_ms"], "evaluations": stats["evaluations"],
        "iterations": stats["iterations"],
        "accepted_improvements": stats["accepted_improvements"],
        "accepted_worsening": stats["accepted_worsening"],
        "tabu_rejections": stats["tabu_rejections"],
        "non_improving_moves": stats["non_improving_moves"],
    }


def run_random(initial, approach, initial_strategy, seed, budget, case_id):
    counter = CountingSimulator(initial.simulator)
    started = perf_counter()
    if approach.startswith("sa"):
        plan, results, stats = simulated_annealing(
            counter, initial.plan, initial.results, initial.mode, seed=seed,
            max_iterations=budget, max_evaluations=budget, **SA,
        )
    else:
        plan, results, stats = tabu_search(
            counter, initial.plan, initial.results, initial.mode, tenure=TABU_TENURE,
            max_iterations=budget, max_evaluations=budget,
        )
    search_ms = (perf_counter() - started) * 1000
    complete = True
    try:
        counter.simulator.results(plan, initial.mode)
    except InfeasiblePlan:
        complete = False
    values = {
        "accepted_improvements": stats.accepted_improvements,
        "accepted_worsening": stats.accepted_worsening,
        "tabu_rejections": stats.tabu_rejections,
        "non_improving_moves": stats.non_improving_moves,
        "evaluations": counter.route_calls, "iterations": stats.iterations,
        "search_ms": search_ms,
    }
    return make_row(case_id, approach, initial_strategy, seed, initial, results,
                    initial.runtime_ms + search_ms, initial.runtime_ms, values, complete)


def aggregate(rows):
    by_approach = defaultdict(list)
    for row in rows:
        by_approach[row["approach"]].append(row)
    output = {}
    for approach, group in by_approach.items():
        by_case = defaultdict(list)
        for row in group:
            by_case[row["case"]].append(row)
        case_means = [mean(r["distance_km"] for r in values) for values in by_case.values()]
        case_best = [min(r["distance_km"] for r in values) for values in by_case.values()]
        case_minutes = [mean(r["makespan_minutes"] for r in values) for values in by_case.values()]
        case_stdev = [pstdev([r["distance_km"] for r in values]) if len(values) > 1 else 0.0
                      for values in by_case.values()]
        output[approach] = {
            "cases": len(by_case),
            "distance_km_mean": mean(case_means),
            "distance_km_total_mean": sum(case_means),
            "distance_km_total_best": sum(case_best),
            "distance_km_best": sum(case_best),
            "distance_km_stdev": mean(case_stdev),
            "makespan_minutes_mean": mean(case_minutes),
            "complete": sum(all(r["complete"] for r in values) for values in by_case.values()),
            "feasible": sum(all(r["feasible"] for r in values) for values in by_case.values()),
            "mean_runtime_ms": mean(mean(r["runtime_ms"] for r in values) for values in by_case.values()),
            "mean_search_ms": mean(mean(r["search_ms"] for r in values) for values in by_case.values()),
            "mean_construction_ms": mean(mean(r["construction_ms"] for r in values) for values in by_case.values()),
            "median_runtime_ms": median(median(r["runtime_ms"] for r in values) for values in by_case.values()),
            "mean_improvement_pct": mean(mean(r["improvement_pct"] for r in values) for values in by_case.values()),
            "mean_accepted_improvements": mean(mean(r["accepted_improvements"] for r in values) for values in by_case.values()),
            "mean_accepted_worsening": mean(mean(r["accepted_worsening"] for r in values) for values in by_case.values()),
            "mean_tabu_rejections": mean(mean(r["tabu_rejections"] for r in values) for values in by_case.values()),
            "mean_evaluations": mean(mean(r["evaluations"] for r in values) for values in by_case.values()),
            "mean_iterations": mean(mean(r["iterations"] for r in values) for values in by_case.values()),
        }
    baselines = {name: output[name]["distance_km_total_mean"] for name in ("greedy", "greedy_hc", "regret", "regret_hc")}
    for row in output.values():
        for name, baseline in baselines.items():
            row[f"vs_{name}_pct"] = (1 - row["distance_km_total_mean"] / baseline) * 100 if baseline else 0.0
    return output


def per_case(rows):
    table = defaultdict(dict)
    for row in rows:
        table[row["case"]].setdefault(row["approach"], []).append(row)
    return table


def markdown(aggregate_rows, table):
    primary = ["greedy", "greedy_hc", "regret", "regret_hc", "sa", "tabu"]
    lines = [
        "Aggregate (12 diagnostic scenarios)", "",
        "| Approach | Total distance mean | Total distance best | Mean makespan | Complete | Mean search ms | Mean total ms | vs Greedy | vs Greedy+HC | vs Regret | vs Regret+HC |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for approach in primary + ["sa_greedy", "tabu_greedy"]:
        row = aggregate_rows[approach]
        lines.append(
            f'| {approach} | {row["distance_km_total_mean"]:.2f} | {row["distance_km_total_best"]:.2f} | '
            f'{row["makespan_minutes_mean"]:.2f} | {row["complete"]}/{row["cases"]} | '
            f'{row["mean_search_ms"]:.0f} | {row["mean_runtime_ms"]:.0f} | '
            f'{row["vs_greedy_pct"]:+.2f}% | {row["vs_greedy_hc_pct"]:+.2f}% | '
            f'{row["vs_regret_pct"]:+.2f}% | {row["vs_regret_hc_pct"]:+.2f}% |'
        )
    lines += [
        "", "Distance (km)", "",
        "| Case | Greedy | Greedy+HC | Regret-2 | Regret-2+HC | SA mean | SA best | Tabu mean | Tabu best |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for case_id in DIAGNOSTIC_IDS:
        values = table[case_id]
        def distance(approach):
            return mean(r["distance_km"] for r in values[approach])
        def best(approach):
            return min(r["distance_km"] for r in values[approach])
        lines.append(
            f"| {case_id} | {distance('greedy'):.2f} | {distance('greedy_hc'):.2f} | "
            f"{distance('regret'):.2f} | {distance('regret_hc'):.2f} | "
            f"{distance('sa'):.2f} | {best('sa'):.2f} | {distance('tabu'):.2f} | {best('tabu'):.2f} |"
        )
    lines += [
        "", "Makespan (minutes)", "",
        "| Case | Greedy | Greedy+HC | Regret-2 | Regret-2+HC | SA mean | SA best | Tabu mean | Tabu best |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for case_id in DIAGNOSTIC_IDS:
        values = table[case_id]
        def minutes(approach):
            return mean(r["makespan_minutes"] for r in values[approach])
        def best_minutes(approach):
            return min(r["makespan_minutes"] for r in values[approach])
        lines.append(
            f"| {case_id} | {minutes('greedy'):.2f} | {minutes('greedy_hc'):.2f} | "
            f"{minutes('regret'):.2f} | {minutes('regret_hc'):.2f} | "
            f"{minutes('sa'):.2f} | {best_minutes('sa'):.2f} | "
            f"{minutes('tabu'):.2f} | {best_minutes('tabu'):.2f} |"
        )
    lines += [
        "", "Runtime (ms, total)", "",
        "| Case | Greedy | Greedy+HC | Regret-2 | Regret-2+HC | SA mean | Tabu mean |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for case_id in DIAGNOSTIC_IDS:
        values = table[case_id]
        def runtime(approach):
            return mean(r["runtime_ms"] for r in values[approach])
        lines.append(
            f"| {case_id} | {runtime('greedy'):.0f} | {runtime('greedy_hc'):.0f} | "
            f"{runtime('regret'):.0f} | {runtime('regret_hc'):.0f} | "
            f"{runtime('sa'):.0f} | {runtime('tabu'):.0f} |"
        )
    lines += [
        "", "Search diagnostics (mean per run)", "",
        "| Approach | Accepted improvements | Accepted worsening | Tabu rejections | Iterations | Evaluations |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for approach in ("greedy", "greedy_hc", "regret", "regret_hc", "sa", "tabu", "sa_greedy", "tabu_greedy"):
        row = aggregate_rows[approach]
        lines.append(
            f'| {approach} | {row["mean_accepted_improvements"]:.2f} | '
            f'{row["mean_accepted_worsening"]:.2f} | {row["mean_tabu_rejections"]:.2f} | '
            f'{row["mean_iterations"]:.1f} | {row["mean_evaluations"]:.0f} |'
        )
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, help="Directory containing the 12 diagnostic JSON cases")
    parser.add_argument("--output", type=Path, default=Path("results/metaheuristics_12.csv"))
    parser.add_argument("--summary", type=Path, default=Path("results/metaheuristics_12.json"))
    parser.add_argument("--markdown", type=Path, default=Path("results/metaheuristics_12.md"))
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--moves", type=int, default=4)
    args = parser.parse_args(argv)
    if args.moves < 0 or args.output.resolve() == args.summary.resolve():
        parser.error("invalid arguments")
    missing = [case_id for case_id in DIAGNOSTIC_IDS if not (args.cases / f"{case_id}.json").is_file()]
    if missing:
        parser.error(f"missing diagnostic cases: {', '.join(missing)}")

    rows = []
    for case_id in DIAGNOSTIC_IDS:
        scenario = parse_case(json.loads((args.cases / f"{case_id}.json").read_text(encoding="utf-8-sig")))
        greedy = build_initial(scenario, "greedy")
        regret = build_initial(scenario, "regret")
        for initial, label in ((greedy, "greedy"), (regret, "regret")):
            rows.append(make_row(
                case_id, label, label, 0, initial, initial.results, initial.runtime_ms,
                initial.runtime_ms,
                {"accepted_improvements": 0, "accepted_worsening": 0, "tabu_rejections": 0,
                 "non_improving_moves": 0, "evaluations": initial.route_calls,
                 "iterations": 0, "search_ms": 0.0}, True,
            ))

        _, greedy_results, greedy_stats = hill_climb(greedy, args.moves)
        rows.append(make_row(
            case_id, "greedy_hc", "greedy", 0, greedy, greedy_results,
            greedy.runtime_ms + greedy_stats["search_ms"], greedy.runtime_ms, greedy_stats, True,
        ))
        _, regret_results, regret_stats = hill_climb(regret, args.moves)
        rows.append(make_row(
            case_id, "regret_hc", "regret", 0, regret, regret_results,
            regret.runtime_ms + regret_stats["search_ms"], regret.runtime_ms, regret_stats, True,
        ))

        budgets = {
            "greedy": max(1, greedy_stats["evaluations"]),
            "regret": max(1, regret_stats["evaluations"]),
        }
        for seed in args.seeds:
            rows.append(run_random(greedy, "sa_greedy", "greedy", seed, budgets["greedy"], case_id))
            rows.append(run_random(regret, "sa", "regret", seed, budgets["regret"], case_id))
            rows.append(run_random(greedy, "tabu_greedy", "greedy", seed, budgets["greedy"], case_id))
            rows.append(run_random(regret, "tabu", "regret", seed, budgets["regret"], case_id))
        print(case_id, flush=True)

    aggregate_rows = aggregate(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.summary, {
        "cases": list(DIAGNOSTIC_IDS), "seeds": args.seeds, "moves": args.moves,
        "sa": SA, "tabu_tenure": TABU_TENURE, "aggregate": aggregate_rows,
        "rows": rows,
    })
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(markdown(aggregate_rows, per_case(rows)), encoding="utf-8")
    print("wrote", args.output, args.summary, args.markdown, flush=True)


if __name__ == "__main__":
    main()
