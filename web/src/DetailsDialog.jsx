import { useEffect, useRef } from "react";
import { formatNumber } from "./model.js";

function StressReport({model, stress}) {
  const completed = stress.trials.filter((trial) => trial.complete).length;
  const summary = stress.trials.length
    ? `${completed} of ${stress.trials.length} trials finished within ` +
      `${formatNumber(stress.deadline_minutes)} min.`
    : "The reference routes enter no roads at or after this minute.";
  const delta = (value, units) => `${value > 0 ? "+" : ""}${formatNumber(value)} ${units}`;

  return (
    <>
      <p className="details-intro">
        Each trial closes one road direction at minute {formatNumber(stress.at_minute)} and keeps the original van
        assignments and stop order. {summary}
      </p>
      {stress.trials.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Road</th>
                <th scope="col">Outcome</th>
                <th scope="col">Distance change</th>
                <th scope="col">Finish time change</th>
              </tr>
            </thead>
            <tbody>
              {stress.trials.map((trial) => {
                const road = model.roads.get(trial.edge_id);
                return (
                  <tr key={trial.edge_id}>
                    <th scope="row">{road ? `${road.from} → ${road.to}` : trial.edge_id}</th>
                    <td>
                      {trial.complete ? "Finished" : "Could not finish"}
                      {!trial.complete && <small>{trial.reason}</small>}
                    </td>
                    <td>{trial.complete ? delta(trial.distance_delta_km, "km") : "—"}</td>
                    <td>{trial.complete ? delta(trial.finish_delta_minutes, "min") : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function RouteSheets({model}) {
  return (
    <div className="routes">
      {model.fleet.map((truck) => (
        <article className="route" key={truck.id}>
          <h3>
            {truck.name} <span>({truck.id})</span>
          </h3>
          <p className="route-meta">
            {formatNumber(truck.distance)} km · {formatNumber(truck.time)} min
          </p>
          {truck.stops.length ? (
            <ol>
              {truck.stops.map((stop, index) => {
                const actions = [
                  stop.pickup ? `Pick up ${stop.pickup}` : "",
                  stop.drop ? `Drop off ${stop.drop}` : "",
                ].filter(Boolean);
                return (
                  <li key={`${stop.station}-${index}`}>
                    {stop.station}{actions.length ? ` · ${actions.join(" / ")}` : ""}
                    <small>
                      {(stop.edges.join(" → ") || "At the current node")} ·{" "}
                      {formatNumber(stop.duration)} min
                    </small>
                  </li>
                );
              })}
            </ol>
          ) : (
            <p className="empty">No trips assigned.</p>
          )}
        </article>
      ))}
    </div>
  );
}

export default function DetailsDialog({open, onClose, model, stress, tab, onTabChange}) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    else if (!open && dialog.open) dialog.close();
  }, [open]);

  if (!model) return null;
  const active = tab === "stress" && stress ? "stress" : "routes";

  return (
    <dialog
      ref={dialogRef}
      className="details-dialog"
      onClose={onClose}
      onClick={(event) => {
        if (event.target === dialogRef.current) onClose();
      }}
    >
      <header className="details-dialog-head">
        <div>
          <h2>Run details</h2>
          <p>{model.scenario.id}</p>
        </div>
        <div className="details-tabs" role="tablist" aria-label="Run details">
          <button
            type="button"
            role="tab"
            aria-selected={active === "routes"}
            onClick={() => onTabChange("routes")}
          >
            Route sheets
          </button>
          {stress && (
            <button
              type="button"
              role="tab"
              aria-selected={active === "stress"}
              onClick={() => onTabChange("stress")}
            >
              Stress test
            </button>
          )}
        </div>
        <button className="details-close" type="button" onClick={onClose} aria-label="Close details">
          ×
        </button>
      </header>
      <div className="details-dialog-body" role="tabpanel">
        {active === "stress" ? <StressReport model={model} stress={stress} /> : <RouteSheets model={model} />}
      </div>
    </dialog>
  );
}
