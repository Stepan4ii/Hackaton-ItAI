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

## Web demo

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

Open [the local demo](http://127.0.0.1:8000) and select **Play**. The built-in scenario loads automatically. The road closes at minute 1.4. At minute 2.4, the van reaches a junction and takes a detour. The plan finishes in 7.50 minutes and covers 6.50 km.

To play back a benchmark, select its scenario, solution, and reroute log. You can also open `web/index.html` directly and select the three JSON files from `web/demo`. Course materials and generated run results are kept out of Git.

## Team and project status

The team is Dior Armani Envelope. See [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), and [NOTES.md](NOTES.md) for the scope, status, and decisions. The [draft slides](docs/defense-draft.pdf) and [defense runbook](docs/defense-runbook.md) are in `docs/`.

The team code is available under the [MIT License](LICENSE).
