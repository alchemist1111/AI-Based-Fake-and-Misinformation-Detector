import { useSelector } from "react-redux";
import TextLink from "../components/ui/TextLink";
import AuthLayout from "../features/auth/components/AuthLayout";
import { selectCurrentUser } from "../features/auth/authSlice";

// A placeholder. Step 5 replaces it with the protected app and the redirect to sign in.
export default function HomePage() {
  const user = useSelector(selectCurrentUser);
  return (
    <AuthLayout title="Fake News Detector" subtitle="This start page is a placeholder.">
      {user ? (
        <p className="text-sm text-slate-700">Signed in as {user.email}</p>
      ) : (
        <p className="text-sm text-slate-700">
          <TextLink to="/register">Create an account</TextLink>
        </p>
      )}
    </AuthLayout>
  );
}