import { useSelector } from "react-redux";
import Spinner from "../../components/Spinner";
import { selectAuthStatus } from "./authSlice";

// Shows nothing but a spinner until we know whether the person is signed in,
// so the sign-in page never flashes for someone who has a valid session.
export default function SessionGate({ children }) {
  const status = useSelector(selectAuthStatus);
  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <Spinner label="Restoring your session" />
      </div>
    );
  }
  return children;
}