# Dior Armani Envelope Defense

Open the [editable slides](defense.html) in a browser. The slides link to the submission repository on GitHub and the hosted live demo at [introtoai.mikyss.ru](https://introtoai.mikyss.ru). Print to PDF with backgrounds, the CSS page size, and headers and footers turned off. Use the team name for the Moodle PDF filename.

## Prepare the live demo

You can present directly from the hosted production deployment at [https://introtoai.mikyss.ru](https://introtoai.mikyss.ru), or run the app locally as a fallback.

To run locally, start the solver API in one terminal:

```powershell
$env:PYTHONPATH = 'src'
python -m scooter_rebalance.api --host 127.0.0.1 --port 8000
```

Open `web/` with the Vite dev server in another:

```bash
cd web
npm install
npm run dev
# http://localhost:5173
```

Road closure is the default scenario. Open roads shows the same demand without the closure. Extract the archive once, then prepare the official control scenario for the defense and verify its solution and log.

```powershell
Expand-Archive benchmarks_v2.zip -DestinationPath . -Force
$env:PYTHONPATH = 'src'
python -m scooter_rebalance benchmarks_v2/cases/edge_closure_detour.json --output results/detour.solution.json --reroutes results/detour.reroutes.json --report results/detour.report.json
python benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/edge_closure_detour.json results/detour.solution.json
```

In the demo, open **Import**, upload `edge_closure_detour.json`, and select **Solve and load**. Verify 4.90 km, 8.00 minutes, zero remaining deficit, and one reroute. The API must be running; the four built-in scenarios work without it. Select **Play**. Road X-D closes at minute one. At minute two, the first van reaches X and takes the X-C-D detour. At the end, show the station counts, empty vans, and the **Route sheets** tab under **Details**.

For an optional 30-second extension, select **Open roads**, open **Details**, and choose **Stress test**. Closing J → K at minute 1.4 adds 1.10 km and 3.00 minutes. Switch to **Road closure** with the panel open to show how another closure can break the only remaining detour. Each row keeps the planned pickup and drop-off sequence and reruns the same A* routing policy with one additional directed closure.

## Ten-minute schedule

| Time | What to cover |
| --- | --- |
| 0:00-1:15 | Goal, road graph, van capacity, and deadlines. |
| 1:15-3:30 | Greedy assignment, A*, and simulated annealing. Explain optimization priorities. |
| 3:30-6:00 | Run the control scenario and show the closure, detour, and route sheets. |
| 6:00-7:30 | Compare the benchmark metrics and explain the trade-off in the Hard group. |
| 7:30-9:00 | Limitations, future work, team contributions, and the source repository. |
| 9:00-10:00 | Buffer for switching between the browser and slides. |

A five-minute Q&A follows the talk.

## Source repository for submission

The last slide links to [Stepan4ii/Hackaton-ItAI](https://github.com/Stepan4ii/Hackaton-ItAI) and the hosted demo at [introtoai.mikyss.ru](https://introtoai.mikyss.ru). The planner and benchmark updates from `feat/regret-k-greedy` (PR #1) are merged into `main`. Keep the repository private until the deadline and make it public afterward.
