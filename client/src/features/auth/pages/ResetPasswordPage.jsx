import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { parseApiError } from "../../../api/errors";
import Alert from "../../../components/ui/Alert";
import Button from "../../../components/ui/Button";
import PasswordField from "../../../components/ui/PasswordField";
import TextLink from "../../../components/ui/TextLink";
import { useConfirmPasswordResetMutation } from "../authApi";
import AuthLayout from "../components/AuthLayout";
import PasswordRules from "../components/PasswordRules";
import { joinFieldErrors, validateNewPassword } from "../newPassword";

/** The page the reset email links to: /reset-password?token=... */
export default function ResetPasswordPage() {
  const token = useSearchParams()[0].get("token");
  const navigate = useNavigate();
  const formRef = useRef(null);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState({});
  const [failure, setFailure] = useState(null); // { message, code }
  const [attempt, setAttempt] = useState(0);
  const [confirmReset, { isLoading }] = useConfirmPasswordResetMutation();

  useEffect(() => {
    if (attempt > 0) formRef.current?.querySelector('[aria-invalid="true"]')?.focus();
  }, [attempt, errors]);

  if (!token) {
    return (
      <AuthLayout title="This link is incomplete">
        <div className="space-y-4">
          <Alert variant="error">
            The link is missing its code. Open the link from your email again, or ask for a new one.
          </Alert>
          <TextLink to="/forgot-password" className="block text-center">
            Ask for a new link
          </TextLink>
        </div>
      </AuthLayout>
    );
  }

  async function onSubmit(event) {
    event.preventDefault();
    setFailure(null);
    const problems = validateNewPassword(password, confirm);
    if (Object.keys(problems).length) {
      setErrors({ password: problems.password, password_confirm: problems.confirm });
      setAttempt((n) => n + 1);
      return;
    }
    setErrors({});

    const result = await confirmReset({ token, password, password_confirm: confirm });
    if (!result.error) {
      navigate("/login", {
        replace: true,
        state: { notice: { variant: "success", message: result.data.message } },
      });
      return;
    }
    const error = parseApiError(result.error);
    setErrors(joinFieldErrors(error));
    if (error.code !== "validation") setFailure({ message: error.message, code: error.code });
    setAttempt((n) => n + 1);
  }

  const linkDead = failure?.code === "invalid_token";
  return (
    <AuthLayout
      title={linkDead ? "This link has expired" : "Choose a new password"}
      subtitle={linkDead ? undefined : "After this, you will sign in again on every device."}
      footer={<TextLink to="/login">Back to sign in</TextLink>}
    >
      {linkDead ? (
        <div className="space-y-4">
          <Alert variant="error">{failure.message}</Alert>
          <TextLink to="/forgot-password" className="block text-center">
            Ask for a new link
          </TextLink>
        </div>
      ) : (
        <form ref={formRef} onSubmit={onSubmit} noValidate className="space-y-4">
          {failure && <Alert variant="error">{failure.message}</Alert>}
          <div className="space-y-3">
            <PasswordField
              label="New password"
              name="password"
              autoComplete="new-password"
              value={password}
              error={errors.password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <PasswordRules password={password} />
          </div>
          <PasswordField
            label="Confirm new password"
            name="password_confirm"
            autoComplete="new-password"
            value={confirm}
            error={errors.password_confirm}
            onChange={(event) => setConfirm(event.target.value)}
          />
          <Button type="submit" fullWidth loading={isLoading}>
            Change password
          </Button>
        </form>
      )}
    </AuthLayout>
  );
}