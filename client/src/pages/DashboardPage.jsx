import { useSelector } from "react-redux";
import { selectCurrentUser } from "../features/auth/authSlice";

// A placeholder. The checking tools (text, posts, images) are built after the sign-in screens.
export default function DashboardPage() {
  const user = useSelector(selectCurrentUser);
  const firstName = user.full_name.split(" ")[0];
  return (
    <div>
      <h1 className="text-2xl font-bold text-slate-900">Welcome, {firstName}</h1>
      <p className="mt-2 text-sm text-slate-600">
        You are signed in as {user.email}. The tools for checking news will appear here.
      </p>
    </div>
  );
}