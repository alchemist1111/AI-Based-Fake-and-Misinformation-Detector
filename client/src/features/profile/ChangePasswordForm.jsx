import { useEffect, useRef, useState } from "react";
import { useSelector } from "react-redux";
import { parseApiError } from "../../api/errors";
import Alert from "../../components/ui/Alert";
import Button from "../../components/ui/Button";
import PasswordField from "../../components/ui/PasswordField";
import { useChangePasswordMutation } from "../auth/authApi";
import { selectCurrentUser } from "../auth/authSlice";
import PasswordRules from "../auth/components/PasswordRules";
import { joinFieldErrors, validateNewPassword } from "../auth/newPassword";

const EMPTY = { current: "", password: "", confirm: "" };

/** Change password for people who have one; Google-only accounts are told there is none. */
export default function ChangePasswordForm() {
  const user = useSelector(selectCurrentUser);
  const formRef = useRef(null);
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [feedback, setFeedback] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [changePassword, { isLoading }] = useChangePasswordMutation();

  useEffect(() => {
    if (attempt > 0) formRef.current?.querySelector('[aria-invalid="true"]')?.focus();
  }, [attempt, errors]);

  const change = (field) => (event) => setValues((current) => ({ ...current, [field]: event.target.value }));

  async function onSubmit(event) {
    event.preventDefault();
    setFeedback(null);
    const problems = {};
    if (!values.current) problems.current_password = "Enter your current password.";
    const newProblems = validateNewPassword(values.password, values.confirm);
    if (newProblems.password) problems.new_password = newProblems.password;
    if (newProblems.confirm) problems.new_password_confirm = newProblems.confirm;
    setErrors(problems);
    if (Object.keys(problems).length) {
      setAttempt((n) => n + 1);
      return;
    }

    const result = await changePassword({
      current_password: values.current,
      new_password: values.password,
      new_password_confirm: values.confirm,
    });
    if (!result.error) {
      setValues(EMPTY);
      setFeedback({
        variant: "success",
        message: "Your password has been changed. You were signed out on all your other devices.",
      });
      return;
    }
    const parsed = parseApiError(result.error);
    setErrors(joinFieldErrors(parsed));
    if (parsed.code !== "validation") setFeedback({ variant: "error", message: parsed.message });
    if (parsed.fieldErrors.current_password) setValues((current) => ({ ...current, current: "" }));
    setAttempt((n) => n + 1);
  }

  return (
    <section aria-labelledby="password-heading" className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <h2 id="password-heading" className="text-lg font-semibold text-slate-900">
        Password
      </h2>
      {user.has_password === false ? (
        <p className="mt-4 max-w-md text-sm text-slate-600">
          You sign in with Google, so this account has no password to change. Your Google account
          keeps your sign-in secure.
        </p>
      ) : (
        <form ref={formRef} onSubmit={onSubmit} noValidate className="mt-4 max-w-md space-y-4">
          {feedback && <Alert variant={feedback.variant}>{feedback.message}</Alert>}
          <PasswordField
            label="Current password"
            name="current_password"
            autoComplete="current-password"
            value={values.current}
            error={errors.current_password}
            onChange={change("current")}
          />
          <div className="space-y-3">
            <PasswordField
              label="New password"
              name="new_password"
              autoComplete="new-password"
              value={values.password}
              error={errors.new_password}
              onChange={change("password")}
            />
            <PasswordRules password={values.password} />
          </div>
          <PasswordField
            label="Confirm new password"
            name="new_password_confirm"
            autoComplete="new-password"
            value={values.confirm}
            error={errors.new_password_confirm}
            onChange={change("confirm")}
          />
          <Button type="submit" loading={isLoading}>
            Change password
          </Button>
        </form>
      )}
    </section>
  );
}