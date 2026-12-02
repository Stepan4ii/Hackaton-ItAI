# Web Demo

The HTML, CSS, and JavaScript visualizer shows van movements and loads, station counts, road closures, and route sheets. It takes a scenario and a solution with explicit paths as JSON files. You can also load a separate reroute log.

Open `index.html` in your browser and select **Play**. The built-in example loads automatically. Keep the files in `web/` together when moving or sharing the demo.

Before playback, the visualizer checks edge connectivity and availability, capacity, station stock, and deadlines. Use the official `benchmark.py` for submission results.

After updating the built-in JSON files, regenerate `demo/bundle.js` by running `python web/demo/build_bundle.py` from the repository root.
