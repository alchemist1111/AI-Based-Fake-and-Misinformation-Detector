import { useLocation } from "react-router-dom";
import TextLink from "../../../components/ui/TextLink";
import AuthLayout from "../components/AuthLayout";
import ResendVerification from "../components/ResendVerification";

/** Shown right after sign-up. The address comes from the sign-up page (router state). */
export default function CheckEmailPage() {
  const email = useLocation().state?.email;
  return (
    <AuthLayout
      title="Check your email"
      subtitle={
        email ? (
          <>
            We sent a verification link to <strong className="text-slate-900">{email}</strong>. Open
            it to finish creating your account. The link works for 24 hours.
          </>
        ) : (
          "Open the verification link we emailed you to finish creating your account. If you need a new one, enter your email address below."
        )
      }
      footer={
        <>
          Wrong address? <TextLink to="/register">Start again</TextLink> ·{" "}
          <TextLink to="/login">Sign in</TextLink>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Nothing there? Look in your spam folder, then ask for the email again.
        </p>
        <ResendVerification email={email} />
      </div>
    </AuthLayout>
  );
}