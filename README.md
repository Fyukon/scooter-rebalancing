# Scooter rebalancing simulator

Run the local demo with Python 3.9 or newer. It uses the Python standard library and runs the dispatch screen in your browser.

~~~sh
python3 server.py
~~~

Open http://127.0.0.1:8765. To use another port, pass `--port 8766`. Run the regression checks with `python3 -m unittest -v`.

## Demonstrate a road closure

Choose the detour scenario. Follow the van as it picks up eight scooters at A and enters A→B. At minute 1, B→C closes. At B, the van takes B→D→C with all eight scooters on board and delivers them at minute 7. For a live intervention, start the normal run and close a road using the dashboard controls. The closure uses the current simulation time.

| Scenario | Actual distance | Full completion | Deficit at deadline |
|---|---:|---:|---:|
| Normal | 2 km | 4 min | 0 |
| Detour | 4 km | 7 min | 0 |
| Both exits from B closed | 1 km | Incomplete | 8 |

## Connect the team modules

- `demo.py` supplies the small scenario, reference route lookup, handwritten baseline plan and identity optimizer. Baseline and improved runs initially produce the same result.
- `server.py` connects the providers. Replace the provider imports here as each teammate's implementation becomes available. The planner and optimizer receive the initial scenario. The simulator receives a separate sequence of closures and reveals each at its scheduled time.
- `simulator.py` owns stock, van loads and chronological execution. The dashboard reads its frames and never updates inventory itself.
- `static/` contains the browser interface. A request to `POST /api/run` accepts a preset, an optional method and a list of additional closure events. Replaying the same inputs starts from the same initial state.

See [AGENTS.md](AGENTS.md) for the team contracts and [implementation proposals](solutions_potential.md) for planner and routing alternatives.

## Build the shared Site

Run `npm ci` and `npm run build` from the repository root. Serve the resulting directory with `python3 -m http.server 8766 --directory dist`. The hosted build runs the same Python dispatch entry point in a browser worker using bundled Pyodide. Each visitor has an independent session. Manual closures work without a running backend or an external runtime CDN.

The hosted runtime downloads the three application modules from `dist/python/`. When connecting new provider files, add them to the build and worker module lists. To release an update, build from the desired GitHub commit, synchronize its source with the Sites repository, then save and deploy that version.
