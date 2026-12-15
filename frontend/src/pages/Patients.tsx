import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search, Users, Plus, Eye, Trash2, X, Upload } from "lucide-react";
import Sidebar from "../components/Sidebar";
import { api, type Patient, type Xray } from "../services/api";
import "./Patients.css";

function Patients() {
  const [search, setSearch] = useState("");
  const [patients, setPatients] = useState<Patient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Add modal
  const [showAdd, setShowAdd] = useState(false);
  const [newName, setNewName] = useState("");
  const [newAge, setNewAge] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newPhone, setNewPhone] = useState("");
  const [saving, setSaving] = useState(false);

  // View modal
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null);
  const [patientXrays, setPatientXrays] = useState<Xray[]>([]);
  const [loadingXrays, setLoadingXrays] = useState(false);

  const fetchPatients = useCallback(async (q: string) => {
    setLoading(true);
    setError("");
    try {
      const data = await api.patients(q);
      setPatients(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load patients");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchPatients(search);
    }, 200);
    return () => clearTimeout(timer);
  }, [search, fetchPatients]);

  const handleAddPatient = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setSaving(true);
    setError("");
    try {
      await api.addPatient({
        name: newName.trim(),
        age: newAge ? Number(newAge) : undefined,
        email: newEmail.trim() || undefined,
        phone: newPhone.trim() || undefined,
      });
      setShowAdd(false);
      setNewName("");
      setNewAge("");
      setNewEmail("");
      setNewPhone("");
      await fetchPatients(search);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add patient");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (patient: Patient) => {
    if (!window.confirm(`Delete patient "${patient.name}" and all their X-rays/reports?`)) {
      return;
    }
    try {
      await api.deletePatient(patient.id);
      setPatients((prev) => prev.filter((p) => p.id !== patient.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete patient");
    }
  };

  const handleViewPatient = async (patient: Patient) => {
    setSelectedPatient(patient);
    setLoadingXrays(true);
    try {
      const xrays = await api.xrayList(patient.id);
      setPatientXrays(xrays);
    } catch {
      setPatientXrays([]);
    } finally {
      setLoadingXrays(false);
    }
  };

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>Patients</h1>
            <p>Manage your patients and their information.</p>
          </div>

          <button className="upload-button" onClick={() => setShowAdd(true)}>
            <Plus size={18} /> Add Patient
          </button>
        </header>

        {error && <div className="page-alert error">{error}</div>}

        <div className="patients-table-card">
          <div className="patients-top">
            <h2>
              <Users size={22} /> Patient List
            </h2>

            <div className="patients-search-box">
              <Search size={18} />
              <input
                type="text"
                placeholder="Search patients..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          </div>

          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Patient ID</th>
                  <th>Patient Name</th>
                  <th>Age</th>
                  <th>Email</th>
                  <th>Phone</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {loading ? (
                  <tr>
                    <td colSpan={6} className="no-patients">
                      Loading patients...
                    </td>
                  </tr>
                ) : (
                  patients.map((patient) => (
                    <tr key={patient.id}>
                      <td>#{patient.id}</td>
                      <td>{patient.name}</td>
                      <td>{patient.age ?? "-"}</td>
                      <td>{patient.email || "-"}</td>
                      <td>{patient.phone || "-"}</td>
                      <td className="patient-actions">
                        <button
                          type="button"
                          title="View patient & X-rays"
                          onClick={() => handleViewPatient(patient)}
                        >
                          <Eye size={17} />
                        </button>

                        <button
                          type="button"
                          title="Delete patient"
                          className="delete-btn"
                          onClick={() => handleDelete(patient)}
                        >
                          <Trash2 size={17} />
                        </button>
                      </td>
                    </tr>
                  ))
                )}

                {!loading && patients.length === 0 && (
                  <tr>
                    <td colSpan={6} className="no-patients">
                      No patients found. Click "Add Patient" to create one.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {showAdd && (
          <div className="modal-backdrop" onClick={() => setShowAdd(false)}>
            <div className="modal-card" onClick={(e) => e.stopPropagation()}>
              <div className="modal-header">
                <h3>Add New Patient</h3>
                <button type="button" onClick={() => setShowAdd(false)}>
                  <X size={20} />
                </button>
              </div>
              <form className="modal-form" onSubmit={handleAddPatient}>
                <label>Full Name *</label>
                <input
                  type="text"
                  placeholder="Enter patient name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  required
                />

                <label>Age</label>
                <input
                  type="number"
                  min={0}
                  max={130}
                  placeholder="Enter age"
                  value={newAge}
                  onChange={(e) => setNewAge(e.target.value)}
                />

                <label>Email</label>
                <input
                  type="email"
                  placeholder="patient@example.com"
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                />

                <label>Phone</label>
                <input
                  type="tel"
                  placeholder="010..."
                  value={newPhone}
                  onChange={(e) => setNewPhone(e.target.value)}
                />

                <button type="submit" className="modal-submit" disabled={saving}>
                  {saving ? "Saving..." : "Save Patient"}
                </button>
              </form>
            </div>
          </div>
        )}

        {selectedPatient && (
          <div className="modal-backdrop" onClick={() => setSelectedPatient(null)}>
            <div className="modal-card" onClick={(e) => e.stopPropagation()}>
              <div className="modal-header">
                <h3>{selectedPatient.name}</h3>
                <button type="button" onClick={() => setSelectedPatient(null)}>
                  <X size={20} />
                </button>
              </div>
              <div className="patient-detail-meta">
                <p><strong>Age:</strong> {selectedPatient.age ?? "N/A"}</p>
                <p><strong>Email:</strong> {selectedPatient.email || "N/A"}</p>
                <p><strong>Phone:</strong> {selectedPatient.phone || "N/A"}</p>
              </div>

              <div className="patient-xrays-header">
                <h4>X-ray History</h4>
                <Link
                  to={`/upload?patientId=${selectedPatient.id}`}
                  className="upload-button small"
                >
                  <Upload size={14} /> Upload X-ray
                </Link>
              </div>

              {loadingXrays ? (
                <p>Loading X-rays...</p>
              ) : patientXrays.length === 0 ? (
                <p className="muted">No X-rays uploaded for this patient yet.</p>
              ) : (
                <ul className="patient-xray-list">
                  {patientXrays.map((x) => (
                    <li key={x.id}>
                      <Link to={`/results/${x.id}`}>
                        <span>
                          #{x.id} — {x.xray_type} (
                          {new Date(x.created_at).toLocaleDateString()})
                        </span>
                        <span className={`status-pill status-${x.status}`}>
                          {x.status}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

export default Patients;
