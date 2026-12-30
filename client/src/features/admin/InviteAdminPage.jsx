import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { parseApiError } from "../../api/errors";
import Alert from "../../components/ui/Alert";
import Button from "../../components/ui/Button";
import TextField from "../../components/ui/TextField";
import TextLink from "../../components/ui/TextLink";
import { isValidEmail, validateFullName } from "../auth/validators";
import { useInviteAdminMutation } from "./adminApi";

/** The super admin invites an admin. They get an email with a link to choose their password. */
export default function InviteAdminPage() {
  const prefill = useLocation().state; // set by "Resend invitation" in the user list
  const formRef = useRef(null);
  const [values, setValues] = useState({
    full_name: prefill?.full_name ?? "",
    email: prefill?.email ?? "",
  });
  const [errors, setErrors] = useState({});
  const [success, setSuccess] = useState(null);
  const [failure, setFailure] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [invite, { isLoading }] = useInviteAdminMutation();

  useEffect(() => {
    if (attempt > 0) formRef.current?.querySelector('[aria-invalid="true"]')?.focus();
  }, [attempt, errors]);

  const change = (field) => (event) => {
    setValues((current) => ({ ...current, [field]: event.target.value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  };

  async function onSubmit(event) {
    event.preventDefault();
    setSuccess(null);
    setFailure(null);
    const problems = {};
    const nameProblem = validateFullName(values.full_name);
    if (nameProblem) problems.full_name = nameProblem;
    if (!values.email.trim()) problems.email = "Enter the email address.";
    else if (!isValidEmail(values.email)) problems.email = "Enter a valid email address.";
    setErrors(problems);
    if (Object.keys(problems).length) {
      setAttempt((n) => n + 1);
      return;
    }

    const result = await invite({ full_name: values.full_name.trim(), email: values.email.trim() });
    if (!result.error) {
      setSuccess(result.data.message);
      setValues({ full_name: "", email: "" });
      return;
    }
    const error = parseApiError(result.error);
    if (error.code === "account_exists") setErrors({ email: error.message });
    else if (error.code === "validation") {
      const fields = {};
      for (const [field, messages] of Object.entries(error.fieldErrors))
        fields[field] = messages.join(" ");
      setErrors(fields);
    } else setFailure(error.message);
    setAttempt((n) => n + 1);
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Invite an admin</h1>
      <section className="max-w-md rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <p className="text-sm text-slate-600">
          We email them a link to choose a password. The link works once. Inviting an address that
          has not accepted yet sends a fresh link.
        </p>
        <form ref={formRef} onSubmit={onSubmit} noValidate className="mt-4 space-y-4">
          {success && <Alert variant="success">{success}</Alert>}
          {failure && <Alert variant="error">{failure}</Alert>}
          <TextField
            label="Full name"
            name="full_name"
            autoComplete="off"
            value={values.full_name}
            error={errors.full_name}
            onChange={change("full_name")}
          />
          <TextField
            label="Email address"
            name="email"
            type="email"
            autoComplete="off"
            value={values.email}
            error={errors.email}
            onChange={change("email")}
          />
          <Button type="submit" loading={isLoading}>
            Send invitation
          </Button>
        </form>
      </section>
      <p className="text-sm">
        <TextLink to="/admin/users">Back to users</TextLink>
      </p>
    </div>
  );
}