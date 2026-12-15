import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Users,
  Activity,
  Scan,
  ClipboardList,
  Upload,
} from "lucide-react";

import Sidebar from "../components/Sidebar";
import { api, type Stats } from "../services/api";
import "./Dashboard.css";

function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api
      .stats()
      .then((data) => {
        if (active) setStats(data);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load dashboard");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>Dashboard</h1>
            <p>Welcome back to DENTORA!</p>
          </div>

          <Link to="/upload" className="upload-button">
            <Upload size={18} /> Upload X-ray
          </Link>
        </header>

        {error && <div className="page-alert error">{error}</div>}

        <section className="stats-grid">
          <div className="stat-card">
            <Users size={25} />
            <h3>Total Patients</h3>
            <strong>{loading ? "..." : stats?.total_patients ?? 0}</strong>
          </div>

          <div className="stat-card">
            <Scan size={25} />
            <h3>X-rays Uploaded</h3>
            <strong>{loading ? "..." : stats?.total_xrays ?? 0}</strong>
          </div>

          <div className="stat-card">
            <Activity size={25} />
            <h3>AI Analyses</h3>
            <strong>{loading ? "..." : stats?.xrays_analyzed ?? 0}</strong>
          </div>

          <div className="stat-card">
            <ClipboardList size={25} />
            <h3>Reports Generated</h3>
            <strong>{loading ? "..." : stats?.reports_generated ?? 0}</strong>
          </div>
        </section>

        <section className="dashboard-content">
          <div className="welcome-card">
            <h2>AI Dental Analysis</h2>

            <p>
              Upload a dental X-ray (Panoramic, Periapical, or Bitewing) to run
              real-time AI-assisted analysis and review the clinical findings.
            </p>

            <Link to="/upload">Start New Analysis</Link>
          </div>

          <div className="recent-card">
            <h2>Recent Activity</h2>
            {loading ? (
              <p>Loading recent analyses...</p>
            ) : !stats || stats.recent_activity.length === 0 ? (
              <p>No recent analyses yet.</p>
            ) : (
              <ul className="recent-activity-list">
                {stats.recent_activity.map((item) => (
                  <li key={item.xray_id} className="recent-activity-item">
                    <Link to={`/results/${item.xray_id}`}>
                      <div>
                        <strong>{item.patient_name}</strong>
                        <span>
                          {item.xray_type} •{" "}
                          {new Date(item.created_at).toLocaleDateString()}
                        </span>
                      </div>
                      <span className={`status-pill status-${item.status}`}>
                        {item.status}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

export default Dashboard;
