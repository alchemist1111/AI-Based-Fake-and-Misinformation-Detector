import { useEffect, useRef, useState } from "react";
import { parseApiError } from "../../../api/errors";
import Alert from "../../../components/ui/Alert";
import Button from "../../../components/ui/Button";
import TextField from "../../../components/ui/TextField";
import TextLink from "../../../components/ui/TextLink";
import { useCountdown } from "../../../hooks/useCountdown";
import { formatWait } from "../../../lib/time";
import { useRequestPasswordResetMutation } from "../authApi";
import AuthLayout from "../components/AuthLayout";
import { isValidEmail } from "../validators";

const COOLDOWN_SECONDS = 60;

export default function ForgotPasswordPage() {
  const formRef = useRef(null);
  const [email, setEmail] = useState("");
  const [emailError, setEmailError] = useState(null);
  const [feedback, setFeedback] = useState(null); // { variant, message }
  const [sent, setSent] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [requestReset, { isLoading }] = useRequestPasswordResetMutation();
  const { remaining, start } = useCountdown();

  useEffect(() => {
    if (attempt > 0) formRef.current?.querySelector('[aria-invalid="true"]')?.focus();
  }, [attempt, emailError]);

  async function onSubmit(event) {
    event.preventDefault();
    const address = email.trim();
    if (!address) {
      setEmailError("Enter your email address.");
      setAttempt((n) => n + 1);
      return;
    }
    if (!isValidEmail(address)) {
      setEmailError("Enter a valid email address.");
      setAttempt((n) => n + 1);
      return;
    }
    setEmailError(null);
    setFeedback(null);

    const result = await requestReset({ email: address });
    if (!result.error) {
      setSent(true);
      setFeedback({ variant: "success", message: result.data.message });
      start(COOLDOWN_SECONDS);
      return;
    }
    const error = parseApiError(result.error);
    if (error.code === "throttled") {
      const wait = error.retryAfterSeconds ?? 3600;
      setFeedback({
        variant: "warning",
        message: `You have asked too many times. Please try again in ${formatWait(wait)}.`,
      });
      start(wait);
    } else if (error.fieldErrors.email) {
      setEmailError(error.fieldErrors.email.join(" "));
      setAttempt((n) => n + 1);
    } else {
      setFeedback({ variant: "error", message: error.message });
    }
  }

  return (
    <AuthLayout
      title="Forgot your password?"
      subtitle="Enter your email address and we will send you a link to choose a new one."
      footer={<TextLink to="/login">Back to sign in</TextLink>}
    >
      <form ref={formRef} onSubmit={onSubmit} noValidate className="space-y-4">
        {feedback && <Alert variant={feedback.variant}>{feedback.message}</Alert>}
        {sent && (
          <p className="text-sm text-slate-600">
            The email can take a few minutes. Check your spam folder too. If it does not arrive you
            can send it again below.
          </p>
        )}
        <TextField
          label="Email address"
          name="email"
          type="email"
          autoComplete="email"
          value={email}
          error={emailError}
          onChange={(event) => {
            setEmail(event.target.value);
            setEmailError(null);
          }}
        />
        <Button type="submit" fullWidth loading={isLoading} disabled={remaining > 0}>
          {remaining > 0
            ? `You can send it again in ${formatWait(remaining)}`
            : sent
              ? "Send the email again"
              : "Send reset link"}
        </Button>
      </form>
    </AuthLayout>
  );
}