import { useEffect, useRef, useState } from "react";
import { readTimeline } from "./model.js";

const EMPTY = {case: null, solution: null, reroutes: null};

export default function ImportDialog({open, onClose, onLoad}) {
  const dialogRef = useRef(null);
  const formRef = useRef(null);
  const [draft, setDraft] = useState(EMPTY);
  const [error, setError] = useState("");

  useEffect(() => {
    const dialog = dialogRef.current;
    if (open && !dialog.open) {
      setDraft(EMPTY);
      setError("");
      formRef.current?.reset();
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  async function pick(key, input) {
    const file = input.files?.[0];
    input.value = "";
    if (!file) return;
    try {
      const data = JSON.parse((await file.text()).replace(/^\uFEFF/, ""));
      setDraft((current) => ({...current, [key]: {data, name: file.name}}));
      setError("");
    } catch {
      setError(`Could not read JSON: ${file.name}`);
    }
  }

  function submit(event) {
    event.preventDefault();
    if (!draft.case || !draft.solution) {
      setError("Select both the scenario and the solution JSON files.");
      return;
    }
    try {
      readTimeline(draft.case.data, draft.solution.data, draft.reroutes?.data ?? null);
    } catch (err) {
      setError(err.message);
      return;
    }
    onLoad({
      case: draft.case.data,
      solution: draft.solution.data,
      reroutes: draft.reroutes?.data ?? null,
      names: {
        case: draft.case.name,
        solution: draft.solution.name,
        reroutes: draft.reroutes?.name ?? null,
      },
    });
  }

  const fileRow = (key, label, hint) => (
    <label className="file-row">
      <span className="file-row-head">
        {label}
        {hint && <small>{hint}</small>}
      </span>
      <span className="file-picker">
        <span className={`file-name ${draft[key] ? "" : "empty"}`}>
          {draft[key]?.name ?? `Choose ${label.toLowerCase()} JSON`}
        </span>
        <span className="file-action">Browse</span>
        <input
          className="file-input"
          type="file"
          accept=".json,application/json"
          onChange={(event) => pick(key, event.target)}
        />
      </span>
    </label>
  );

  return (
    <dialog
      ref={dialogRef}
      className="import-dialog"
      onClose={onClose}
      onClick={(event) => {
        if (event.target === dialogRef.current) onClose();
      }}
    >
      <form ref={formRef} onSubmit={submit}>
        <header className="dialog-head">
          <h2>Import data</h2>
          <p>Load a scenario, its solution, and an optional reroute log from disk.</p>
        </header>
        <div className="dialog-body">
          {fileRow("case", "Scenario", "required")}
          {fileRow("solution", "Solution", "required")}
          {fileRow("reroutes", "Reroute log", "optional")}
          {draft.reroutes && (
            <button
              className="btn btn-ghost dialog-clear"
              type="button"
              onClick={() => setDraft((current) => ({...current, reroutes: null}))}
            >
              Remove reroute log
            </button>
          )}
          {error && <p className="dialog-error" role="alert">{error}</p>}
        </div>
        <div className="dialog-actions">
          <button className="btn btn-ghost" type="button" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" type="submit" disabled={!draft.case || !draft.solution}>
            Load scenario
          </button>
        </div>
      </form>
    </dialog>
  );
}
