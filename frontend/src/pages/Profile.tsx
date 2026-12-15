import { useEffect, useState } from "react";
import {
  User,
  Mail,
  Phone,
  Stethoscope,
  Save,
  Lock,
} from "lucide-react";

import Sidebar from "../components/Sidebar";
import { api, auth } from "../services/api";
import "./Profile.css";

function Profile() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [specialization, setSpecialization] = useState("General Dentist");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  // Password change
  const [showPwForm, setShowPwForm] = useState(false);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmNewPassword, setConfirmNewPassword] = useState("");
  const [pwSaving, setPwSaving] = useState(false);

  useEffect(() => {
    api
      .me()
      .then((doc) => {
        setName(doc.full_name);
        setEmail(doc.email);
        setPhone(doc.phone || "");
        setSpecialization(doc.specialization || "General Dentist");
        auth.setDoctor(doc);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to load profile");
      })
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage("");
    setError("");
    try {
      const updated = await api.updateMe({
        full_name: name.trim(),
        email: email.trim(),
        phone: phone.trim() || null,
        specialization,
      });
      auth.setDoctor(updated);
      setMessage("Profile information saved successfully!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update profile");
    } finally {
      setSaving(false);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage("");
    setError("");
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmNewPassword) {
      setError("New passwords do not match.");
      return;
    }
    setPwSaving(true);
    try {
      await api.changePassword(currentPassword, newPassword);
      setMessage("Password changed successfully!");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmNewPassword("");
      setShowPwForm(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to change password");
    } finally {
      setPwSaving(false);
    }
  };

  return (
    <div className="dashboard-layout">
      <Sidebar />

      <main className="dashboard-main">
        <header className="dashboard-header">
          <div>
            <h1>Doctor Profile</h1>
            <p>Manage your personal and professional information.</p>
          </div>
        </header>

        {error && <div className="page-alert error">{error}</div>}
        {message && <div className="page-alert success">{message}</div>}

        <div className="profile-container">
          <div className="profile-card">
            <div className="profile-avatar">
              <User size={45} />
            </div>

            <h2>{loading ? "Loading..." : name || "Doctor"}</h2>
            <p>{specialization}</p>
            <span className="profile-badge">Doctor Account</span>
          </div>

          <form className="profile-form" onSubmit={handleSave}>
            <h2>Personal Information</h2>

            <div className="profile-field">
              <label>Full Name</label>
              <div className="profile-input">
                <User size={19} />
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="profile-field">
              <label>Email Address</label>
              <div className="profile-input">
                <Mail size={19} />
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="profile-field">
              <label>Phone Number</label>
              <div className="profile-input">
                <Phone size={19} />
                <input
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                />
              </div>
            </div>

            <div className="profile-field">
              <label>Specialization</label>
              <div className="profile-input">
                <Stethoscope size={19} />
                <select
                  value={specialization}
                  onChange={(e) => setSpecialization(e.target.value)}
                >
                  <option>General Dentist</option>
                  <option>Orthodontist</option>
                  <option>Endodontist</option>
                  <option>Oral Surgeon</option>
                  <option>Periodontist</option>
                  <option>Prosthodontist</option>
                  <option>Other</option>
                </select>
              </div>
            </div>

            <button type="submit" className="save-profile-button" disabled={saving}>
              <Save size={18} />
              {saving ? "Saving..." : "Save Changes"}
            </button>
          </form>

          <div className="password-card">
            <div className="password-card-head">
              <Lock size={22} />
              <h3>Account Security</h3>
            </div>

            <p>Keep your account information secure.</p>

            {!showPwForm ? (
              <button
                type="button"
                className="change-pw-btn"
                onClick={() => setShowPwForm(true)}
              >
                Change Password
              </button>
            ) : (
              <form className="pw-form" onSubmit={handlePasswordChange}>
                <input
                  type="password"
                  placeholder="Current password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  required
                />
                <input
                  type="password"
                  placeholder="New password (min 8 chars)"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                />
                <input
                  type="password"
                  placeholder="Confirm new password"
                  value={confirmNewPassword}
                  onChange={(e) => setConfirmNewPassword(e.target.value)}
                  required
                />
                <div className="pw-form-actions">
                  <button type="submit" className="change-pw-btn" disabled={pwSaving}>
                    {pwSaving ? "Updating..." : "Update Password"}
                  </button>
                  <button
                    type="button"
                    className="cancel-pw-btn"
                    onClick={() => setShowPwForm(false)}
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}

export default Profile;
