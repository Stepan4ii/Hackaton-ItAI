<p align="center">
  <img src="docs/figures/app.png" alt="Scooter Rebalancing dashboard showing a route map with a closed road, a van detour, run distance and road events" width="100%">
</p>

<h1 align="center">Scooter Rebalancing</h1>

<p align="center"><em>Van routing and road-closure simulation for the Introduction to AI hackathon at Innopolis University.</em></p>

<p align="center">
  <a href="https://github.com/Stepan4ii/Hackaton-ItAI/actions/workflows/ci.yml"><img src="https://github.com/Stepan4ii/Hackaton-ItAI/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-a5d8b2?style=flat-square" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.13-a5d8b2?style=flat-square" alt="Python 3.13">
  <img src="https://img.shields.io/badge/react-19-a5d8b2?style=flat-square" alt="React 19">
  <img src="https://img.shields.io/badge/vite-7-a5d8b2?style=flat-square" alt="Vite 7">
</p>

## Overview

The project takes a `benchmarks_v2` scenario — road network, station stock, targets, vans and service window — and produces a dispatch plan: which scooters each van picks up and drops off, and which roads it travels. The plan is then replayed in a browser, including live detours when a road closes.

- **Planner.** Greedy assignment followed by hill-climbing local search. Distance is optimised first, fleet finish time breaks ties.
- **Routing.** A* over the directed graph with road closures, van capacity, station stock and deadlines.
- **Playback.** Vans move along explicit edge paths; closures, detours, loads and station counts update over time.
- **Stress test.** Closes one additional road direction per trial and reports whether the original plan still finishes.
- **Static web app.** React 19 + Vite with bundled scenarios, JSON import, route sheets, stress tests and a saved dark/light theme toggle. The production build is plain HTML/CSS/JS with no backend.

## Quick start

Requirements: **Python 3.13** for the planner and **Node 22+** for the web demo. The Python side uses only the standard library.

### Solver

```bash
export PYTHONPATH=src
python3 -m compileall -q src
python3 -m unittest discover -s tests -v
```

On PowerShell, set `$env:PYTHONPATH = 'src'` instead.

### Web demo

```bash
cd web
npm install
npm run dev
# http://localhost:5173
```

The Road closure preset loads automatically. Switch between the four built-in scenarios, press **Play**, or scrub the timeline. **Import** loads a scenario, solution and optional reroute log from disk. **Details** opens route sheets and the closure stress test.

To build the static site:

```bash
npm run build     # writes web/dist/
npm run preview   # serves the build locally
```

## Solve a benchmark

Course materials are not committed. Extract the benchmark archive in the repository root first.

```bash
tar -xf benchmarks_v2.zip
python3 -m scooter_rebalance benchmarks_v2/cases/edge_closure_detour.json \
  --output results/detour.solution.json \
  --reroutes results/detour.reroutes.json \
  --report results/detour.report.json
python3 benchmarks_v2/benchmark.py evaluate \
  benchmarks_v2/cases/edge_closure_detour.json results/detour.solution.json
```

The solution lists stops and traveled edges. The reroute log records detours. The report includes travel times, distance and route sheets.

Run the whole dataset:

```bash
python3 -m scooter_rebalance.benchmarks benchmarks_v2
```

This writes `results/comparison.csv` and `results/summary.json`. Add `--pattern 'edge_*'` for the nine control scenarios. Published numbers are in [docs/benchmark-results.md](docs/benchmark-results.md).

## Road closure stress test

The stress test keeps the existing closures, van assignments and stop order, then closes one directed road at a chosen minute in each trial. A* may still find a detour at a junction. The report shows the distance and finish-time change for completed trials and the failure reason otherwise.

```bash
export PYTHONPATH=src
python3 -m scooter_rebalance.stress web/demo/case.json --at-minute 1.4 --output results/stress.json
```

## CI and deployment

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request:

1. compiles and tests the Python package;
2. regenerates `web/src/demoPresets.js` and fails if the committed data is stale;
3. installs, builds and uploads the React app;
4. deploys `web/dist/` to nginx over SSH on pushes to `main` when the `DEPLOY_ENABLED` repository variable is set.

Production is `https://introtoai.mikyss.ru` (pending server availability). Setup, secrets and TLS steps are in [docs/HOSTING.md](docs/HOSTING.md); the nginx config is in [`deploy/`](deploy/).

## Project layout

```text
src/scooter_rebalance/   planner, simulator, A*, stress test, CLI
tests/                   unittest suite
web/                     React + Vite demo
web/demo/                source scenarios and the preset generator
web/src/                 UI, canvas map, generated presets
docs/                    hosting, benchmarks, defense material
deploy/                  nginx site config
.github/workflows/       CI/CD
```

## Team and project records

The team is **Dior Armani Envelope**. Scope, status and decisions are in [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md) and [NOTES.md](NOTES.md). The defense material lives in [docs/defense.html](docs/defense.html), [docs/defense-draft.pdf](docs/defense-draft.pdf) and [docs/defense-runbook.md](docs/defense-runbook.md).

## License

The team code is available under the [MIT License](LICENSE).
