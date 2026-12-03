# Project Notes

## Conventions

- Use English for project documentation, UI strings, code comments, demo data, and presentation materials.
- The solver, model, and simulator use Python 3.13 and the standard library. They live in `src/scooter_rebalance/`. Use `snake_case` for Python modules and functions.
- The frontend lives in `web/` and uses React 19 with Vite. Uploaded scenarios are solved by `src/scooter_rebalance/api.py`; Vite proxies `/api` in development and nginx proxies it in production.
- The `unittest` suite lives in `tests/` under `test_*.py`. CI workflows live in `.github/workflows/`.
- Benchmark summaries and defense materials live in `docs/`. Generated run files go in `results/`.
- The default branch is `main`. Name working branches `feat/<topic>`, `fix/<topic>`, or `docs/<topic>`. Make changes through pull requests after the initial push.
- Prefix commits with `feat:`, `fix:`, `docs:`, or `chore:`. Summarize the change and mention any updated project notes. Commit changes to the plan, status, or decisions alongside the relevant code.
- MIT applies to the team's code. Git ignores local copies of the course materials and generated run results.

## Tools and skills

- PowerShell, Git, Python 3.13, and `uv` are available. Git author details are configured locally. `gh`, `glab`, Ruff, and Black were absent from PATH.
- The PDF skill was used to review the lecture. The local Codex runtime provides Python and Poppler for PDF checks.
- GitHub settings are managed in the browser. Git handles branches and pushes. The supplied `benchmark.py` and visualizer guide inform evaluation and the demo formats.

## GitHub setup

- [Stepan4ii/Hackaton-ItAI](https://github.com/Stepan4ii/Hackaton-ItAI) belongs to the `Stepan4ii` organization. The local `origin` uses the organization URL over HTTPS.
- On December 2, the anonymous Git request required sign-in after the repository became private. The initial `main` push succeeded through Git Credential Manager. Development continued in `feat/routing-prototype`.
- The owner reported adding all four teammates. The recorded usernames are `kkmlmust`, `BratishkaDurovaTg`, and `quaaow`. The fourth teammate's username and invitation acceptance have not been independently verified.
- GitHub personal repositories have one owner and a collaborator role with write access. Assignable repository Admin roles are available for organization-owned repositories. [GitHub documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/repository-access-and-collaboration/permission-levels-for-a-personal-account-repository)
- Use pull requests for routine changes to `main`. At the owner's request, the submission integration fast-forwarded `main` to include the synchronized feature branch. Branch protection is pending confirmation. [GitHub documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches)
- The `Python checks` workflow runs on pushes to `main` and pull requests into `main`. The suite has 47 tests locally; the remote Actions status was not independently checked.
- The planned repository topics are `hackathon`, `scooter-rebalancing`, and `routing`.
- The owner confirmed that GitHub is accepted for submission. Use the existing repository. Keep it private until the deadline and make it public afterward.

## Formats and verification

- `benchmarks_v2` input includes `nodes`, `edges`, `stations`, `trucks`, `events`, `period`, and `deadline_minutes`. Each direction has its own edge ID and travel times for each period.
- A solution contains a top-level `routes` array with `truck_id` and `stops`. A stop contains `station_id`, a `pickup` or `drop`, and explicit `edge_ids`. Use `[]` when the station is at the current node. Apply drop-offs before pickups.
- The solver records route changes in a separate `reroutes` log. A van can finish a road segment it has entered. It cannot enter a segment once it has closed.
- Check completion, stock, capacity, and deadlines before comparing metrics. Optimize `distance_km` first and break ties with `makespan_minutes`. Use `greedy` as the baseline.
- See [README.md](README.md) for commands. Use `python benchmarks_v2/benchmark.py evaluate <case.json> <solution.json>` for independent verification.

## Routing

- The greedy constructor matches surplus stations to deficits and ranks assignments by time or distance per scooter. Each transfer fits in one van and ends with a complete drop-off. Pickups draw from initial surpluses and drop-offs fill initial deficits, so operations across vans are compatible.
- A* uses a lower bound computed by a reverse search in the original graph. Road closures preserve the bound. Route by time or distance and use the other metric to break ties.
- The simulator considers only closure events that have occurred by the time a van attempts to enter its next edge. At the next junction, it recalculates the path if a closure affects the remaining segment. The solver logs the reroute and the official evaluator verifies the explicit path.
- The production default is Greedy construction followed by simulated annealing (SA). Regret-2 + hill climbing remains available with `--optimizer hill-climb --initial regret`. The SA and Tabu implementations live in `metaheuristics.py`.
- Hill climbing reorders transfers, moves them across vans, and tries exchanges. It accepts up to four improvements by default. Transfers remain indivisible pickup and drop-off pairs. Only feasible candidates compete on distance and then makespan. Greedy+HC is the historical 1,000-scenario result: 65,160.20 km, 35.64% below official Greedy.
- Greedy+SA is the production default. On the same 1,000 scenarios it produced 64,006.19 km, 36.78% below official Greedy and 1.77% below Greedy+HC with the same initializer. Both runs passed the official evaluator. The 12-scenario initializer/Tabu experiments are in [experiments](docs/experiments.md).
- `python -m scooter_rebalance.benchmarks benchmarks_v2` verifies the manifest's SHA-256 hashes and replays plans with the actual explicit paths. It remains a legacy official-evaluator comparison and now uses the default optimizer (Greedy+SA); `full_benchmark.py` reproduces the published 1,000-case HC/SA table.

## Web demo

- The file formats follow the visualizer guide. Four presets use the same Riverside map to demonstrate a closure, open roads, a capacity limit, or evening traffic. The Python solver produces the routes and reroute logs. The chooser, map, and run summary are visible on startup. File imports and route sheets open on demand.
- Run the demo with `npm install` and `npm run dev` in `web/`. The Vite build writes `web/dist/`. After changing the base scenario or its variants, set `PYTHONPATH` to `src` and run `python web/demo/build_bundle.py` from the repository root; it regenerates `web/src/demoPresets.js`. Commit the regenerated data with its sources.
- Browser checks covered file imports, reroute playback, seeking and resetting, a mobile viewport, and invalid JSON. The Playwright skill and the bundled Playwright library with Chrome were used without installing additional tools.

## Defense

- The team is Dior Armani Envelope. The editable slides link to the submission repository on GitHub. Commit `c0baeb0` documents `quaaow`'s road closure stress testing, routing regression tests, and redesign of the original web demo. The slide still needs `BratishkaDurovaTg`'s confirmed contribution.
- The [draft PDF](docs/defense-draft.pdf) is exported from the [HTML slides](docs/defense.html). Headless Chrome is available in the current environment; the Playwright browser package is not. Poppler renders all eight pages for visual checks. The [defense runbook](docs/defense-runbook.md) includes `edge_closure_detour`.
