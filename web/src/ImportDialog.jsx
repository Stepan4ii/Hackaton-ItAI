import { useEffect, useRef, useState } from "react";
import { readTimeline } from "./model.js";

export default function ImportDialog({open, onClose, onSolve, onLoad}) {
  const dialogRef = useRef(null);
  const formRef = useRef(null);
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (open && !dialog.open) {
      setFile(null);
      setError("");
      setBusy(false);
      formRef.current?.reset();
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  async function pick(input) {
    const chosen = input.files?.[0];
    input.value = "";
    if (!chosen) return;
    try {
      const data = JSON.parse((await chosen.text()).replace(/^\uFEFF/, ""));
      setFile({data, name: chosen.name});
      setError("");
    } catch {
      setError(`Could not read JSON: ${chosen.name}`);
    }
  }

  async function submit(event) {
    event.preventDefault();
    if (!file || busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await onSolve(file.data);
      const imported = {
        case: file.data,
        solution: result.solution,
        reroutes: result.reroutes,
      };
      readTimeline(imported.case, imported.solution, imported.reroutes);
      onLoad(imported);
    } catch (err) {
      setError(err.message || "The solver could not solve this scenario.");
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="import-dialog"
      onClose={onClose}
      onCancel={(event) => {
        if (busy) event.preventDefault();
      }}
      onClick={(event) => {
        if (event.target === dialogRef.current && !busy) onClose();
      }}
    >
      <form ref={formRef} onSubmit={submit} aria-busy={busy}>
        <header className="dialog-head">
          <h2>Solve a scenario</h2>
          <p>Upload one benchmarks_v2 scenario JSON. The server runs the planner and returns routes and reroutes.</p>
        </header>
        <div className="dialog-body">
          <label className="file-row">
            <span className="file-row-head">
              Scenario JSON
              <small>required</small>
            </span>
            <span className="file-picker">
              <span className={`file-name ${file ? "" : "empty"}`}>
                {file?.name ?? "Choose a scenario JSON"}
              </span>
              <span className="file-action">Browse</span>
              <input
                className="file-input"
                type="file"
                accept=".json,application/json"
                disabled={busy}
                onChange={(event) => pick(event.target)}
              />
            </span>
          </label>
          <p className="dialog-hint">
            The four bundled scenarios load instantly. Custom scenarios need the solver API.
          </p>
          {error && <p className="dialog-error" role="alert">{error}</p>}
        </div>
        <div className="dialog-actions">
          <button className="btn btn-ghost" type="button" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button className="btn btn-primary" type="submit" disabled={!file || busy}>
            {busy ? "Solving…" : "Solve and load"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
