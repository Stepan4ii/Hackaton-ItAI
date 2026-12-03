import { memo, useEffect, useMemo, useState } from "react";
import demoPresets from "./demoPresets.js";
import DetailsDialog from "./DetailsDialog.jsx";
import ImportDialog from "./ImportDialog.jsx";
import MapCanvas from "./MapCanvas.jsx";
import { epsilon, formatNumber, periodLabels, readTimeline } from "./model.js";

const SPEEDS = [1, 2, 4, 8];
const NO_CONGESTION = [];

function lastStopAtOrBefore(stops, time) {
  for (let index = stops.length - 1; index >= 0; index -= 1) {
    if (stops[index].time <= time) return stops[index];
  }
  return null;
}

function truckStatus(truck, minute) {
  if (!truck.stops.length) return "Idle";
  if (minute >= truck.time) return "Finished";
  return minute === 0 ? "Ready" : "En route";
}

function describeEvent(event, model) {
  if (event.kind === "closure") {
    const roads = new Set(event.edge_ids.map((id) => {
      const road = model.roads.get(id);
      return road ? [road.from, road.to].sort().join("–") : id;
    }));
    return `Road closed at ${Array.from(roads).join(", ")}`;
  }
  const van = model.fleet.find((truck) => truck.id === event.truck_id);
  return van ? `${van.name} takes a detour from ${event.node_id}` : "Van takes a detour";
}

const StatsCard = memo(function StatsCard({model, hasLog}) {
  return (
    <section className="card stats-card" aria-label="Run summary">
      <span className="stats-label">Total distance</span>
      <div className="stats-value">
        <strong>{model ? formatNumber(model.distance) : "—"}</strong>
        <span>km</span>
      </div>
      <dl className="stat-foot">
        <div>
          <dt>Finish time</dt>
          <dd>{model ? `${formatNumber(model.time)} min` : "—"}</dd>
        </div>
        <div>
          <dt>Final deficit</dt>
          <dd>{model ? model.deficit : "—"}</dd>
        </div>
        <div>
          <dt>Reroutes</dt>
          <dd>{model && hasLog ? model.reroutes.length : "—"}</dd>
        </div>
      </dl>
    </section>
  );
});

function FleetCard({model, minute}) {
  return (
    <section className="card list-card" aria-label="Vans">
      <div className="list-head"><h2>Vans</h2></div>
      {model ? (
        <div className="fleet">
          {model.fleet.map((truck) => {
            const previous = lastStopAtOrBefore(truck.stops, minute + epsilon);
            const amount = previous ? previous.load : truck.initial_load;
            const share = truck.capacity ? Math.min(100, amount / truck.capacity * 100) : 0;
            return (
              <div className="truck" key={truck.id} style={{"--truck-color": truck.colour}}>
                <span className="truck-dot" aria-hidden="true" />
                <div className="truck-main">
                  <p className="truck-name">{truck.name}</p>
                  <p className="truck-meta">{truckStatus(truck, minute)}</p>
                </div>
                <span className="truck-load">{amount}/{truck.capacity}</span>
                <span className="bar" aria-hidden="true"><i style={{width: `${share}%`}} /></span>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="empty">Waiting for a scenario.</p>
      )}
    </section>
  );
}

function EventsCard({model, minute}) {
  return (
    <section className="card list-card" aria-label="Road events">
      <div className="list-head"><h2>Road events</h2></div>
      {model && model.events.length ? (
        <ol className="events">
          {model.events.map((event, index) => (
            <li
              className="event"
              key={`${event.kind}-${event.at_minute}-${index}`}
              data-kind={event.kind}
              data-active={event.at_minute <= minute + epsilon ? "true" : "false"}
            >
              <time>{formatNumber(event.at_minute)} min</time>
              <span>{describeEvent(event, model)}</span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="empty">{model ? "No closures or reroutes." : "Waiting for a scenario."}</p>
      )}
    </section>
  );
}

export default function App() {
  const [presetIndex, setPresetIndex] = useState(0);
  const [imported, setImported] = useState(null);
  const [customStress, setCustomStress] = useState(null);
  const [importOpen, setImportOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [detailsTab, setDetailsTab] = useState("routes");
  const [minute, setMinute] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [theme, setTheme] = useState(() =>
    document.documentElement.dataset.theme === "light" ? "light" : "dark");

  const activePreset = presetIndex === null ? null : demoPresets[presetIndex] ?? null;
  const source = activePreset ?? imported;
  const hasLog = Boolean(source?.reroutes);
  const stress = customStress ?? activePreset?.stress ?? null;

  const {model, error} = useMemo(() => {
    if (!source) return {model: null, error: null};
    try {
      return {model: readTimeline(source.case, source.solution, source.reroutes), error: null};
    } catch (err) {
      return {model: null, error: err.message};
    }
  }, [source]);

  const end = model?.end ?? 0;
  const congestedEdgeIds = activePreset?.congestedEdgeIds ?? NO_CONGESTION;

  useEffect(() => {
    setMinute(0);
    setPlaying(false);
  }, [model]);

  useEffect(() => {
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = theme === "light" ? "#f1f2ec" : "#0a0b0a";
  }, [theme]);

  useEffect(() => {
    if (!playing) return undefined;
    let frame = 0;
    let last = performance.now();
    const tick = (now) => {
      const delta = (now - last) / 1000 * speed;
      last = now;
      setMinute((current) => Math.min(end, current + delta));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, speed, end]);

  useEffect(() => {
    if (minute >= end) setPlaying(false);
  }, [minute, end]);

  function choosePreset(index) {
    setPresetIndex(index);
    setImported(null);
    setCustomStress(null);
    setDetailsOpen(false);
  }

  async function runStressTest(atMinute) {
    if (!source) throw new Error("Load a scenario first.");
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 60000);
    let response;
    try {
      response = await fetch("/api/stress", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({case: source.case, at_minute: atMinute}),
        signal: controller.signal,
      });
    } catch (error) {
      throw new Error(error.name === "AbortError"
        ? "The stress test timed out."
        : "Could not reach the solver API. Check that it is running and try again.");
    } finally {
      clearTimeout(timeout);
    }
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      // The server returned a non-JSON error; use the status below.
    }
    if (!response.ok) {
      throw new Error(payload?.error || `Stress test failed with HTTP ${response.status}`);
    }
    if (!payload || !Array.isArray(payload.trials)) {
      throw new Error("The solver returned an invalid stress test report.");
    }
    setCustomStress(payload);
    return payload;
  }

  async function solveScenario(caseData) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 60000);
    let response;
    try {
      response = await fetch("/api/solve", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(caseData),
        signal: controller.signal,
      });
    } catch (error) {
      throw new Error(error.name === "AbortError"
        ? "The solver timed out."
        : "Could not reach the solver API. Check that it is running and try again.");
    } finally {
      clearTimeout(timeout);
    }
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      // The server returned a non-JSON error; use the status below.
    }
    if (!response.ok) {
      throw new Error(payload?.error || `Solver failed with HTTP ${response.status}`);
    }
    if (!payload?.solution || !Array.isArray(payload.solution.routes)) {
      throw new Error("The solver returned an invalid solution.");
    }
    return payload;
  }

  function loadImported(files) {
    setPresetIndex(null);
    setImported(files);
    setCustomStress(null);
    setImportOpen(false);
    setDetailsOpen(false);
  }

  function openDetails(tab) {
    setDetailsTab(tab);
    setDetailsOpen(true);
  }

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("theme", next);
    } catch {
      // Storage can be unavailable in private browsing; the toggle still works for this page.
    }
    setTheme(next);
  }

  function togglePlay() {
    if (playing) {
      setPlaying(false);
      return;
    }
    if (minute >= end) setMinute(0);
    setPlaying(true);
  }

  const description = activePreset?.description
    ?? (model ? `Solved scenario ${model.scenario.id}` : "Choose a built-in scenario or upload a scenario JSON.");
  const periodName = model
    ? (periodLabels[model.scenario.period] || model.scenario.period).replace(/^./, (letter) => letter.toUpperCase())
    : "";

  return (
    <div className="app">
      <header className="page-head">
        <div>
          <p className="eyebrow">Intro to AI · Innopolis University · Dior Armani Envelope</p>
          <h1>Scooter Rebalancing</h1>
          <p className="lede">
            Plan van routes, simulate road closures, and compare the outcomes.
          </p>
        </div>
        <div className="page-actions">
          <button
            className="btn theme-toggle"
            type="button"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          >
            {theme === "dark" ? (
              <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
                <circle cx="8" cy="8" r="3" fill="none" stroke="currentColor" strokeWidth="1.5" />
                <path
                  d="M8 1.5V3M8 13v1.5M1.5 8H3M13 8h1.5M3.4 3.4l1.1 1.1M11.5 11.5l1.1 1.1M12.6 3.4l-1.1 1.1M4.5 11.5l-1.1 1.1"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinecap="round"
                />
              </svg>
            ) : (
              <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
                <path
                  d="M13 9.7A5.6 5.6 0 0 1 6.3 3a5.6 5.6 0 1 0 6.7 6.7Z"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.5"
                  strokeLinejoin="round"
                />
              </svg>
            )}
          </button>
          <button className="btn" type="button" disabled={!model} onClick={() => openDetails("routes")}>
            <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
              <path
                d="M3 4.5h10M3 8h10M3 11.5h6"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
              />
            </svg>
            Details
          </button>
          <button className="btn" type="button" onClick={() => setImportOpen(true)}>
            <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
              <path
                d="M8 2v8m0 0 3-3m-3 3L5 7M3 12.5h10"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            Import
          </button>
        </div>
      </header>

      <div className="layout">
        <div className="primary">
          <section className="card map-card" aria-label="Route map">
            <div className="map-header">
              <div className="scenario-pills" role="group" aria-label="Scenario">
                {demoPresets.map((preset, index) => (
                  <button
                    key={preset.label}
                    className="pill"
                    type="button"
                    aria-pressed={presetIndex === index}
                    onClick={() => choosePreset(index)}
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
              <div className="map-subhead">
                <p className={`scenario-desc${error ? " is-error" : ""}`} role={error ? "alert" : undefined}>
                  {model && !error && (
                    <span className="scenario-meta">{periodName} · deadline {model.scenario.deadline_minutes} min · </span>
                  )}
                  {error ?? description}
                </p>
                <div className="legend">
                  <span className="closed"><i aria-hidden="true" />Closed</span>
                  <span className="detour"><i aria-hidden="true" />Detour</span>
                  {congestedEdgeIds.length > 0 && (
                    <span className="traffic"><i aria-hidden="true" />Traffic</span>
                  )}
                </div>
              </div>
            </div>
            <div className="map-stage">
              <MapCanvas model={model} minute={minute} congestedEdgeIds={congestedEdgeIds} theme={theme} />
              {!model && <p className="map-empty">Choose a scenario to see the network.</p>}
            </div>
            <div className="controls">
              <button
                className="btn btn-primary"
                type="button"
                onClick={togglePlay}
                disabled={!model || !end}
              >
                {playing ? "Pause" : "Play"}
              </button>
              <button
                className="btn"
                type="button"
                onClick={() => {
                  setPlaying(false);
                  setMinute(0);
                }}
                disabled={!model || !end}
              >
                Reset
              </button>
              <input
                className="seek"
                type="range"
                min="0"
                max={end || 0}
                step="0.01"
                value={minute}
                disabled={!model || !end}
                aria-label="Simulation time"
                onChange={(event) => {
                  setPlaying(false);
                  setMinute(Number(event.target.value));
                }}
              />
              <output className="clock">{formatNumber(minute)} / {formatNumber(end)} min</output>
              <select
                value={speed}
                aria-label="Playback speed"
                onChange={(event) => setSpeed(Number(event.target.value))}
              >
                {SPEEDS.map((value) => (
                  <option key={value} value={value}>{value}×</option>
                ))}
              </select>
            </div>
          </section>
        </div>

        <aside className="sidebar">
          <StatsCard model={model} hasLog={hasLog} />
          <FleetCard model={model} minute={minute} />
          <EventsCard model={model} minute={minute} />
        </aside>
      </div>

      <ImportDialog
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onSolve={solveScenario}
        onLoad={loadImported}
      />
      <DetailsDialog
        open={detailsOpen}
        onClose={() => setDetailsOpen(false)}
        model={model}
        stress={stress}
        onRunStress={source ? runStressTest : null}
        tab={detailsTab}
        onTabChange={setDetailsTab}
      />
    </div>
  );
}
