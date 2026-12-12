import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Download, Trash2, Wand2 } from "lucide-react";
import { api, formatDate, progressOf, statusMeta } from "../api";
import {
  Alert, DetailCard, Loading, PageHeader, Progress, SectionHead, Stats, StatusPill,
} from "../components/ui";

export default function BatchDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState("");

  const load = useCallback(async () => {
    try {
      setDetail(await api.batch(id));
    } catch (err) {
      setError(err.message);
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const batch = detail?.batch;
  const participants = detail?.participants || [];
  const certificates = detail?.certificates || [];
  const { total, done, pct } = batch ? progressOf(batch) : { total: 0, done: 0, pct: 0 };
  const downloadable = certificates.filter(
    (c) => c.has_file && ["generated", "sent"].includes(c.status),
  );

  async function run(label, fn) {
    setBusy(label);
    setError("");
    setMessage("");
    try {
      const result = await fn();
      if (label === "generate") {
        setMessage(`Generated ${result.generated} certificate(s), ${result.failed} failed.`);
      }
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy("");
    }
  }

  async function removeBatch() {
    if (!window.confirm("Delete this batch and all of its certificates?")) return;
    try {
      await api.deleteBatch(id);
      navigate("/batches");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <>
      <Link className="back-link" to="/batches">
        <ArrowLeft size={14} /> Back to batches
      </Link>

      {!batch && !error && <Loading />}
      {error && <Alert tone="error">{error}</Alert>}

      {batch && (
        <>
          <PageHeader
            kicker="Operations"
            title={`Batch #${batch.id}`}
            subtitle={batch.name}
            meta={statusMeta(batch.status)[0]}
          />

          {message && <Alert tone="ok">{message}</Alert>}

          <Stats
            items={[
              ["Participants", batch.total_count],
              ["Generated", batch.generated_count],
              ["Failed", batch.failed_count],
              ["Created", formatDate(batch.created_at)],
            ]}
          />

          <div className="progress-row">
            <Progress value={pct} />
            <span className="progress-label">{done}/{total} complete</span>
          </div>

          <div className="grid-2" style={{ marginTop: 18 }}>
            <DetailCard
              title="Template group"
              pairs={[["Group", detail.template_group_name || "None assigned"]]}
            />
            <DetailCard
              title="Event type"
              pairs={[["Type", batch.event_type === "isa" ? "ISA Event" : "Non-ISA Event"]]}
            />
          </div>

          <SectionHead title="Actions" />
          <div className="inline-actions">
            <button
              className="btn btn-primary"
              disabled={!!busy || ["generating", "distributing"].includes(batch.status)}
              onClick={() => run("generate", () => api.generate(id))}
            >
              <Wand2 size={16} /> {busy === "generate" ? "Generating…" : "Generate certificates"}
            </button>
            {downloadable.length > 0 ? (
              <a className="btn btn-secondary" href={api.zipUrl(id)}>
                <Download size={16} /> Download all as ZIP
              </a>
            ) : (
              <button className="btn btn-secondary" disabled>
                <Download size={16} /> Download all as ZIP
              </button>
            )}
            <button className="btn btn-danger" onClick={removeBatch} disabled={!!busy}>
              <Trash2 size={16} /> Delete batch
            </button>
          </div>

          <SectionHead title="Participants" hint={`${participants.length} total`} />
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr><th>ID</th><th>Name</th><th>Email</th><th>Position</th><th>Extra data</th></tr>
              </thead>
              <tbody>
                {participants.map((p) => (
                  <tr key={p.id}>
                    <td>{p.id}</td>
                    <td className="name-cell">{p.name}</td>
                    <td>{p.email}</td>
                    <td>{p.prize_position || "Participation"}</td>
                    <td>
                      {Object.entries(p.extra_data || {})
                        .filter(([, v]) => v)
                        .map(([k, v]) => `${k}: ${v}`)
                        .join(", ") || "—"}
                    </td>
                  </tr>
                ))}
                {participants.length === 0 && (
                  <tr><td colSpan={5} className="table-empty">No participants in this batch.</td></tr>
                )}
              </tbody>
            </table>
          </div>

          <SectionHead title="Certificates" hint={`${certificates.length} total`} />
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr><th>ID</th><th>Participant</th><th>Status</th><th>File</th><th>Error</th><th /></tr>
              </thead>
              <tbody>
                {certificates.map((c) => (
                  <tr key={c.id}>
                    <td>{c.id}</td>
                    <td className="name-cell">{c.participant_name}</td>
                    <td><StatusPill status={c.status} /></td>
                    <td>{c.has_file ? "Available" : "—"}</td>
                    <td style={{ maxWidth: 280, color: "var(--red)" }}>{c.error_message || ""}</td>
                    <td>
                      {c.download_url && (
                        <a href={c.download_url}><Download size={15} /></a>
                      )}
                    </td>
                  </tr>
                ))}
                {certificates.length === 0 && (
                  <tr><td colSpan={6} className="table-empty">No certificates yet. Generate them above.</td></tr>
                )}
              </tbody>
            </table>
          </div>

          {downloadable.length > 0 && (
            <>
              <SectionHead title="Downloads" />
              <div className="inline-actions">
                {downloadable.map((c) => (
                  <a key={c.id} className="btn btn-secondary btn-sm" href={c.download_url}>
                    <Download size={14} /> {c.participant_name}
                  </a>
                ))}
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}
