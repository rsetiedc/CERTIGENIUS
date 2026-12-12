import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Download, Upload } from "lucide-react";
import { api, formatDate } from "../api";
import { Alert, PageHeader, SectionHead, StatusPill } from "../components/ui";

const SAMPLE_CSV = [
  "Name,Email,Prize Position,Event,Date",
  "John Doe,john@example.com,1st,Annual Conference 2026,2026-12-01",
  "Jane Smith,jane@example.com,2nd,Annual Conference 2026,2026-12-01",
  "Bob Johnson,bob@example.com,Participation,Annual Conference 2026,2026-12-01",
].join("\n");

const EMPTY_FORM = { name: "", event_type: "non_isa", template_group_id: "" };

export default function ImportParticipants() {
  const [groups, setGroups] = useState([]);
  const [batches, setBatches] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState(null);
  const fileRef = useRef(null);

  async function load() {
    try {
      const [groupList, batchList] = await Promise.all([api.groups(), api.batches()]);
      setGroups(groupList);
      setBatches(batchList);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => { load(); }, []);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setCreated(null);
    const file = fileRef.current?.files?.[0];
    if (!file) {
      setError("Select a CSV or Excel file.");
      return;
    }
    const body = new FormData();
    body.append("name", form.name);
    body.append("event_type", form.event_type);
    if (form.template_group_id) body.append("template_group_id", form.template_group_id);
    body.append("file", file);
    setBusy(true);
    try {
      const result = await api.createBatch(body);
      setCreated(result.batch);
      setForm(EMPTY_FORM);
      if (fileRef.current) fileRef.current.value = "";
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function downloadSample() {
    const blob = new Blob([SAMPLE_CSV], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "sample_participants.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <>
      <PageHeader
        kicker="Intake"
        title="Import participants"
        subtitle="Upload a CSV or Excel file with participant data to create a new batch."
        meta={`${batches.length} batch(es)`}
      />

      {error && <Alert tone="error">{error}</Alert>}
      {created && (
        <Alert tone="ok">
          Created batch “{created.name}” with {created.total_count} participants.{" "}
          <Link to={`/batches/${created.id}`}>Open batch</Link>
        </Alert>
      )}

      <form className="card" onSubmit={submit}>
        <div className="form-grid">
          <div className="field">
            <label className="label" htmlFor="batch-name">Batch name</label>
            <input
              id="batch-name"
              className="input"
              placeholder={`e.g., Summer Workshop ${new Date().getFullYear()}`}
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </div>
          <div className="field">
            <label className="label" htmlFor="event-type">Event type</label>
            <select
              id="event-type"
              className="select"
              value={form.event_type}
              onChange={(e) => setForm({ ...form, event_type: e.target.value })}
            >
              <option value="isa">ISA Event</option>
              <option value="non_isa">Non-ISA Event</option>
            </select>
          </div>
          <div className="field">
            <label className="label" htmlFor="template-group">Template group (optional)</label>
            <select
              id="template-group"
              className="select"
              value={form.template_group_id}
              onChange={(e) => setForm({ ...form, template_group_id: e.target.value })}
            >
              <option value="">No template group</option>
              {groups.map((g) => (
                <option key={g.id} value={g.id}>{g.name}</option>
              ))}
            </select>
          </div>
        </div>
        <div className="field">
          <label className="label" htmlFor="participant-file">CSV or Excel file</label>
          <input id="participant-file" ref={fileRef} type="file" accept=".csv,.xlsx,.xls" />
          <span className="field-hint">
            Required columns: Name, Email. Optional: Prize Position and any custom fields.
          </span>
        </div>
        <div className="form-actions">
          <button className="btn btn-primary" type="submit" disabled={busy}>
            <Upload size={16} /> {busy ? "Importing…" : "Import & create batch"}
          </button>
          <button className="btn btn-secondary" type="button" onClick={downloadSample}>
            <Download size={16} /> Sample CSV
          </button>
        </div>
      </form>

      <SectionHead title="Recent batches" hint="Last 5" />
      <div className="table-wrap">
        <table className="data">
          <thead>
            <tr>
              <th>ID</th><th>Name</th><th>Status</th><th className="num">Participants</th><th>Created</th><th />
            </tr>
          </thead>
          <tbody>
            {batches.slice(0, 5).map((b) => (
              <tr key={b.id}>
                <td className="num" style={{ textAlign: "left" }}>{b.id}</td>
                <td className="name-cell">{b.name}</td>
                <td><StatusPill status={b.status} /></td>
                <td className="num">{b.total_count}</td>
                <td>{formatDate(b.created_at)}</td>
                <td><Link to={`/batches/${b.id}`}>Open</Link></td>
              </tr>
            ))}
            {batches.length === 0 && (
              <tr><td colSpan={6} className="table-empty">No batches yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
