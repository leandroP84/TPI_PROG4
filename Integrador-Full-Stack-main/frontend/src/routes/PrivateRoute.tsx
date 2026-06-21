import { Navigate, useLocation } from "react-router-dom";
import { useAuthStore } from "../stores/authStore";
import type { RolNombre } from "../types";
import type { ReactNode } from "react";

export const POST_LOGIN_REDIRECT_KEY = "postLoginRedirect";

interface Props {
  children: ReactNode;
  roles?: RolNombre[];
}

export default function PrivateRoute({ children, roles }: Props) {
  const location = useLocation();
  const user = useAuthStore((s) => s.user);

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (roles && roles.length > 0) {
    const tieneAlguno = user.roles.some((r) => roles.includes(r));
    if (!tieneAlguno) {
      return (
        <div style={{ padding: "2rem", textAlign: "center" }}>
          <h2>Acceso denegado</h2>
          <p>No tenés permisos para ver esta página.</p>
        </div>
      );
    }
  }

  return <>{children}</>;
}
