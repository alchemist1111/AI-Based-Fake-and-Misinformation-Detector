import { useSelector } from "react-redux";
import Button from "../components/ui/Button";
import TextLink from "../components/ui/TextLink";
import AuthLayout from "../features/auth/components/AuthLayout";
import { selectCurrentUser } from "../features/auth/authSlice";
import { useSignOut } from "../features/auth/useSignOut";

// A placeholder. Step 5 replaces it with the protected app and the redirect to sign in.
export default function HomePage() {
  const user = useSelector(selectCurrentUser);
  const signOut = useSignOut();
  return (
    <AuthLayout title="Fake News Detector" subtitle="This start page is a placeholder.">
      {user ? (
        <div className="space-y-4">
          <p className="text-sm text-slate-700">Signed in as {user.email}</p>
          <Button variant="secondary" fullWidth onClick={signOut}>
            Sign out
          </Button>
        </div>
      ) : (
        <p className="text-sm text-slate-700">
          <TextLink to="/login">Sign in</TextLink> or <TextLink to="/register">create an account</TextLink>
        </p>
      )}
    </AuthLayout>
  );
}