import { Loader2 } from "lucide-react";
import { statusMeta } from "../api";

export function Seal({ size = 30 }) {
  return (
    <span className="seal">
      <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
        <circle cx="24" cy="24" r="22" stroke="currentColor" strokeWidth="1.3" />
        <circle cx="24" cy="24" r="16.5" stroke="currentColor" strokeWidth="1" strokeDasharray="1.6 2.7" />
        <path
          d="M24 15.5l1.9 3.9 4.3.6-3.1 3 .7 4.3-3.8-2-3.8 2 .7-4.3-3.1-3 4.3-.6z"
          fill="currentColor"
          opacity="0.85"
        />
        <text x="24" y="35.5" textAnchor="middle" fontFamily="Georgia, serif" fontSize="8" letterSpacing="1" fill="currentColor">
          CG
        </text>
      </svg>
    </span>
  );
}

export function PageHeader({ kicker, title, subtitle, meta }) {
  return (
    <div className="page-head">
      <Seal size={32} />
      <div>
        {kicker && <div className="kicker">{kicker}</div>}
        <h1>{title}</h1>
        {subtitle && <p className="sub">{subtitle}</p>}
      </div>
      {meta && <span className="head-meta">{meta}</span>}
    </div>
  );
}

export function SectionHead({ title, hint }) {
  return (
    <div className="section-head">
      <h2>{title}</h2>
      {hint && <span>{hint}</span>}
    </div>
  );
}

export function StatusPill({ status }) {
  const [label, tone] = statusMeta(status);
  return (
    <span className={`pill pill-${tone}`}>
      <span className="dot" />
      {label}
    </span>
  );
}

export function Stats({ items }) {
  return (
    <div className="stats">
      {items.map(([label, value]) => (
        <div className="stat" key={label}>
          <span className="stat-label">{label}</span>
          <span className="stat-value">
            {typeof value === "number" ? value.toLocaleString() : value}
          </span>
        </div>
      ))}
    </div>
  );
}

export function Alert({ tone = "info", children }) {
  return <div className={`alert alert-${tone}`}>{children}</div>;
}

export function EmptyState({ title, children, action }) {
  return (
    <div className="empty">
      <Seal size={30} />
      <h4>{title}</h4>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

export function Progress({ value }) {
  return (
    <div className="progress">
      <span style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
    </div>
  );
}

export function Loading({ label = "Loading" }) {
  return (
    <div className="loading">
      <Loader2 size={16} className="spin" /> {label}
    </div>
  );
}

const BAR_COLORS = {
  sent: "#2F6B4F",
  generated: "#23305E",
  pending: "#8A6A2F",
  failed: "#943F3F",
};

export function StatusBar({ counts }) {
  const merged = {};
  let total = 0;
  Object.entries(counts || {}).forEach(([key, n]) => {
    if (!n) return;
    const k = BAR_COLORS[key] ? key : "pending";
    merged[k] = (merged[k] || 0) + n;
    total += n;
  });
  if (!total) return null;
  return (
    <>
      <div className="statusbar">
        {["sent", "generated", "pending", "failed"].map((key) =>
          merged[key] ? (
            <span key={key} style={{ width: `${(merged[key] / total) * 100}%`, background: BAR_COLORS[key] }} />
          ) : null,
        )}
      </div>
      <div className="legend">
        {["sent", "generated", "pending", "failed"].map((key) =>
          merged[key] ? (
            <span key={key}>
              <i style={{ background: BAR_COLORS[key] }} />
              {key.charAt(0).toUpperCase() + key.slice(1)} {merged[key]}
            </span>
          ) : null,
        )}
      </div>
    </>
  );
}

export function StepsBand({ items }) {
  return (
    <div className="band">
      <div className="steps">
        {items.map(([title, body], i) => (
          <div className="step" key={title}>
            <span className="step-num">{String(i + 1).padStart(2, "0")}</span>
            <h4>{title}</h4>
            <p>{body}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

export function DetailCard({ title, pairs }) {
  return (
    <div className="detail-card">
      <h4>{title}</h4>
      {pairs.map(([k, v]) => (
        <div className="kv" key={k}>
          <span>{k}</span>
          <span>{v}</span>
        </div>
      ))}
    </div>
  );
}
