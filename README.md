# Scooter Rebalancing

A prototype for the Introduction to AI hackathon at Innopolis University. It redistributes scooters across stations before the next time window, reduces total van distance, and demonstrates rerouting after a road closure.

The planner and simulator run on Python 3.13 in `src/scooter_rebalance/`. The demo in `web/` loads scenario and solution JSON files and runs on HTML, CSS, and JavaScript. The `unittest` suite lives in `tests/`.

## Quick start

Run these PowerShell commands from the repository root.

```powershell
$env:PYTHONPATH = 'src'
python -m compileall -q src
python -m unittest discover -s tests -v
```

To solve a course benchmark, extract its archive in the repository root and run the solver and evaluator.

```powershell
tar -xf benchmarks_v2.zip
python -m scooter_rebalance benchmarks_v2/cases/edge_closure_detour.json --output results/detour.solution.json --reroutes results/detour.reroutes.json --report results/detour.report.json
python benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/edge_closure_detour.json results/detour.solution.json
```

The solution lists stops and the edges traveled. The reroute log records detours. The report includes travel times, distance, and detailed route sheets.

Run `python -m scooter_rebalance.benchmarks benchmarks_v2` to generate `results/comparison.csv` and `results/summary.json`. Use `--pattern 'edge_*'` to run the nine control scenarios. See the [benchmark summary](docs/benchmark-results.md) for the published dataset results.

## Road closure stress test

The stress test takes an existing dispatch plan and closes one directed road at a chosen minute in each trial. It tests roads the reference plan would enter at or after that minute. It keeps existing closures, van assignments, and stop order. A* can still find detours at junctions. The report shows the change in distance and fleet finish time for completed trials, and the reason a trial failed. The results describe this dispatch plan under the tested incidents. To run it on a bundled example:

```powershell
$env:PYTHONPATH = 'src'
python -m scooter_rebalance.stress web/demo/case.json --at-minute 1.4 --output results/stress.json
```

## Web demo

Open `web/index.html` in a browser, choose a scenario, and select **Play**. The Road closure preset loads automatically. The road closes at minute 1.4 and the van takes a detour from the junction at minute 2.4. Compare it with Open roads, Capacity limit, and Evening traffic.

To play back a benchmark, open **Import files** and select its scenario, solution, and reroute log. Open **Route sheets** for the full stop sequence. Course materials and generated run results are kept out of Git.

Open **Road closure stress test** to compare additional closures in any built-in scenario.

## Team and project status

The team is Dior Armani Envelope. See [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), and [NOTES.md](NOTES.md) for the scope, status, and decisions. The [draft slides](docs/defense-draft.pdf) and [defense runbook](docs/defense-runbook.md) are in `docs/`.

The team code is available under the [MIT License](LICENSE).
