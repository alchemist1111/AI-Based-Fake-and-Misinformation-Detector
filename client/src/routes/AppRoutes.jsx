import { Route, Routes } from "react-router-dom";
import AppShell from "../components/AppShell";
import CheckEmailPage from "../features/auth/pages/CheckEmailPage";
import LoginPage from "../features/auth/pages/LoginPage";
import RegisterPage from "../features/auth/pages/RegisterPage";
import VerifyEmailPage from "../features/auth/pages/VerifyEmailPage";
import DashboardPage from "../pages/DashboardPage";
import NotFoundPage from "../pages/NotFoundPage";
import PrivacyPage from "../pages/PrivacyPage";
import TermsPage from "../pages/TermsPage";
import { GuestRoute, ProtectedRoute, RoleRoute } from "./guards";
import ForgotPasswordPage from "../features/auth/pages/ForgotPasswordPage";
import ResetPasswordPage from "../features/auth/pages/ResetPasswordPage";
import ProfilePage from "../features/profile/ProfilePage";
import InviteAdminPage from "../features/admin/InviteAdminPage";
import UsersPage from "../features/admin/UsersPage";
import AcceptInvitePage from "../features/auth/pages/AcceptInvitePage";
import { useSignOutSync } from "../features/auth/useSignOutSync";



export default function AppRoutes() {
  useSignOutSync();
  return (
    <Routes>
      <Route element={<GuestRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route index element={<DashboardPage />} />
          <Route path="/profile" element={<ProfilePage />} />
              <Route element={<RoleRoute roles={["admin", "super_admin"]} />}>
            <Route path="/admin/users" element={<UsersPage />} />
          </Route>
          <Route element={<RoleRoute roles={["super_admin"]} />}>
            <Route path="/admin/invite" element={<InviteAdminPage />} />
          </Route>
        </Route>
      </Route>

      <Route path="/check-email" element={<CheckEmailPage />} />
      <Route path="/accept-invite" element={<AcceptInvitePage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/privacy" element={<PrivacyPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}