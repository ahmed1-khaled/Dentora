import { Navigate } from "react-router-dom";
import type { ReactNode } from "react";
import { auth } from "../services/api";

export default function ProtectedRoute({ children }: { children: ReactNode }) {
  if (!auth.isLoggedIn()) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}
