import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BadgeCheck, Download } from "lucide-react";
import { api, formatDate } from "../api";
import { Alert, DetailCard, PageHeader, Seal, SectionHead } from "../components/ui";

export default function Verify() {
  const [params, setParams] = useSearchParams();
  const [input, setInput] = useState(params.get("cert_id") || "");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function verify(rawId) {
    const certId = String(rawId || "").trim();
    if (!certId) {
      setError("Enter a certificate ID.");
      return;
    }
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const data = await api.verify(certId);
      setResult(data);
      setParams({ cert_id: certId });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    const initial = params.get("cert_id");
    if (initial) verify(initial);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="narrow">
      <PageHeader
        kicker="Verification"
        title="Verify certificate"
        subtitle="Check a certificate ID against the issued records."
      />

      <div className="card">
        <form
          className="row"
          style={{ alignItems: "flex-end" }}
          onSubmit={(e) => { e.preventDefault(); verify(input); }}
        >
          <div className="field" style={{ flex: 1, marginBottom: 0 }}>
            <label className="label" htmlFor="cert-id">Certificate ID</label>
            <input
              id="cert-id"
              className="input"
              inputMode="numeric"
              placeholder="e.g., 12"
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
          </div>
          <button className="btn btn-primary" type="submit" disabled={busy}>
            <BadgeCheck size={16} /> {busy ? "Checking…" : "Verify"}
          </button>
        </form>
      </div>

      {error && <Alert tone="error">{error}</Alert>}

      {result && (
        <>
          <div className="verify-card">
            <Seal size={42} />
            <h2>{result.certificate.valid ? "Certificate verified" : "Certificate on record"}</h2>
            <p>
              Issued to {result.recipient.name} · {result.recipient.achievement || "Participation"}
            </p>
            <div className="verify-meta">
              <span>Certificate <strong>#{result.certificate.id}</strong></span>
              <span>Issued <strong>{formatDate(result.certificate.issued)}</strong></span>
              <span>Batch <strong>{result.batch.name}</strong></span>
            </div>
          </div>

          <div className="grid-2">
            <DetailCard
              title="Certificate"
              pairs={[
                ["Status", result.certificate.valid ? "Valid" : "Invalid"],
                ["Issued", formatDate(result.certificate.issued)],
                ["Template", result.certificate.template || "—"],
              ]}
            />
            <DetailCard
              title="Recipient"
              pairs={[
                ["Name", result.recipient.name],
                ["Email", result.recipient.email],
                ["Achievement", result.recipient.achievement || "Participation"],
              ]}
            />
          </div>

          {Object.keys(result.recipient.extra_data || {}).length > 0 && (
            <>
              <SectionHead title="Additional information" />
              <DetailCard
                title="Details"
                pairs={Object.entries(result.recipient.extra_data).filter(([, v]) => v)}
              />
            </>
          )}

          {result.download_url && (
            <div style={{ marginTop: 16 }}>
              <a className="btn btn-primary" href={result.download_url}>
                <Download size={16} /> Download certificate PDF
              </a>
            </div>
          )}
        </>
      )}

      <div className="footnote">This certificate was issued by CertGen · Certificate studio</div>
    </div>
  );
}
