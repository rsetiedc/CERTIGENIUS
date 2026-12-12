import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Trash2 } from "lucide-react";
import { api, formatDate, progressOf } from "../api";
import { Alert, EmptyState, Loading, PageHeader, Progress, StatusPill } from "../components/ui";

export default function Batches() {
  const [batches, setBatches] = useState(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("All statuses");

  useEffect(() => {
    api.batches().then(setBatches).catch((err) => setError(err.message));
  }, []);

  async function remove(batch) {
    if (!window.confirm(`Delete batch "${batch.name}" and all of its certificates?`)) return;
    try {
      await api.deleteBatch(batch.id);
      setBatches((list) => (list || []).filter((item) => item.id !== batch.id));
    } catch (err) {
      setError(err.message);
    }
  }

  const statuses = ["All statuses", ...new Set((batches || []).map((b) => b.status).filter(Boolean))];
  const filtered = (batches || []).filter(
    (b) =>
      (!search ||
        b.name.toLowerCase().includes(search.toLowerCase()) ||
        String(b.id) === search.trim()) &&
      (status === "All statuses" || b.status === status),
  );

  return (
    <>
      <PageHeader
        kicker="Operations"
        title="Batches"
        subtitle="Every imported batch, its status and progress."
        meta={batches ? `${batches.length} batch(es)` : undefined}
      />

      {error && <Alert tone="error">{error}</Alert>}
      {!batches && !error && <Loading />}

      {batches && batches.length === 0 && (
        <EmptyState
          title="No batches yet"
          action={<Link className="btn btn-primary btn-sm" to="/import"><Plus size={14} /> Import participants</Link>}
        >
          Import participants to create your first batch.
        </EmptyState>
      )}

      {batches && batches.length > 0 && (
        <>
          <div className="toolbar">
            <input
              className="input"
              placeholder="Search by name or ID"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select className="select" value={status} onChange={(e) => setStatus(e.target.value)}>
              {statuses.map((s) => (
                <option key={s} value={s}>{s === "All statuses" ? s : s.charAt(0).toUpperCase() + s.slice(1)}</option>
              ))}
            </select>
          </div>

          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>ID</th><th>Name</th><th>Event</th><th>Status</th>
                  <th className="num">Total</th><th>Progress</th><th>Created</th><th />
                </tr>
              </thead>
              <tbody>
                {filtered.map((b) => {
                  const { total, done, pct } = progressOf(b);
                  return (
                    <tr key={b.id}>
                      <td>{b.id}</td>
                      <td className="name-cell"><Link to={`/batches/${b.id}`}>{b.name}</Link></td>
                      <td>{b.event_type === "isa" ? "ISA" : "Non-ISA"}</td>
                      <td><StatusPill status={b.status} /></td>
                      <td className="num">{total}</td>
                      <td style={{ minWidth: 150 }}>
                        <div className="row" style={{ gap: 8, flexWrap: "nowrap" }}>
                          <Progress value={pct} />
                          <span className="progress-label">{done}/{total}</span>
                        </div>
                      </td>
                      <td>{formatDate(b.created_at, true)}</td>
                      <td>
                        <div className="inline-actions">
                          <Link to={`/batches/${b.id}`}>Open</Link>
                          <button
                            className="btn btn-danger btn-sm"
                            onClick={() => remove(b)}
                            title="Delete batch"
                            aria-label={`Delete batch ${b.name}`}
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
                {filtered.length === 0 && (
                  <tr><td colSpan={8} className="table-empty">No batches match these filters.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
