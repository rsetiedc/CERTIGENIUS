const BASE = "/api";

async function handle(res) {
  const type = res.headers.get("content-type") || "";
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    if (type.includes("application/json")) {
      try {
        const body = await res.json();
        if (body.error) message = body.error;
      } catch {
        /* keep default message */
      }
    }
    throw new Error(message);
  }
  if (type.includes("application/json")) return res.json();
  return res;
}

export const api = {
  stats: () => fetch(`${BASE}/stats`).then(handle),
  groups: () => fetch(`${BASE}/template-groups`).then(handle),
  uploadGroup: (formData) =>
    fetch(`${BASE}/template-groups`, { method: "POST", body: formData }).then(handle),
  deleteGroup: (id) =>
    fetch(`${BASE}/template-groups/${id}`, { method: "DELETE" }).then(handle),
  batches: () => fetch(`${BASE}/batches`).then(handle),
  createBatch: (formData) =>
    fetch(`${BASE}/batches`, { method: "POST", body: formData }).then(handle),
  batch: (id) => fetch(`${BASE}/batches/${id}`).then(handle),
  generate: (id) =>
    fetch(`${BASE}/batches/${id}/generate`, { method: "POST" }).then(handle),
  deleteBatch: (id) =>
    fetch(`${BASE}/batches/${id}`, { method: "DELETE" }).then(handle),
  verify: (id) => fetch(`${BASE}/verify/${id}`).then(handle),
  zipUrl: (id) => `${BASE}/batches/${id}/zip`,
  downloadUrl: (id) => `${BASE}/certificates/${id}/download`,
  previewUrl: (id) => `${BASE}/templates/${id}/preview`,
};

const STATUS = {
  pending: ["Pending", "amber"],
  generating: ["Generating", "navy"],
  generated: ["Generated", "green"],
  distributing: ["Distributing", "amber"],
  completed: ["Completed", "green"],
  sent: ["Sent", "green"],
  failed: ["Failed", "red"],
};

export function statusMeta(status) {
  return STATUS[status] || [status || "Unknown", "muted"];
}

export function formatDate(iso, withTime = false) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
}

export function progressOf(batch) {
  const total = batch.total_count || 0;
  const done = (batch.generated_count || 0) + (batch.sent_count || 0);
  return { total, done, pct: total ? Math.min(100, Math.round((done / total) * 100)) : 0 };
}
