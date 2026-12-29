import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import { parseApiError } from "../../../api/errors";
import Alert from "../../../components/ui/Alert";
import Button from "../../../components/ui/Button";
import Spinner from "../../../components/Spinner";
import TextLink from "../../../components/ui/TextLink";
import { useVerifyEmailMutation } from "../authApi";
import AuthLayout from "../components/AuthLayout";
import ResendVerification from "../components/ResendVerification";

/** The page the verification email links to: /verify-email?token=... */
export default function VerifyEmailPage() {
  const token = useSearchParams()[0].get("token");
  const [verify, { isLoading, isSuccess, error }] = useVerifyEmailMutation();
  const started = useRef(false);

  useEffect(() => {
    // The link works only once, and in development React runs effects twice: send it once
    if (token && !started.current) {
      started.current = true;
      verify({ token });
    }
  }, [token, verify]);

  const parsed = error ? parseApiError(error) : null;
  let title = "Verifying your email";
  let content = <Spinner label="Verifying your email" />;

  if (!token) {
    title = "This link is incomplete";
    content = (
      <div className="space-y-4">
        <Alert variant="error">
          The link is missing its code. Open the link from your email again, or ask for a new one.
        </Alert>
        <ResendVerification />
      </div>
    );
  } else if (isSuccess) {
    title = "Email verified";
    content = (
      <div className="space-y-4">
        <Alert variant="success">Your email address is verified. You can now sign in.</Alert>
        <TextLink to="/login" className="block text-center">
          Continue to sign in
        </TextLink>
      </div>
    );
  } else if (parsed?.code === "invalid_token") {
    title = "This link has expired";
    content = (
      <div className="space-y-4">
        <Alert variant="error">{parsed.message}</Alert>
        <ResendVerification />
      </div>
    );
  } else if (parsed) {
    title = "We could not verify your email";
    content = (
      <div className="space-y-4">
        <Alert variant="error">{parsed.message}</Alert>
        <Button fullWidth loading={isLoading} onClick={() => verify({ token })}>
          Try again
        </Button>
      </div>
    );
  }

  return <AuthLayout title={title}>{content}</AuthLayout>;
}