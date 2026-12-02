"""Full 1,000-case Greedy + simulated annealing benchmark.

This runner deliberately calls the existing Greedy initializer, SA, hill
climbing, neighborhood and scoring code without changing them.
"""

import argparse
import csv
import hashlib
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median, pstdev
from time import perf_counter

from .improvement import score
from .meta_benchmark import CountingSimulator, SA, build_initial, hill_climb
from .metaheuristics import simulated_annealing
from .model import parse_case
from .simulation import InfeasiblePlan

ARCHIVE = Path("benchmarks_v2.zip")
MANIFEST = "benchmarks_v2/manifest.json"
BASELINE = "benchmarks_v2/results/baseline.csv"
SEED = 42
SA_MAX_ITERATIONS = 1000
SA_MAX_EVALUATIONS = 20_000
EPS = 1e-9


def load_archive(path):
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read(MANIFEST))
        entries = manifest["cases"]
        if manifest["total_cases"] != 1000 or len(entries) != 1000:
            raise SystemExit(
                f"expected 1000 scenarios, got total_cases={manifest['total_cases']} "
                f"entries={len(entries)}"
            )
        names = set(archive.namelist())
        cases = []
        for entry in entries:
            member = f"benchmarks_v2/{entry['file']}"
            raw = archive.read(member)
            digest = hashlib.sha256(raw).hexdigest()
            if digest != entry["sha256"]:
                raise SystemExit(f"hash mismatch for {entry['id']}: {digest}")
            cases.append({
                "id": entry["id"],
                "difficulty": entry["difficulty"],
                "period": entry["period"],
                "sha256": digest,
                "scenario": parse_case(json.loads(raw)),
            })
        baseline_raw = archive.read(BASELINE)
    if len({row["id"] for row in cases}) != 1000:
        raise SystemExit("manifest does not contain 1000 unique scenario ids")
    rows = list(csv.DictReader(io.StringIO(baseline_raw.decode("utf-8"))))
    greedy = {row["case_id"]: row for row in rows if row["method"] == "greedy"}
    if len(greedy) != 1000 or len(rows) != 2000:
        raise SystemExit(f"unexpected baseline rows: total={len(rows)} greedy={len(greedy)}")
    case_ids = {row["id"] for row in cases}
    if set(greedy) != case_ids:
        raise SystemExit("official greedy baseline does not cover exactly the archive cases")
    for case_id, row in greedy.items():
        if row["status"] != "ok" or row["complete"] != "True":
            raise SystemExit(f"incomplete official baseline: {case_id} {row}")
    return cases, greedy, {
        "path": str(path),
        "archive_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "manifest_version": manifest["version"],
        "baseline_sha256": hashlib.sha256(baseline_raw).hexdigest(),
    }


def _metric(results):
    distance, makespan = score(results)
    return distance, makespan


def run_case(case, greedy_row):
    scenario = case["scenario"]
    started = perf_counter()
    initial_sa = build_initial(scenario, "greedy")
    counter = CountingSimulator(initial_sa.simulator)
    sa_started = perf_counter()
    sa_plan, sa_results, sa_stats = simulated_annealing(
        counter, initial_sa.plan, initial_sa.results, initial_sa.mode,
        seed=SEED, max_iterations=SA_MAX_ITERATIONS,
        max_evaluations=SA_MAX_EVALUATIONS, **SA,
    )
    sa_search_ms = (perf_counter() - sa_started) * 1000
    sa_complete = True
    try:
        checked = initial_sa.simulator.results(sa_plan, initial_sa.mode)
        sa_distance, sa_makespan = _metric(checked)
    except InfeasiblePlan:
        sa_complete = False
        sa_distance, sa_makespan = _metric(sa_results)
    sa_total_ms = initial_sa.runtime_ms + sa_search_ms

    initial_hc = build_initial(scenario, "greedy")
    hc_plan, hc_results, hc_stats = hill_climb(initial_hc, max_moves=4)
    hc_complete = True
    try:
        checked = initial_hc.simulator.results(hc_plan, initial_hc.mode)
        hc_distance, hc_makespan = _metric(checked)
    except InfeasiblePlan:
        hc_complete = False
        hc_distance, hc_makespan = _metric(hc_results)
    hc_total_ms = initial_hc.runtime_ms + hc_stats["search_ms"]

    greedy_distance = float(greedy_row["distance_km"])
    greedy_makespan = float(greedy_row["makespan_minutes"])
    sa_vs_greedy = sa_distance - greedy_distance
    sa_vs_hc = sa_distance - hc_distance

    return {
        "case_id": case["id"],
        "difficulty": case["difficulty"],
        "period": case["period"],
        "scenario_sha256": case["sha256"],
        "seed": SEED,
        "sa_distance_km": sa_distance,
        "sa_makespan_minutes": sa_makespan,
        "sa_complete": sa_complete,
        "sa_feasible": sa_complete,
        "sa_runtime_ms": sa_total_ms,
        "sa_initial_distance_km": score(initial_sa.results)[0],
        "sa_initial_makespan_minutes": score(initial_sa.results)[1],
        "sa_construction_ms": initial_sa.runtime_ms,
        "sa_search_ms": sa_search_ms,
        "sa_evaluations": sa_stats.evaluations,
        "sa_iterations": sa_stats.iterations,
        "sa_accepted_worsening": sa_stats.accepted_worsening,
        "sa_vs_greedy_km": sa_vs_greedy,
        "sa_vs_greedy_pct": percent(sa_vs_greedy, greedy_distance),
        "sa_vs_greedy": relation(sa_distance, greedy_distance),
        "sa_vs_hc_km": sa_vs_hc,
        "sa_vs_hc_pct": percent(sa_vs_hc, hc_distance),
        "sa_vs_hc": relation(sa_distance, hc_distance),
        "greedy_distance_km": greedy_distance,
        "greedy_makespan_minutes": greedy_makespan,
        "greedy_complete": greedy_row["complete"] == "True",
        "greedy_runtime_ms": float(greedy_row["runtime_ms"]),
        "greedy_hc_distance_km": hc_distance,
        "greedy_hc_makespan_minutes": hc_makespan,
        "greedy_hc_complete": hc_complete,
        "greedy_hc_feasible": hc_complete,
        "greedy_hc_runtime_ms": hc_total_ms,
        "greedy_hc_initial_distance_km": score(initial_hc.results)[0],
        "greedy_hc_construction_ms": initial_hc.runtime_ms,
        "greedy_hc_search_ms": hc_stats["search_ms"],
        "greedy_hc_evaluations": hc_stats["evaluations"],
        "greedy_hc_iterations": hc_stats["iterations"],
    }


def percent(delta, baseline):
    return 100.0 * delta / baseline if baseline else None


def relation(value, baseline):
    if value < baseline - EPS:
        return "win"
    if abs(value - baseline) <= EPS:
        return "tie"
    return "regression"


def stats(values):
    values = list(values)
    return {
        "count": len(values),
        "mean": mean(values),
        "median": median(values),
        "stdev": pstdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
        "total": sum(values),
    }


def summarize(rows):
    def values(field):
        return [row[field] for row in rows]

    summary = {
        "scenarios": len(rows),
        "sa_distance": stats(values("sa_distance_km")),
        "greedy_distance": stats(values("greedy_distance_km")),
        "greedy_hc_distance": stats(values("greedy_hc_distance_km")),
        "sa_initial_distance": stats(values("sa_initial_distance_km")),
        "sa_initial_makespan": stats(values("sa_initial_makespan_minutes")),
        "greedy_hc_initial_distance": stats(values("greedy_hc_initial_distance_km")),
        "sa_makespan": stats(values("sa_makespan_minutes")),
        "greedy_makespan": stats(values("greedy_makespan_minutes")),
        "greedy_hc_makespan": stats(values("greedy_hc_makespan_minutes")),
        "sa_runtime_ms": stats(values("sa_runtime_ms")),
        "greedy_runtime_ms": stats(values("greedy_runtime_ms")),
        "sa_construction_ms": stats(values("sa_construction_ms")),
        "sa_search_ms": stats(values("sa_search_ms")),
        "sa_evaluations": stats(values("sa_evaluations")),
        "sa_iterations": stats(values("sa_iterations")),
        "greedy_hc_runtime_ms": stats(values("greedy_hc_runtime_ms")),
        "greedy_hc_construction_ms": stats(values("greedy_hc_construction_ms")),
        "greedy_hc_search_ms": stats(values("greedy_hc_search_ms")),
        "greedy_hc_evaluations": stats(values("greedy_hc_evaluations")),
        "sa_complete": sum(row["sa_complete"] for row in rows),
        "greedy_hc_complete": sum(row["greedy_hc_complete"] for row in rows),
        "vs_greedy": dict(Counter(row["sa_vs_greedy"] for row in rows)),
        "vs_greedy_hc": dict(Counter(row["sa_vs_hc"] for row in rows)),
        "beats_greedy": sum(row["sa_vs_greedy"] == "win" for row in rows),
        "beats_greedy_hc": sum(row["sa_vs_hc"] == "win" for row in rows),
    }
    summary["beats_greedy_pct"] = 100.0 * summary["beats_greedy"] / len(rows)
    summary["beats_greedy_hc_pct"] = 100.0 * summary["beats_greedy_hc"] / len(rows)
    summary["sa_vs_greedy_pct"] = percent(
        summary["sa_distance"]["total"] - summary["greedy_distance"]["total"],
        summary["greedy_distance"]["total"],
    )
    summary["sa_vs_greedy_hc_pct"] = percent(
        summary["sa_distance"]["total"] - summary["greedy_hc_distance"]["total"],
        summary["greedy_hc_distance"]["total"],
    )
    summary["sa_vs_initial_pct"] = percent(
        summary["sa_distance"]["total"] - summary["sa_initial_distance"]["total"],
        summary["sa_initial_distance"]["total"],
    )
    return summary


def group_summary(rows, field):
    grouped = {}
    for key in sorted({row[field] for row in rows}):
        subset = [row for row in rows if row[field] == key]
        grouped[key] = summarize(subset)
    return grouped


def write_outputs(rows, metadata, prefix):
    summary = summarize(rows)
    output = {
        "config": {
            "algorithm": "Greedy + simulated annealing",
            "seed": SEED,
            "initial": "greedy",
            "sa": SA,
            "max_iterations": SA_MAX_ITERATIONS,
            "max_evaluations": SA_MAX_EVALUATIONS,
            "parameters_modified": False,
        },
        "archive": metadata,
        "baseline_provenance": {
            "official_greedy": "benchmarks_v2/results/baseline.csv (archive, evaluator-generated)",
            "greedy_hc": "generated in this run with existing build_initial('greedy') + hill_climb(max_moves=4); no historical per-scenario full baseline available",
            "historical_reuse": False,
        },
        "summary": summary,
        "by_difficulty": group_summary(rows, "difficulty"),
        "by_period": group_summary(rows, "period"),
        "rows": rows,
    }
    prefix = Path(prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    with open(prefix.with_suffix(".csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with open(prefix.with_suffix(".json"), "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2)
    with open(prefix.with_suffix(".md"), "w", encoding="utf-8") as handle:
        write_markdown(handle, output)
    return output


def fmt_pct(value):
    return "—" if value is None else f"{value:+.2f}%"


def write_markdown(handle, output):
    summary = output["summary"]
    config = output["config"]
    handle.write("# Greedy + Simulated Annealing — Full 1,000-Case Benchmark\n\n")
    handle.write("## Configuration\n\n")
    handle.write(f"- Algorithm: **{config['algorithm']}**\n")
    handle.write(f"- Initialization: **{config['initial']}**\n")
    handle.write(f"- Seed: **{config['seed']}** (every scenario)\n")
    handle.write(f"- Max iterations: **{config['max_iterations']}**\n")
    handle.write(f"- Max evaluations (route calls): **{config['max_evaluations']}**\n")
    handle.write(f"- SA: `{json.dumps(config['sa'], sort_keys=True)}`\n")
    handle.write("- Neighborhood, temperature schedule, cooling, stopping criteria and all parameters unchanged.\n\n")
    handle.write("## Scenario verification\n\n")
    handle.write(f"- Archive SHA-256: `{output['archive']['archive_sha256']}`\n")
    handle.write(f"- Manifest version: `{output['archive']['manifest_version']}`\n")
    handle.write(f"- Official baseline CSV SHA-256: `{output['archive']['baseline_sha256']}`\n")
    handle.write(f"- Scenarios evaluated: **{summary['scenarios']}** (exactly 1,000; all hashes verified)\n")
    handle.write("- Every per-scenario SHA-256 is in the CSV (`scenario_sha256`) and JSON (`rows[].scenario_sha256`).\n\n")
    handle.write("## Baseline provenance\n\n")
    handle.write(f"- Official Greedy: {output['baseline_provenance']['official_greedy']}\n")
    handle.write(f"- Greedy+HC: {output['baseline_provenance']['greedy_hc']}\n")
    handle.write("- Historical results were **not** reused; no full per-scenario Greedy+HC file with matching hashes was available.\n")
    handle.write(f"- Official Greedy coverage: **1,000/1,000**, all complete.\n")
    handle.write(f"- Greedy+HC coverage: **{summary['greedy_hc_complete']}/1,000** complete.\n\n")
    handle.write("## Distance summary (km)\n\n")
    handle.write("| Series | Total | Mean | Median | Std dev | Min | Max |\n")
    handle.write("|---|---:|---:|---:|---:|---:|---:|\n")
    for name, key in (("Greedy", "greedy_distance"), ("Greedy+HC", "greedy_hc_distance"), ("Greedy+SA", "sa_distance")):
        item = summary[key]
        handle.write(f"| {name} | {item['total']:.2f} | {item['mean']:.2f} | {item['median']:.2f} | {item['stdev']:.2f} | {item['min']:.2f} | {item['max']:.2f} |\n")
    handle.write(f"\n- SA vs Greedy: **{fmt_pct(summary['sa_vs_greedy_pct'])}**\n")
    handle.write(f"- SA vs Greedy+HC: **{fmt_pct(summary['sa_vs_greedy_hc_pct'])}**\n\n")
    handle.write("### Initial Greedy construction\n\n")
    handle.write(f"- Existing Greedy initializer (`build_initial`, best of four mode/preference constructions): **{summary['sa_initial_distance']['total']:.2f} km** total, mean **{summary['sa_initial_distance']['mean']:.2f} km**.\n")
    handle.write("- The official archive Greedy baseline is a separate baseline and is not this initializer.\n")
    handle.write(f"- SA improvement over its own initial solution: **{fmt_pct(summary['sa_vs_initial_pct'])}**.\n\n")
    handle.write("## Win / tie / regression counts\n\n")
    handle.write("| Comparison | Wins | Ties | Regressions | Beat rate |\n")
    handle.write("|---|---:|---:|---:|---:|\n")
    for label, key, rate in (("SA vs Greedy", "vs_greedy", "beats_greedy_pct"), ("SA vs Greedy+HC", "vs_greedy_hc", "beats_greedy_hc_pct")):
        item = summary[key]
        handle.write(f"| {label} | {item.get('win', 0)} | {item.get('tie', 0)} | {item.get('regression', 0)} | {summary[rate]:.2f}% |\n")
    handle.write("\n## Makespan and completion\n\n")
    handle.write("| Series | Mean min | Median min | Complete |\n")
    handle.write("|---|---:|---:|---:|\n")
    handle.write(f"| Greedy | {summary['greedy_makespan']['mean']:.2f} | {summary['greedy_makespan']['median']:.2f} | 1000/1000 |\n")
    handle.write(f"| Greedy+HC | {summary['greedy_hc_makespan']['mean']:.2f} | {summary['greedy_hc_makespan']['median']:.2f} | {summary['greedy_hc_complete']}/1000 |\n")
    handle.write(f"| Greedy+SA | {summary['sa_makespan']['mean']:.2f} | {summary['sa_makespan']['median']:.2f} | {summary['sa_complete']}/1000 |\n\n")
    handle.write("## Runtime\n\n")
    handle.write("| Series | Mean ms | Median ms | Total s | Construction mean ms | Search mean ms |\n")
    handle.write("|---|---:|---:|---:|---:|---:|\n")
    for label, field, construction, search in (
        ("Greedy (official)", "greedy_runtime_ms", None, None),
        ("Greedy+HC", "greedy_hc_runtime_ms", "greedy_hc_construction_ms", "greedy_hc_search_ms"),
        ("Greedy+SA", "sa_runtime_ms", "sa_construction_ms", "sa_search_ms"),
    ):
        item = summary[field]
        c = f"{summary[construction]['mean']:.1f}" if construction else "—"
        s = f"{summary[search]['mean']:.1f}" if search else "—"
        handle.write(f"| {label} | {item['mean']:.1f} | {item['median']:.1f} | {item['total']/1000:.1f} | {c} | {s} |\n")
    handle.write(f"\n- SA route evaluations: **{summary['sa_evaluations']['total']:,}** total, mean **{summary['sa_evaluations']['mean']:.1f}** per scenario; iterations: **{summary['sa_iterations']['total']:,}** total.\n\n")
    handle.write("## Group results\n\n")
    for group_name, key in (("Difficulty", "by_difficulty"), ("Period", "by_period")):
        handle.write(f"### {group_name}\n\n")
        handle.write("| Group | N | SA mean km | Greedy mean km | HC mean km | SA vs Greedy | SA vs HC | SA W/T/L vs HC |\n")
        handle.write("|---|---:|---:|---:|---:|---:|---:|---:|\n")
        for name, item in output[key].items():
            vs = item["vs_greedy_hc"]
            handle.write(f"| {name} | {item['scenarios']} | {item['sa_distance']['mean']:.2f} | {item['greedy_distance']['mean']:.2f} | {item['greedy_hc_distance']['mean']:.2f} | {fmt_pct(item['sa_vs_greedy_pct'])} | {fmt_pct(item['sa_vs_greedy_hc_pct'])} | {vs.get('win',0)}/{vs.get('tie',0)}/{vs.get('regression',0)} |\n")
        handle.write("\n")
    regressions = [row for row in output["rows"] if row["sa_vs_hc"] == "regression"]
    handle.write(f"## Scenarios regressing vs Greedy+HC ({len(regressions)})\n\n")
    handle.write("| Scenario | Difficulty | Period | SA km | Greedy+HC km | Delta km |\n")
    handle.write("|---|---|---|---:|---:|---:|\n")
    for row in regressions:
        handle.write(f"| {row['case_id']} | {row['difficulty']} | {row['period']} | {row['sa_distance_km']:.2f} | {row['greedy_hc_distance_km']:.2f} | {row['sa_vs_hc_km']:+.2f} |\n")
    if not regressions:
        handle.write("| none | | | | | |\n")
    handle.write("\n## Per-scenario results\n\n")
    handle.write("Full per-scenario rows are in `results/sa_greedy_1000.csv` and `results/sa_greedy_1000.json`.\n")
    handle.write("\n## Limitations\n\n")
    handle.write("- Greedy+HC is generated with the existing `build_initial(greedy)` + `hill_climb(max_moves=4)` baseline, not a historical per-scenario table.\n")
    handle.write("- SA and HC use the existing simulator and score semantics; official Greedy comes from the archive evaluator CSV.\n")
    handle.write("- Metrics are deterministic except for SA's fixed seed; runtime depends on machine load.\n")


def estimate(cases, greedy):
    by_difficulty = defaultdict(list)
    for case in cases:
        if len(by_difficulty[case["difficulty"]]) < (3 if case["difficulty"] != "edge" else 3):
            by_difficulty[case["difficulty"]].append(case)
    sample = [case for group in by_difficulty.values() for case in group]
    print(f"estimate sample: {len(sample)} cases", flush=True)
    times = []
    for case in sample:
        started = perf_counter()
        row = run_case(case, greedy[case["id"]])
        elapsed = perf_counter() - started
        times.append((case["difficulty"], elapsed))
        print(f"  {case['id']}: {elapsed:.2f}s", flush=True)
    counts = Counter(case["difficulty"] for case in cases)
    means = {group: mean(t for g, t in times if g == group) for group in counts}
    estimated = sum(means[group] * counts[group] for group in counts)
    print(f"estimated full sequential wall time: {estimated/60:.1f} min", flush=True)
    print(f"group mean seconds: {json.dumps(means, sort_keys=True)}", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--estimate", action="store_true")
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--output", type=Path, default=Path("results/sa_greedy_1000"))
    args = parser.parse_args(argv)
    cases, greedy, metadata = load_archive(args.archive)
    print(f"verified {len(cases)} scenarios; official greedy {len(greedy)}/1000 complete", flush=True)
    if args.estimate:
        estimate(cases, greedy)
        return 0
    rows = []
    started = perf_counter()
    for index, case in enumerate(cases, 1):
        rows.append(run_case(case, greedy[case["id"]]))
        if index % 25 == 0 or index == len(cases):
            print(f"{index}/{len(cases)} elapsed {perf_counter()-started:.1f}s", flush=True)
    if len(rows) != 1000 or len({row["case_id"] for row in rows}) != 1000:
        raise SystemExit(f"run did not produce exactly 1000 unique rows: {len(rows)}")
    output = write_outputs(rows, metadata, args.output)
    print(f"wrote {args.output}.csv/.json/.md", flush=True)
    print(f"SA total {output['summary']['sa_distance']['total']:.2f} km; "
          f"{output['summary']['sa_vs_greedy_pct']:+.2f}% vs Greedy; "
          f"{output['summary']['sa_vs_greedy_hc_pct']:+.2f}% vs Greedy+HC", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
