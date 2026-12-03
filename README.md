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

- **Planner.** Greedy assignment followed by Simulated Annealing (SA). Distance is optimised first, fleet finish time breaks ties. The default CLI and API configuration is Greedy+SA; Regret-2 + hill climbing remains available as an alternative.
- **Routing.** A* over the directed graph with road closures, van capacity, station stock and deadlines.
- **Playback.** Vans move along explicit edge paths; closures, detours, loads and station counts update over time.
- **Stress test.** Closes one additional road direction per trial and reports whether the original plan still finishes.
- **Web app + solver API.** React 19 + Vite front end with bundled scenarios, route sheets, stress tests and a saved dark/light theme. Bundled runs work offline; uploaded scenarios are solved by a small standard-library Python API.

## Quick start

Requirements: **Python 3.13** for the planner and **Node 22+** for the web demo. The Python side uses only the standard library.

### Solver

```bash
export PYTHONPATH=src
python3 -m compileall -q src
python3 -m unittest discover -s tests -v
```

On PowerShell, set `$env:PYTHONPATH = 'src'` instead.

The planner defaults to Greedy+SA. Pass `--optimizer hill-climb --initial regret` to use Regret-2 + hill climbing instead.

### Web demo

Start the solver API in one terminal:

```bash
export PYTHONPATH=src
python3 -m scooter_rebalance.api --host 127.0.0.1 --port 8000
```

Start the app in another:

```bash
cd web
npm install
npm run dev
# http://localhost:5173
```

Vite proxies `/api` to the local solver. The Road closure preset loads automatically. Switch between the four built-in scenarios, press **Play**, or scrub the timeline. Hover a station or van dot for its node, stock/load and map coordinates. **Import** uploads one scenario JSON, sends it to the solver, and displays the returned routes and reroutes. **Details** opens route sheets and the closure stress test.

To build the static site:

```bash
npm run build     # writes web/dist/
npm run preview   # serves the build locally, with the local API proxy
```

### Solver API

The API accepts a single `benchmarks_v2` scenario and returns the standard visualizer-compatible solution object, plus the reroute log and report.

```bash
curl -s -X POST -H 'Content-Type: application/json' \
  --data-binary @web/demo/case.json http://127.0.0.1:8000/api/solve
```

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/solve` | Parse the scenario, run the planner and A*, return `solution`, `reroutes` and `report` |
| `POST` | `/api/stress` | Run a road-closure stress test for `{"case": ..., "at_minute": ...}` and return per-edge trials |
| `GET` | `/api/health` | Liveness check for nginx and CI |

Request bodies are limited to 2 MB. The server binds to `127.0.0.1`; nginx exposes it under `/api/`.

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

Reproduce the validated 1,000-scenario Greedy+HC and Greedy+SA comparison:

```bash
python3 -m scooter_rebalance.full_benchmark --archive benchmarks_v2.zip
```

This writes `results/sa_greedy_1000.csv`, `.json` and `.md`. The runner uses the internal simulator; both 1,000-plan runs were independently replayed through the official evaluator. Published numbers are in [docs/benchmark-results.md](docs/benchmark-results.md), and the preliminary 12-scenario experiments are in [docs/experiments.md](docs/experiments.md).

The older `python3 -m scooter_rebalance.benchmarks benchmarks_v2` command remains as a legacy official-evaluator comparison; it now uses the default optimizer (Greedy+SA).

The 12-scenario initializer/Tabu experiment can be reproduced after extracting the archive:

```bash
python3 -m scooter_rebalance.meta_benchmark benchmarks_v2/cases
```

## Road closure stress test

The stress test keeps the existing closures, van assignments and stop order, then closes one directed road at a chosen minute in each trial. A* may still find a detour at a junction. The report shows the distance and finish-time change for completed trials and the failure reason otherwise.

```bash
export PYTHONPATH=src
python3 -m scooter_rebalance.stress web/demo/case.json --at-minute 1.4 --output results/stress.json
```

## CI and deployment

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request:

1. compiles and tests the Python package, including the solver API;
2. regenerates `web/src/demoPresets.js` and fails if the committed data is stale;
3. installs, builds and uploads the React app;
4. deploys `web/dist/` and `src/scooter_rebalance/` over SSH on pushes to `main` when `DEPLOY_ENABLED` is set;
5. restarts the `scooter-api` service and checks the page and `/api/health`.

Production is `https://introtoai.mikyss.ru` on the VPS `185.204.0.12`. Deployment uses key-only SSH; setup, secrets, TLS and the systemd unit are in [docs/HOSTING.md](docs/HOSTING.md); nginx and the service file are in [`deploy/`](deploy/).

## Project layout

```text
src/scooter_rebalance/   planner, simulator, A*, stress test, CLI, HTTP API
tests/                   unittest suite, including API tests
web/                     React + Vite demo
web/demo/                source scenarios and the preset generator
web/src/                 UI, canvas map, generated presets
docs/                    hosting, benchmarks, experiments, defense material
deploy/                  nginx site config and systemd unit
.github/workflows/       CI/CD
```

## Team and project records

The team is **Dior Armani Envelope**. Scope, status and decisions are in [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md) and [NOTES.md](NOTES.md). The defense material lives in [docs/defense.html](docs/defense.html), [docs/defense-draft.pdf](docs/defense-draft.pdf) and [docs/defense-runbook.md](docs/defense-runbook.md).

## License

The team code is available under the [MIT License](LICENSE).
