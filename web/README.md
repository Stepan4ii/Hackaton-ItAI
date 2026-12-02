# Web Demo

The HTML, CSS, and JavaScript visualizer shows van movements and loads, station counts, road closures, and route sheets. It takes a scenario and a solution with explicit paths as JSON files. You can also load a separate reroute log.

Run this command from the repository root.

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

Open [the local demo](http://127.0.0.1:8000). If you open the HTML file from disk, select the JSON files in `demo/` manually. Before playback, the visualizer checks edge connectivity and availability, capacity, station stock, and deadlines. Use the official `benchmark.py` for submission results.
