# Dior Armani Envelope Defense

Open the [editable slides](defense.html) in a browser. Before exporting, fill in the fifth team member and confirm everyone's contribution. Record any inactive team members as such. Add the GitLab repository link, then print to PDF with backgrounds, the CSS page size, and headers and footers turned off. Use the team name for the Moodle PDF filename.

## Prepare the live demo

```powershell
$env:PYTHONPATH = 'src'
python -m scooter_rebalance benchmarks_v2/cases/edge_closure_detour.json --output results/detour.solution.json --reroutes results/detour.reroutes.json --report results/detour.report.json
python benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/edge_closure_detour.json results/detour.solution.json
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

At [the local demo](http://127.0.0.1:8000), select **Clear log** to remove the built-in example log. Load `edge_closure_detour.json`, `detour.solution.json`, and `detour.reroutes.json`. Verify 4.90 km, 8.00 minutes, zero remaining deficit, and one reroute. Select **Play**. Road X-D closes at minute one. At minute two, van v0 reaches X and takes the X-C-D detour. At the end, show the station counts, empty vans, and route sheets.

If the local server is unavailable, open `web/index.html` from disk and select the same JSON files.

## Ten-minute schedule

| Time | What to cover |
| --- | --- |
| 0:00-1:15 | Goal, road graph, van capacity, and deadlines. |
| 1:15-3:30 | Greedy assignment, A*, and hill climbing. Explain optimization priorities. |
| 3:30-6:00 | Run the control scenario and show the closure, detour, and route sheets. |
| 6:00-7:30 | Compare the benchmark metrics and explain the trade-off in the Hard group. |
| 7:30-9:00 | Limitations, future work, team contributions, and the source repository. |
| 9:00-10:00 | Buffer for switching between the browser and slides. |

A five-minute Q&A follows the talk.

## Source repository for submission

After merging the feature branch on GitHub, create an empty private project on GitLab. Replace the example URL with the project URL.

```powershell
git fetch origin main
git remote add gitlab https://gitlab.com/NAMESPACE/PROJECT.git
git push gitlab refs/remotes/origin/main:refs/heads/main
```

Add the GitLab link to the last slide. The hackathon requires the submission repository to stay private until the deadline and become public afterward.
