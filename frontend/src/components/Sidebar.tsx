import { useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";

import {
  LayoutDashboard,
  Upload,
  Users,
  FileText,
  UserRound,
  LogOut,
  Activity,
} from "lucide-react";

import { api, auth, type Doctor } from "../services/api";
import "./Sidebar.css";

function Sidebar() {
  const navigate = useNavigate();
  const [doctor, setDoctor] = useState<Doctor | null>(() => auth.getDoctor());

  useEffect(() => {
    let active = true;
    api
      .me()
      .then((d) => {
        if (active) {
          setDoctor(d);
          auth.setDoctor(d);
        }
      })
      .catch(() => {
        // 401 redirect handled in api.ts
      });
    return () => {
      active = false;
    };
  }, []);

  const handleLogout = () => {
    auth.logout();
    navigate("/login");
  };

  return (
    <aside className="sidebar">
      <div className="sidebar-logo">
        <Activity size={28} />
        <h2>DENTORA</h2>
      </div>

      <div className="doctor-info">
        <div className="doctor-avatar">
          <UserRound size={32} />
        </div>

        <h3>{doctor ? `Dr. ${doctor.full_name}` : "Doctor"}</h3>
        <p>{doctor?.specialization || "General Dentist"}</p>
      </div>

      <nav className="sidebar-menu">
        <NavLink to="/profile">
          <UserRound size={20} />
          Profile
        </NavLink>

        <NavLink to="/dashboard">
          <LayoutDashboard size={20} />
          Dashboard
        </NavLink>

        <NavLink to="/upload">
          <Upload size={20} />
          Upload X-ray
        </NavLink>

        <NavLink to="/patients">
          <Users size={20} />
          Patients
        </NavLink>

        <NavLink to="/reports">
          <FileText size={20} />
          Reports
        </NavLink>
      </nav>

      <button className="sidebar-logout" onClick={handleLogout}>
        <LogOut size={20} />
        Logout
      </button>
    </aside>
  );
}

export default Sidebar;
