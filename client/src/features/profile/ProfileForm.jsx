import { useEffect, useRef, useState } from "react";
import { useSelector } from "react-redux";
import { parseApiError } from "../../api/errors";
import Alert from "../../components/ui/Alert";
import Button from "../../components/ui/Button";
import TextField from "../../components/ui/TextField";
import { useUpdateProfileMutation } from "../auth/authApi";
import { selectCurrentUser } from "../auth/authSlice";
import { validateFullName } from "../auth/validators";

const ROLE_LABELS = { user: "User", admin: "Administrator", super_admin: "Super administrator" };

/** The person's details. Only the name can be changed; the email and role are shown as they are. */
export default function ProfileForm() {
  const user = useSelector(selectCurrentUser);
  const formRef = useRef(null);
  const [name, setName] = useState(user.full_name);
  const [error, setError] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [update, { isLoading }] = useUpdateProfileMutation();

  useEffect(() => {
    if (attempt > 0) formRef.current?.querySelector('[aria-invalid="true"]')?.focus();
  }, [attempt, error]);

  const unchanged = name.trim().replace(/\s+/g, " ") === user.full_name;

  async function onSubmit(event) {
    event.preventDefault();
    setFeedback(null);
    const problem = validateFullName(name);
    if (problem) {
      setError(problem);
      setAttempt((n) => n + 1);
      return;
    }
    setError(null);
    const result = await update({ full_name: name.trim() });
    if (!result.error) {
      setName(result.data.full_name);
      setFeedback({ variant: "success", message: "Your name has been saved." });
      return;
    }
    const parsed = parseApiError(result.error);
    if (parsed.fieldErrors.full_name) {
      setError(parsed.fieldErrors.full_name.join(" "));
      setAttempt((n) => n + 1);
    } else {
      setFeedback({ variant: "error", message: parsed.message });
    }
  }

  return (
    <section aria-labelledby="profile-heading" className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 id="profile-heading" className="text-lg font-semibold text-slate-900">
        Your details
      </h2>
      <form ref={formRef} onSubmit={onSubmit} noValidate className="mt-4 max-w-md space-y-4">
        {feedback && <Alert variant={feedback.variant}>{feedback.message}</Alert>}
        <TextField
          label="Full name"
          name="full_name"
          autoComplete="name"
          value={name}
          error={error}
          onChange={(event) => {
            setName(event.target.value);
            setError(null);
            setFeedback(null);
          }}
        />
        <dl className="space-y-3 text-sm">
          <div>
            <dt className="font-medium text-slate-700">Email address</dt>
            <dd className="text-slate-600">
              {user.email} {user.is_email_verified ? "(verified)" : "(not verified)"}
            </dd>
          </div>
          <div>
            <dt className="font-medium text-slate-700">Role</dt>
            <dd className="text-slate-600">{ROLE_LABELS[user.role] ?? user.role}</dd>
          </div>
        </dl>
        <Button type="submit" loading={isLoading} disabled={unchanged}>
          Save name
        </Button>
      </form>
    </section>
  );
}