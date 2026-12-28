import { useSelector } from "react-redux";
import { selectAuthStatus, selectCurrentUser } from "./features/auth/authSlice";

// A placeholder. The router and the real pages arrive in the next steps.
export default function App() {
  const status = useSelector(selectAuthStatus);
  const user = useSelector(selectCurrentUser);
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 text-slate-800">
      <p>{status === "authenticated" ? `Signed in as ${user.email}` : "Not signed in"}</p>
    </main>
  );
}