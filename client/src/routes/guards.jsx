import { useSelector } from "react-redux";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { selectIsAuthenticated, selectRole } from "../features/auth/authSlice";
import ForbiddenPage from "../pages/ForbiddenPage";

/** Pages for signed-in people only. Visitors are sent to sign in, and come back afterwards. */
export function ProtectedRoute() {
  const signedIn = useSelector(selectIsAuthenticated);
  const location = useLocation();
  if (!signedIn) return <Navigate to="/login" replace state={{ from: location }} />;
  return <Outlet />;
}

/** Pages for people who are not signed in (sign in, register). Signed-in people go on to the app. */
export function GuestRoute() {
  const signedIn = useSelector(selectIsAuthenticated);
  const location = useLocation();
  if (signedIn) return <Navigate to={location.state?.from?.pathname ?? "/"} replace />;
  return <Outlet />;
}

/** Pages for some roles only, for example <RoleRoute roles={["admin", "super_admin"]} />. */
export function RoleRoute({ roles }) {
  const role = useSelector(selectRole);
  if (!roles.includes(role)) return <ForbiddenPage />;
  return <Outlet />;
}