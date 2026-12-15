import { useEffect, useMemo, useState } from "react";
import { Upload, FileImage, ArrowLeft } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import Sidebar from "../components/Sidebar";
import { api, type Patient } from "../services/api";
import "./UploadXray.css";

function UploadXray() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialPatientId = searchParams.get("patientId") || "";

  const [patients, setPatients] = useState<Patient[]>([]);
  const [patientMode, setPatientMode] = useState<"existing" | "new">(
    initialPatientId ? "existing" : "existing"
  );
  const [selectedPatientId, setSelectedPatientId] = useState(initialPatientId);
  const [newPatientName, setNewPatientName] = useState("");
  const [newPatientAge, setNewPatientAge] = useState("");
  const [xrayType, setXrayType] = useState("Panoramic");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const previewUrl = useMemo(
    () => (selectedFile ? URL.createObjectURL(selectedFile) : null),
    [selectedFile]
  );

  useEffect(() => {
    api
      .patients()
      .then((list) => {
        setPatients(list);
        if (list.length === 0) {
          setPatientMode("new");
        } else if (!initialPatientId) {
          setSelectedPatientId(String(list[0].id));
        }
      })
      .catch(() => {
        setPatientMode("new");
      });
  }, [initialPatientId]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    if (!selectedFile) {
      setError("Please select an X-ray image (PNG or JPEG).");
      return;
    }

    setLoading(true);
    try {
      let targetPatientId = Number(selectedPatientId);

      if (patientMode === "new") {
        if (newPatientName.trim().length < 2) {
          setError("Please enter a valid patient name (at least 2 characters).");
          setLoading(false);
          return;
        }
        const created = await api.addPatient({
          name: newPatientName.trim(),
          age: newPatientAge ? Number(newPatientAge) : undefined,
        });
        targetPatientId = created.id;
      } else if (!targetPatientId) {
        setError("Please select a patient or create a new one.");
        setLoading(false);
        return;
      }

      const xray = await api.uploadXray(targetPatientId, xrayType, selectedFile);
      navigate(`/results/${xray.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
      setLoading(false);
    }
  };

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>Upload X-ray</h1>
            <p>Upload a dental X-ray for AI-assisted analysis.</p>
          </div>

          <Link to="/dashboard" className="upload-button">
            <ArrowLeft size={18} /> Dashboard
          </Link>
        </header>

        <div className="upload-container">
          {error && <div className="page-alert error">{error}</div>}

          <form className="upload-form" onSubmit={handleSubmit}>
            <div className="patient-mode-tabs">
              <button
                type="button"
                className={patientMode === "existing" ? "active" : ""}
                onClick={() => setPatientMode("existing")}
                disabled={patients.length === 0}
              >
                Existing Patient
              </button>
              <button
                type="button"
                className={patientMode === "new" ? "active" : ""}
                onClick={() => setPatientMode("new")}
              >
                + New Patient
              </button>
            </div>

            {patientMode === "existing" ? (
              <>
                <label>Select Patient</label>
                <select
                  value={selectedPatientId}
                  onChange={(e) => setSelectedPatientId(e.target.value)}
                  required
                >
                  {patients.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} {p.age ? `(Age ${p.age})` : ""} — #{p.id}
                    </option>
                  ))}
                </select>
              </>
            ) : (
              <>
                <label>New Patient Name</label>
                <input
                  type="text"
                  placeholder="Enter patient name"
                  value={newPatientName}
                  onChange={(e) => setNewPatientName(e.target.value)}
                  required
                />

                <label>Patient Age (optional)</label>
                <input
                  type="text"
                  inputMode="numeric"
                  placeholder="Enter age"
                  value={newPatientAge}
                  onChange={(e) => setNewPatientAge(e.target.value.replace(/\D/g, ""))}
                />
              </>
            )}

            <label>X-ray Type (AI Model)</label>
            <select
              value={xrayType}
              onChange={(e) => setXrayType(e.target.value)}
            >
              <option value="Panoramic">Panoramic (7-Class Dental Findings)</option>
              <option value="Periapical">Periapical (Caries, Lesion & Restoration Segmentation)</option>
              <option value="Bitewing">Bitewing (Tiled Caries Segmentation)</option>
            </select>

            <label>Upload X-ray Image</label>
            <div className="drop-area">
              <FileImage size={40} />
              <h3>{selectedFile ? selectedFile.name : "Select a dental X-ray image"}</h3>
              <p>Supported formats: PNG, JPG / JPEG (up to 15 MB)</p>

              <label className="choose-file">
                Choose Image
                <input
                  type="file"
                  accept="image/png, image/jpeg"
                  hidden
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                />
              </label>

              {previewUrl && (
                <img
                  src={previewUrl}
                  alt="Selected X-ray preview"
                  className="xray-preview"
                />
              )}
            </div>

            <button type="submit" className="analyze-button" disabled={loading}>
              <Upload size={18} />
              {loading ? "Uploading & Running AI Analysis..." : "Start AI Analysis"}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}

export default UploadXray;
