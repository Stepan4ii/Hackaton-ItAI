# Progress

Updated December 3, 2026.

## Completed

- Reviewed the lecture, evaluation rules, benchmark README, and visualizer guide.
- Agreed on GitHub for development, Python for the solver, HTML, CSS, and JavaScript for the demo, and MIT for the team's code.
- Created the scaffold, project notes, and GitHub Actions workflow. Initialized `main` in `HACKATON`. The Python package compiled and passed its import test.
- Configured `origin` for `Stepan4ick/Hackaton-ItAI`, confirmed the repository was private, and pushed `main`. The owner reported adding all four teammates as collaborators.
- Implemented v2 parsing, greedy transfer assignment, A*, closure simulation, and exports for paths, route sheets, and reroutes. The official evaluator confirmed a complete plan for `edge_closure_detour` at 4.90 km and 8.00 minutes. The solver logged one detour.
- Added Greedy + hill climbing and evaluated all 1,000 scenarios independently. All plans were complete. Total distance fell by 35.64% against `greedy`. Mean makespan in Hard cases increased by 1.87 minutes. See [benchmark results](docs/benchmark-results.md).
- Built the web demo for van loads, road events, and route sheets. The official evaluator checked the built-in scenario. Chrome checks covered file uploads, playback, and mobile layout.
- Prepared an eight-slide deck, draft PDF, and 10-minute defense runbook for Dior Armani Envelope.
- Translated the project files, demo data, and defense materials into English.
- Added direct opening of `web/index.html` with automatic loading of the built-in demo.
- Simplified the web layout and added four selectable scenarios. The official evaluator confirmed complete plans for all four.
- Added a road closure stress test that replays the original dispatch assignments. The built-in examples show both a successful detour and a lost route. The test is available in the offline demo and as a separate CLI command.
- Confirmed with the owner that the existing GitHub repository will be used for submission. Updated the defense materials with the GitHub link.
- Updated `origin` after the transfer to `Stepan4ii`, synchronized the feature branch, and fast-forwarded `main`. Seven unit tests and nine control cases passed. The slides link to the organization repository.
- Added Regret-2 construction, simulated annealing, Tabu search, a 1,000-case Greedy+HC/SA comparison, and the preliminary 12-scenario experiments. Selected Greedy+SA as the CLI/API default; the suite has 47 tests. See [benchmark results](docs/benchmark-results.md) and [experiments](docs/experiments.md).
- Merged the planner and benchmark updates into `main` in pull request #1. All 47 tests and nine control cases passed locally.
- Recorded `quaaow`'s contributions from commit `c0baeb0` on the team slide.

## In progress

- Confirming `BratishkaDurovaTg`'s contribution for the submission slides.

## Remaining

- Fill in `BratishkaDurovaTg`'s contribution and export the final PDF under the team name for Moodle.
- Make the GitHub repository linked in the slides public after the deadline.

## Blockers

- `BratishkaDurovaTg`'s contribution needs confirmation from the team. The draft deck leaves that entry open.
