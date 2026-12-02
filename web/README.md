# Web Demo

The HTML, CSS, and JavaScript visualizer shows van movements and loads, station counts, road closures, and route sheets. It takes a scenario and a solution with explicit paths as JSON files. You can also load a separate reroute log.

Open `index.html` in your browser. Select Road closure, Open roads, Capacity limit, or Evening traffic, then select **Play**. A short description explains what changes in each run. Keep the files in `web/` together when moving or sharing the demo.

Before playback, the visualizer checks edge connectivity and availability, capacity, station stock, and deadlines. Use the official `benchmark.py` for submission results.

After updating the base scenario or preset definitions, regenerate `demo/bundle.js` from the repository root with `$env:PYTHONPATH = 'src'` and `python web/demo/build_bundle.py`.
