const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "dentora_token";
const DOCTOR_KEY = "dentora_doctor";

export const auth = {
  getToken: () => localStorage.getItem(TOKEN_KEY),
  setToken: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  getDoctor: (): Doctor | null => {
    const raw = localStorage.getItem(DOCTOR_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as Doctor;
    } catch {
      return null;
    }
  },
  setDoctor: (d: Doctor) => localStorage.setItem(DOCTOR_KEY, JSON.stringify(d)),
  logout: () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(DOCTOR_KEY);
  },
  isLoggedIn: () => !!localStorage.getItem(TOKEN_KEY),
};

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  const token = auth.getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers });

  if (res.status === 401 && token) {
    auth.logout();
    window.location.href = "/login";
  }
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    const detail = err?.detail;
    if (typeof detail === "string") {
      throw new Error(detail);
    }
    if (Array.isArray(detail) && detail.length > 0) {
      throw new Error(detail.map((d: { msg?: string }) => d.msg || "Invalid input").join(", "));
    }
    throw new Error("Request failed");
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});

// ---------- Types ----------
export interface Doctor {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
  specialization: string;
  created_at?: string;
}

export interface Patient {
  id: number;
  name: string;
  age: number | null;
  email: string | null;
  phone: string | null;
  created_at?: string;
}

export interface Finding {
  id: number;
  name: string;
  confidence: number;
  description: string | null;
  status: string;
}

export interface Xray {
  id: number;
  patient_id: number;
  patient_name: string;
  xray_type: "Panoramic" | "Periapical" | "Bitewing" | string;
  original_filename?: string;
  status: "pending" | "completed" | "failed";
  image_url: string;
  annotated_image_url?: string | null;
  report_id: number | null;
  created_at: string;
  findings: Finding[];
}

export interface Report {
  id: number;
  xray_id: number;
  patient_id: number;
  patient_name: string;
  xray_type: string;
  status: string;
  created_at: string;
}

export interface ReportDetail extends Report {
  notes: string | null;
  image_url: string;
  annotated_image_url?: string | null;
  findings: Finding[];
}

export interface Stats {
  total_patients: number;
  total_xrays: number;
  xrays_analyzed: number;
  reports_generated: number;
  recent_activity: {
    xray_id: number;
    patient_name: string;
    xray_type: string;
    status: string;
    created_at: string;
  }[];
}

// ---------- API ----------
export const api = {
  health: () =>
    request<{ status: string; database: string; ai_mode: string }>("/api/health"),

  register: (d: { full_name: string; email: string; password: string }) =>
    request<{ access_token: string; doctor: Doctor }>("/api/auth/register", json("POST", d)),
  login: (email: string, password: string) =>
    request<{ access_token: string; doctor: Doctor }>("/api/auth/login", json("POST", { email, password })),

  me: () => request<Doctor>("/api/doctors/me"),
  updateMe: (d: Partial<Doctor>) => request<Doctor>("/api/doctors/me", json("PUT", d)),
  changePassword: (current_password: string, new_password: string) =>
    request<void>("/api/doctors/me/change-password", json("POST", { current_password, new_password })),

  patients: (q = "") => request<Patient[]>(`/api/patients?q=${encodeURIComponent(q)}`),
  addPatient: (d: { name: string; age?: number; email?: string; phone?: string }) =>
    request<Patient>("/api/patients", json("POST", d)),
  updatePatient: (id: number, d: Partial<Patient>) =>
    request<Patient>(`/api/patients/${id}`, json("PUT", d)),
  deletePatient: (id: number) => request<void>(`/api/patients/${id}`, { method: "DELETE" }),

  uploadXray: (patientId: number, xrayType: string, file: File) => {
    const form = new FormData();
    form.append("patient_id", String(patientId));
    form.append("xray_type", xrayType);
    form.append("file", file);
    return request<Xray>("/api/xrays", { method: "POST", body: form });
  },
  xrayList: (patientId?: number) =>
    request<Xray[]>(patientId ? `/api/xrays?patient_id=${patientId}` : "/api/xrays"),
  xray: (id: number) => request<Xray>(`/api/xrays/${id}`),
  deleteXray: (id: number) => request<void>(`/api/xrays/${id}`, { method: "DELETE" }),

  reports: (q = "") => request<Report[]>(`/api/reports?q=${encodeURIComponent(q)}`),
  report: (id: number) => request<ReportDetail>(`/api/reports/${id}`),
  saveNotes: (id: number, notes: string) =>
    request<ReportDetail>(`/api/reports/${id}`, json("PATCH", { notes })),

  stats: () => request<Stats>("/api/dashboard/stats"),

  imageBlobUrl: async (imageUrl: string) => {
    const res = await fetch(`${BASE_URL}${imageUrl}`, {
      headers: { Authorization: `Bearer ${auth.getToken()}` },
    });
    if (!res.ok) throw new Error("Failed to load image");
    return URL.createObjectURL(await res.blob());
  },
};
