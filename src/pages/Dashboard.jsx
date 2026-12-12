import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BadgeCheck, Plus } from "lucide-react";
import { api, formatDate } from "../api";
import {
  Alert, EmptyState, Loading, SectionHead, Stats, StatusBar, StepsBand,
} from "../components/ui";
import CertificatePreview from "../components/CertificatePreview";
import BatchList from "../components/BatchList";

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  useEffect(() => {
    let alive = true;
    api.stats()
      .then((data) => alive && setStats(data))
      .catch((err) => alive && setError(err.message));
    return () => { alive = false; };
  }, []);

  return (
    <>
      <section className="hero">
        <div>
          <div className="eyebrow">Certificate studio for event teams</div>
          <h1>Certificates worth keeping.</h1>
          <p>
            Design templates, import participants, and deliver personalized
            certificates from one place.
          </p>
          <div className="hero-actions">
            <button className="btn btn-primary" onClick={() => navigate("/import")}>
              <Plus size={16} /> New batch
            </button>
            <button className="btn btn-secondary" onClick={() => navigate("/verify")}>
              <BadgeCheck size={16} /> Verify a certificate
            </button>
          </div>
          <div className="hero-facts">
            <span>Templates</span><span>Batches</span><span>ZIP downloads</span><span>Verification</span>
          </div>
        </div>
        <CertificatePreview />
      </section>

      {error && <Alert tone="error">{error}</Alert>}
      {!stats && !error && <Loading />}

      {stats && (
        <>
          <SectionHead title="Overview" />
          <Stats
            items={[
              ["Participants", stats.participants],
              ["Batches", stats.batches],
              ["Certificates", stats.certificates],
              ["Templates", stats.templates],
            ]}
          />
          <StatusBar counts={stats.status_counts} />

          <SectionHead title="Recent batches" hint="Last 5" />
          {stats.recent_batches.length ? (
            <BatchList batches={stats.recent_batches} />
          ) : (
            <EmptyState
              title="No batches yet"
              action={<Link className="btn btn-primary btn-sm" to="/import">Import participants</Link>}
            >
              Import participants to create your first batch.
            </EmptyState>
          )}

          <SectionHead title="How it works" />
          <StepsBand
            items={[
              ["Upload a template", "Add certificate designs as PNG, JPG or PDF and group them by prize position."],
              ["Import data", "Bring in participants from a CSV or Excel file with names, emails and custom fields."],
              ["Generate", "Personalized PDFs are rendered for every participant and kept with the batch."],
              ["Distribute", "Download the whole batch as a ZIP, or share the verification page."],
            ]}
          />

          <div className="footnote">
            CertGen · Automated certificate generation and distribution
            {stats.recent_batches[0] && <> · Updated {formatDate(stats.recent_batches[0].created_at)}</>}
          </div>
        </>
      )}
    </>
  );
}
