# Web Demo

React 19 + Vite front end for the scooter rebalancing demo. It shows van movements, station stock, closures, detours, run metrics, route sheets and a closure stress test. Scenarios are bundled at build time; the import dialog loads a scenario, solution and optional reroute log as JSON.

## Development

```bash
cd web
npm install
npm run dev      # http://localhost:5173
```

## Production build

```bash
npm run build    # writes dist/
npm run preview  # serves dist/ locally
```

`dist/` is what the deploy workflow uploads to the server.

## Demo data

Fixtures live in `demo/`. After changing the base scenario or the solver, regenerate the bundled presets from the repository root:

```bash
PYTHONPATH=src python3 web/demo/build_bundle.py
```

CI fails if `src/demoPresets.js` is stale.
