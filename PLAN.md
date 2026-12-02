# Hackathon Plan

## Goal

Move scooters from stations with surplus stock to stations with a deficit. Meet the scenario deadline and van capacity limits, reduce total distance, and show how the router responds to a road closure during a trip.

## Plan

1. Create a private GitHub repository for development and submission, push the scaffold to `main`, add teammates, and set up pull requests and CI.
2. Load and validate `benchmarks_v2` scenarios and build an initial transfer plan. Account for the time window, starting van positions, pickups, and drop-offs.
3. Implement A* and a trip simulation driven by closure events. Recalculate affected paths from the next accessible node and record the traveled edges and reroute events.
4. Use local search to improve total distance by changing the order of transfers and reallocating them across vans. Consider only complete plans that respect capacity and the deadline. Break distance ties on makespan.
5. Check the nine control cases and all 1,000 published scenarios. Compare against `greedy` on the same inputs using explicit paths and report outcomes by difficulty.
6. Build a web demo that loads the scenario, solution, and reroute log as JSON. Use the supplied visualizer as a reference for the data formats.
7. Prepare `TeamName.PDF`, the GitHub repository link, and the live demo. Cover team contributions, algorithms, results, strengths and limitations, future work, and features borrowed from other teams, if any.

## Demo criteria

- Show the assigned stations, pickups and drop-offs, road sequence, and travel times for each van.
- Opening `web/index.html` from disk loads the Road closure demo automatically. The chooser also offers Open roads, Capacity limit, and Evening traffic.
- Show a closure that changes the remaining path during simulation. The log shows the event, junction, and chosen detour.
- The evaluator confirms `complete: true`, zero remaining deficit, and completion within the deadline. The display shows `distance_km` and `makespan_minutes`.
- Fit the demo and talk into 10 minutes, with a separate five-minute Q&A.

## Team responsibilities

The team is Dior Armani Envelope. Confirm names and actual contributions before submission. The work covers input and export formats, pathfinding and events, transfer optimization, benchmark verification, web visualization, and defense materials.

## Course deadlines

- December 2, 2026, 19:00. Post the consolidated team roster PDF in Telegram.
- December 3, 08:50. Submit `TeamName.PDF` in Moodle. Use the GitHub repository link in the presentation. Keep the submission repository private until the deadline and make it public afterward.
- December 3, 10:30. Instructors announce the defense order and rooms. Defenses begin at 11:00.
