import { useEffect, useState } from "react";
import {
  Activity,
  ArrowLeft,
  Download,
  CheckCircle,
  AlertCircle,
  Scan,
  Clock,
  Save,
} from "lucide-react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import Sidebar from "../components/Sidebar";
import { api, type Xray } from "../services/api";
import { blobUrlToDataUrl, downloadMedicalReport } from "../utils/reportDownload";
import "./AnalysisResults.css";

function AnalysisResults() {
  const { xrayId: paramId } = useParams();
  const [searchParams] = useSearchParams();
  const targetIdRaw = paramId || searchParams.get("xrayId");

  const [xray, setXray] = useState<Xray | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [originalUrl, setOriginalUrl] = useState<string | null>(null);
  const [annotatedUrl, setAnnotatedUrl] = useState<string | null>(null);
  const [showAnnotated, setShowAnnotated] = useState(true);

  const [notes, setNotes] = useState("");
  const [savingNotes, setSavingNotes] = useState(false);
  const [notesSavedMsg, setNotesSavedMsg] = useState("");

  // Load X-ray & poll while status === "pending"
  useEffect(() => {
    let active = true;
    let pollTimer: number | undefined;

    async function load(isInitial: boolean) {
      try {
        if (isInitial) {
          await Promise.resolve();
          if (!active) return;
          setLoading(true);
          setError("");
        }
        let current: Xray;
        if (targetIdRaw) {
          current = await api.xray(Number(targetIdRaw));
        } else {
          const all = await api.xrayList();
          if (all.length === 0) {
            if (active) {
              setXray(null);
              setLoading(false);
            }
            return;
          }
          current = all[0];
        }

        if (!active) return;
        setXray(current);
        setLoading(false);

        if (current.status === "pending") {
          pollTimer = window.setTimeout(() => load(false), 1200);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load analysis results");
          setLoading(false);
        }
      }
    }

    load(true);

    return () => {
      active = false;
      if (pollTimer) window.clearTimeout(pollTimer);
    };
  }, [targetIdRaw]);

  // Load protected image blobs
  const xrayImageUrl = xray?.image_url ?? null;
  const xrayAnnotatedUrl = xray?.annotated_image_url ?? null;

  useEffect(() => {
    if (!xrayImageUrl) return;
    let active = true;
    let origBlob: string | null = null;
    let annBlob: string | null = null;

    api
      .imageBlobUrl(xrayImageUrl)
      .then((url) => {
        if (active) {
          origBlob = url;
          setOriginalUrl(url);
        } else {
          URL.revokeObjectURL(url);
        }
      })
      .catch(() => {});

    if (xrayAnnotatedUrl) {
      api
        .imageBlobUrl(xrayAnnotatedUrl)
        .then((url) => {
          if (active) {
            annBlob = url;
            setAnnotatedUrl(url);
          } else {
            URL.revokeObjectURL(url);
          }
        })
        .catch(() => {});
    }

    return () => {
      active = false;
      if (origBlob) URL.revokeObjectURL(origBlob);
      if (annBlob) URL.revokeObjectURL(annBlob);
    };
  }, [xrayImageUrl, xrayAnnotatedUrl]);

  // Load report notes once report_id is ready
  useEffect(() => {
    if (!xray?.report_id) return;
    let active = true;
    api
      .report(xray.report_id)
      .then((rep) => {
        if (active) setNotes(rep.notes || "");
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [xray?.report_id]);

  const handleSaveNotes = async () => {
    if (!xray?.report_id) return;
    setSavingNotes(true);
    setNotesSavedMsg("");
    try {
      await api.saveNotes(xray.report_id, notes);
      setNotesSavedMsg("Notes saved.");
      window.setTimeout(() => setNotesSavedMsg(""), 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save notes");
    } finally {
      setSavingNotes(false);
    }
  };

  const handleDownload = async () => {
    if (!xray) return;
    const activeUrl = showAnnotated && annotatedUrl ? annotatedUrl : originalUrl;
    const imageDataUrl = activeUrl ? await blobUrlToDataUrl(activeUrl) : null;
    downloadMedicalReport({
      id: xray.report_id ?? xray.id,
      patientName: xray.patient_name,
      xrayType: xray.xray_type,
      createdAt: xray.created_at,
      status: xray.status,
      findings: xray.findings,
      notes,
      imageDataUrl,
    });
  };

  const displayedImage =
    showAnnotated && annotatedUrl ? annotatedUrl : originalUrl;

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>Analysis Results</h1>
            <p>Review the AI-assisted dental X-ray analysis.</p>
          </div>

          <Link to="/upload" className="upload-button">
            <ArrowLeft size={18} />
            Upload Another X-ray
          </Link>
        </header>

        {error && <div className="page-alert error">{error}</div>}

        {loading ? (
          <div className="analysis-status pending">
            <Clock size={22} />
            <div>
              <h3>Loading Analysis...</h3>
              <p>Fetching radiograph and AI diagnostic results.</p>
            </div>
          </div>
        ) : !xray ? (
          <div className="analysis-note">
            <AlertCircle size={20} />
            <p>
              No X-ray analyses found yet.{" "}
              <Link to="/upload">Upload your first X-ray</Link> to get started.
            </p>
          </div>
        ) : (
          <>
            <div className={`analysis-status ${xray.status}`}>
              {xray.status === "completed" ? (
                <CheckCircle size={22} />
              ) : xray.status === "failed" ? (
                <AlertCircle size={22} />
              ) : (
                <Clock size={22} />
              )}
              <div>
                <h3>
                  {xray.status === "completed"
                    ? "Analysis Complete"
                    : xray.status === "failed"
                    ? "Analysis Failed"
                    : "AI Analysis In Progress..."}
                </h3>
                <p>
                  {xray.status === "completed"
                    ? `The ${xray.xray_type} AI model completed analysis and generated a report.`
                    : xray.status === "failed"
                    ? "An error occurred while running the AI model. Please retry."
                    : `Running the ${xray.xray_type} model. Results will appear automatically.`}
                </p>
              </div>
            </div>

            <section className="analysis-info">
              <div>
                <span>Patient Name</span>
                <strong>{xray.patient_name}</strong>
              </div>

              <div>
                <span>X-ray Type</span>
                <strong>{xray.xray_type}</strong>
              </div>

              <div>
                <span>Analysis Date</span>
                <strong>{new Date(xray.created_at).toLocaleDateString()}</strong>
              </div>
            </section>

            <section className="xray-result-card">
              <div className="xray-card-header">
                <h2>
                  <Scan size={22} />
                  X-ray Image
                </h2>
                {annotatedUrl && (
                  <div className="view-toggle">
                    <button
                      type="button"
                      className={showAnnotated ? "active" : ""}
                      onClick={() => setShowAnnotated(true)}
                    >
                      AI Annotated
                    </button>
                    <button
                      type="button"
                      className={!showAnnotated ? "active" : ""}
                      onClick={() => setShowAnnotated(false)}
                    >
                      Original
                    </button>
                  </div>
                )}
              </div>

              {displayedImage ? (
                <div className="xray-image-frame">
                  <img src={displayedImage} alt={`${xray.xray_type} X-ray`} />
                </div>
              ) : (
                <div className="xray-placeholder">
                  <Activity size={55} />
                  <p>Loading X-ray image preview...</p>
                </div>
              )}
            </section>

            <section className="findings-section">
              <h2>AI Findings ({xray.findings.length})</h2>

              {xray.status === "pending" ? (
                <p>Waiting for AI model predictions...</p>
              ) : xray.findings.length === 0 ? (
                <p>No findings recorded.</p>
              ) : (
                <div className="findings-grid">
                  {xray.findings.map((finding) => (
                    <div className="finding-card" key={finding.id}>
                      <div
                        className={`finding-header status-${finding.status
                          .toLowerCase()
                          .replace(/\s+/g, "-")}`}
                      >
                        <AlertCircle size={22} />
                        <span>{finding.status}</span>
                      </div>

                      <h3>{finding.name}</h3>
                      <p>{finding.description || "Detected by Dentora AI."}</p>

                      <div className="confidence-info">
                        <span>Confidence Score</span>
                        <strong>{finding.confidence}%</strong>
                      </div>

                      <div className="confidence-bar">
                        <div style={{ width: `${Math.min(100, finding.confidence)}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {xray.report_id && (
              <section className="findings-section">
                <h2>Doctor's Clinical Notes</h2>
                <textarea
                  className="report-notes-input"
                  rows={4}
                  placeholder="Add clinical observations, tooth numbers, or treatment recommendations..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
                <div className="notes-actions">
                  <button
                    type="button"
                    className="save-notes-btn"
                    onClick={handleSaveNotes}
                    disabled={savingNotes}
                  >
                    <Save size={16} />
                    {savingNotes ? "Saving..." : "Save Notes"}
                  </button>
                  {notesSavedMsg && <span className="notes-saved">{notesSavedMsg}</span>}
                </div>
              </section>
            )}

            <div className="analysis-note">
              <AlertCircle size={20} />
              <p>
                AI findings are for decision support only and must be reviewed
                and confirmed by a qualified dental professional.
              </p>
            </div>

            <button
              type="button"
              className="download-result-button enabled"
              onClick={handleDownload}
              disabled={xray.status !== "completed"}
            >
              <Download size={18} />
              Download Medical Report
            </button>
          </>
        )}
      </main>
    </div>
  );
}

export default AnalysisResults;
