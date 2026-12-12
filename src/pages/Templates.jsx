import { useEffect, useRef, useState } from "react";
import { Trash2, Upload } from "lucide-react";
import { api, formatDate } from "../api";
import { Alert, EmptyState, Loading, PageHeader, SectionHead } from "../components/ui";

const EMPTY_FORM = {
  name: "",
  description: "",
  placeholders: "participant_name, prize_position, event_name, date",
};

export default function Templates() {
  const [groups, setGroups] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const fileRef = useRef(null);

  async function load() {
    try {
      setGroups(await api.groups());
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => { load(); }, []);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    const files = fileRef.current?.files;
    if (!files || !files.length) {
      setError("Select at least one template file.");
      return;
    }
    const body = new FormData();
    body.append("name", form.name);
    body.append("description", form.description);
    body.append("placeholders", form.placeholders);
    [...files].forEach((file) => body.append("files", file));
    setBusy(true);
    try {
      const group = await api.uploadGroup(body);
      setNotice(`Uploaded ${group.templates.length} template(s) to ${group.name}.`);
      setForm(EMPTY_FORM);
      if (fileRef.current) fileRef.current.value = "";
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id, name) {
    if (!window.confirm(`Delete template group "${name}"? Certificates already generated are kept.`)) return;
    try {
      await api.deleteGroup(id);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <>
      <PageHeader
        kicker="Library"
        title="Templates"
        subtitle="Upload certificate designs and organize them into groups."
        meta={groups ? `${groups.length} group(s)` : undefined}
      />

      {error && <Alert tone="error">{error}</Alert>}
      {notice && <Alert tone="ok">{notice}</Alert>}

      <form className="card" onSubmit={submit}>
        <div className="form-grid">
          <div className="field">
            <label className="label" htmlFor="group-name">Group name</label>
            <input
              id="group-name"
              className="input"
              placeholder="e.g., Summer Workshop 2026"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </div>
          <div className="field">
            <label className="label" htmlFor="group-desc">Description (optional)</label>
            <input
              id="group-desc"
              className="input"
              placeholder="Any notes about this template"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
        </div>
        <div className="field">
          <label className="label" htmlFor="group-fields">Placeholder fields (comma-separated)</label>
          <input
            id="group-fields"
            className="input"
            value={form.placeholders}
            onChange={(e) => setForm({ ...form, placeholders: e.target.value })}
          />
          <span className="field-hint">Field names that will be replaced with participant data.</span>
        </div>
        <div className="field">
          <label className="label" htmlFor="group-files">Template files (PNG, JPG, PDF)</label>
          <input id="group-files" ref={fileRef} type="file" multiple accept=".png,.jpg,.jpeg,.pdf" />
          <span className="field-hint">
            Name files like 1st_prize.png or participation.pdf to auto-detect positions.
          </span>
        </div>
        <div className="form-actions">
          <button className="btn btn-primary" type="submit" disabled={busy}>
            <Upload size={16} /> {busy ? "Uploading…" : "Upload templates"}
          </button>
        </div>
      </form>

      <SectionHead title="Template groups" hint={groups ? `${groups.length} total` : undefined} />

      {!groups && <Loading />}
      {groups && groups.length === 0 && (
        <EmptyState title="No template groups yet">
          Upload a certificate design above to get started.
        </EmptyState>
      )}

      <div className="stack">
        {(groups || []).map((group) => {
          const images = group.templates.filter((t) => ["png", "jpg", "jpeg"].includes(t.file_type.toLowerCase()));
          return (
            <div className="card" key={group.id}>
              <div className="row-between">
                <div>
                  <strong style={{ fontSize: "1rem" }}>{group.name}</strong>
                  <div className="muted">{group.description || "No description"}</div>
                  <div className="muted">
                    {formatDate(group.created_at, true)} · {group.templates.length} template(s)
                  </div>
                </div>
                <button className="btn btn-danger btn-sm" onClick={() => remove(group.id, group.name)}>
                  <Trash2 size={14} /> Delete
                </button>
              </div>

              {images.length > 0 && (
                <div className="thumb-row">
                  {images.map((t) => (
                    <img key={t.id} className="thumb" src={api.previewUrl(t.id)} alt={`${t.position} template`} />
                  ))}
                </div>
              )}

              <details className="inline">
                <summary>View template details</summary>
                <div className="stack" style={{ marginTop: 10 }}>
                  {group.templates.map((t) => (
                    <div key={t.id} style={{ borderTop: "1px solid var(--line)", paddingTop: 8 }}>
                      <strong style={{ fontSize: "0.86rem" }}>{t.position}</strong>{" "}
                      <span className="muted">{t.file_type.toUpperCase()}</span>
                      {t.placeholders.length > 0 && (
                        <div className="tag-list">
                          {t.placeholders.map((p) => <span className="tag" key={p}>{p}</span>)}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </details>
            </div>
          );
        })}
      </div>
    </>
  );
}
