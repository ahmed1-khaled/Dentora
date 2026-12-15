import { useCallback, useEffect, useState } from "react";
import { Search, FileText, Eye, Download } from "lucide-react";
import { Link } from "react-router-dom";

import Sidebar from "../components/Sidebar";
import { api, type Report } from "../services/api";
import { blobUrlToDataUrl, downloadMedicalReport } from "../utils/reportDownload";
import "./Reports.css";

function Reports() {
  const [search, setSearch] = useState("");
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [downloadingId, setDownloadingId] = useState<number | null>(null);

  const fetchReports = useCallback(async (q: string) => {
    setLoading(true);
    setError("");
    try {
      const data = await api.reports(q);
      setReports(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchReports(search);
    }, 200);
    return () => clearTimeout(timer);
  }, [search, fetchReports]);

  const handleDownload = async (reportId: number) => {
    setDownloadingId(reportId);
    try {
      const detail = await api.report(reportId);
      let imageDataUrl: string | null = null;
      const imgPath = detail.annotated_image_url || detail.image_url;
      if (imgPath) {
        const blobUrl = await api.imageBlobUrl(imgPath).catch(() => null);
        if (blobUrl) {
          imageDataUrl = await blobUrlToDataUrl(blobUrl);
          URL.revokeObjectURL(blobUrl);
        }
      }
      downloadMedicalReport({
        id: detail.id,
        patientName: detail.patient_name,
        xrayType: detail.xray_type,
        createdAt: detail.created_at,
        status: detail.status,
        findings: detail.findings,
        notes: detail.notes,
        imageDataUrl,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to download report");
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>Medical Reports</h1>
            <p>View and manage AI analysis reports.</p>
          </div>

          <Link to="/dashboard" className="upload-button">
            Dashboard
          </Link>
        </header>

        {error && <div className="page-alert error">{error}</div>}

        <div className="reports-container">
          <div className="reports-top">
            <h2>
              <FileText size={22} /> Reports List
            </h2>

            <div className="reports-search">
              <Search size={18} />
              <input
                type="text"
                placeholder="Search by patient name..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          </div>

          <div className="reports-table-wrapper">
            <table className="reports-table">
              <thead>
                <tr>
                  <th>Report ID</th>
                  <th>Patient Name</th>
                  <th>X-ray Type</th>
                  <th>Date</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={6}>Loading reports...</td>
                  </tr>
                ) : (
                  reports.map((report) => (
                    <tr key={report.id}>
                      <td>#{report.id}</td>
                      <td>{report.patient_name}</td>
                      <td>{report.xray_type}</td>
                      <td>{new Date(report.created_at).toLocaleDateString()}</td>
                      <td>
                        <span className="report-status">{report.status}</span>
                      </td>
                      <td>
                        <Link
                          to={`/results/${report.xray_id}`}
                          className="report-action view-report"
                          title="View analysis results"
                        >
                          <Eye size={17} />
                        </Link>

                        <button
                          type="button"
                          className="report-action download-report"
                          title="Download medical report"
                          disabled={downloadingId === report.id}
                          onClick={() => handleDownload(report.id)}
                        >
                          <Download size={17} />
                        </button>
                      </td>
                    </tr>
                  ))
                )}

                {!loading && reports.length === 0 && (
                  <tr>
                    <td colSpan={6}>No reports found.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </main>
    </div>
  );
}

export default Reports;
