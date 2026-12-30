import { useSelector } from "react-redux";
import { Link, NavLink, Outlet } from "react-router-dom";
import Alert from "./ui/Alert";
import Logo from "./Logo";
import { selectCurrentUser } from "../features/auth/authSlice";
import ResendVerification from "../features/auth/components/ResendVerification";
import UserMenu from "../features/auth/components/UserMenu";
import { idleMinutesFor } from "../features/auth/idle";
import { useIdleSignOut } from "../features/auth/useIdleSignOut";
import { useKeepProfileFresh } from "../features/auth/useKeepProfileFresh";

/** The frame around every page for signed-in people: header, account menu, notices, footer. */
export default function AppShell() {
  const user = useSelector(selectCurrentUser);
  useIdleSignOut(idleMinutesFor(user.role));
  useKeepProfileFresh();

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <Link to="/" className="flex items-center gap-3 rounded-lg focus-visible:outline-2 focus-visible:outline-indigo-600">
            <Logo className="h-8 w-8" />
            <span className="font-semibold text-slate-900">Fake News Detector</span>
          </Link>
          <nav aria-label="Main" className="flex items-center gap-2">
            {(user.role === "admin" || user.role === "super_admin") && (
              <NavLink
                to="/admin/users"
                className={({ isActive }) =>
                  `rounded-lg px-3 py-2 text-sm font-medium ${
                    isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-700 hover:bg-slate-100"
                  }`
                }
              >
                Users
              </NavLink>
            )}
            <UserMenu />
          </nav>
        </div>
      </header>

      {!user.is_email_verified && (
        <div className="mx-auto w-full max-w-6xl px-4 pt-4">
          <Alert variant="warning" title="Please verify your email address">
            <p>We sent you a link. Open it to confirm that this address is yours.</p>
            <div className="mt-3 max-w-xs">
              <ResendVerification email={user.email} />
            </div>
          </Alert>
        </div>
      )}

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white py-4 text-center text-sm text-slate-600">
        <Link to="/terms" className="hover:underline">Terms of use</Link>
        <span aria-hidden="true"> · </span>
        <Link to="/privacy" className="hover:underline">Privacy policy</Link>
      </footer>
    </div>
  );
}