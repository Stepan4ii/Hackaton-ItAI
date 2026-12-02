# Web Demo

React 19 + Vite front end for the scooter rebalancing demo. It shows van movements, station stock, closures, detours, run metrics, route sheets and a closure stress test. Four scenarios are bundled at build time. Uploading a custom scenario sends it to the Python solver API, which returns routes and reroutes.

## Development

Start the solver API from the repository root:

```bash
export PYTHONPATH=src
python3 -m scooter_rebalance.api --port 8000
```

Then start Vite:

```bash
cd web
npm install
npm run dev      # http://localhost:5173
```

Vite proxies `/api` to `127.0.0.1:8000`. Bundled scenarios work without the API; uploads need it.

## Production build

```bash
npm run build    # writes dist/
npm run preview  # serves dist/ locally
```

`dist/` is what the deploy workflow uploads to the server. `npm run preview` also proxies `/api` to the local solver.

## Demo data

Fixtures live in `demo/`. After changing the base scenario or the solver, regenerate the bundled presets from the repository root:

```bash
PYTHONPATH=src python3 web/demo/build_bundle.py
```

CI fails if `src/demoPresets.js` is stale.
