import { useState } from "react";
import { parseApiError } from "../../../api/errors";
import Alert from "../../../components/ui/Alert";
import Button from "../../../components/ui/Button";
import TextField from "../../../components/ui/TextField";
import { useCountdown } from "../../../hooks/useCountdown";
import { formatWait } from "../../../lib/time";
import { useResendVerificationMutation } from "../authApi";
import { isValidEmail } from "../validators";

const COOLDOWN_SECONDS = 60;

/**
 * Asks for a new verification email. If the address is already known (right after sign-up) it
 * is just a button; otherwise it also asks for the address. The server allows 3 a hour, so the
 * button waits a minute after each send and for the full wait if the limit is reached.
 */
export default function ResendVerification({ email: knownEmail }) {
  const [email, setEmail] = useState(knownEmail ?? "");
  const [emailError, setEmailError] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [resend, { isLoading }] = useResendVerificationMutation();
  const { remaining, start } = useCountdown();

  async function onSubmit(event) {
    event.preventDefault();
    const address = email.trim();
    if (!isValidEmail(address)) {
      setEmailError("Enter a valid email address.");
      return;
    }
    setEmailError(null);
    setFeedback(null);

    const result = await resend({ email: address });
    if (!result.error) {
      setFeedback({ variant: "success", message: result.data.message });
      start(COOLDOWN_SECONDS);
      return;
    }
    const error = parseApiError(result.error);
    if (error.code === "throttled") {
      const wait = error.retryAfterSeconds ?? 3600;
      setFeedback({
        variant: "warning",
        message: `You have asked for this email too many times. Please try again in ${formatWait(wait)}.`,
      });
      start(wait);
    } else {
      setFeedback({ variant: "error", message: error.message });
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      {feedback && <Alert variant={feedback.variant}>{feedback.message}</Alert>}
      {knownEmail === undefined && (
        <TextField
          label="Email address"
          type="email"
          name="email"
          autoComplete="email"
          value={email}
          error={emailError}
          onChange={(event) => setEmail(event.target.value)}
        />
      )}
      <Button type="submit" variant="secondary" fullWidth loading={isLoading} disabled={remaining > 0}>
        {remaining > 0 ? `You can send it again in ${formatWait(remaining)}` : "Send the email again"}
      </Button>
    </form>
  );
}