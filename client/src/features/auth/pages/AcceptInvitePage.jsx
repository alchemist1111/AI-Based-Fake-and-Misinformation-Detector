import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { parseApiError } from "../../../api/errors";
import Alert from "../../../components/ui/Alert";
import Button from "../../../components/ui/Button";
import PasswordField from "../../../components/ui/PasswordField";
import TextLink from "../../../components/ui/TextLink";
import { useAcceptInviteMutation } from "../../admin/adminApi";
import AuthLayout from "../components/AuthLayout";
import PasswordRules from "../components/PasswordRules";
import { joinFieldErrors, validateNewPassword } from "../newPassword";

/** The page the invitation email links to: /accept-invite?token=... The admin chooses a password. */
export default function AcceptInvitePage() {
  const token = useSearchParams()[0].get("token");
  const navigate = useNavigate();
  const formRef = useRef(null);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState({});
  const [failure, setFailure] = useState(null); // { message, code }
  const [attempt, setAttempt] = useState(0);
  const [accept, { isLoading }] = useAcceptInviteMutation();

  useEffect(() => {
    if (attempt > 0) formRef.current?.querySelector('[aria-invalid="true"]')?.focus();
  }, [attempt, errors]);

  if (!token) {
    return (
      <AuthLayout title="This link is incomplete">
        <Alert variant="error">
          The link is missing its code. Open the link from your invitation email again, or ask the
          super admin to send a new one.
        </Alert>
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

    const result = await accept({ token, password, password_confirm: confirm });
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
      title={linkDead ? "This invitation has expired" : "Set up your admin account"}
      subtitle={linkDead ? undefined : "Choose a password to finish. You will then sign in."}
      footer={<TextLink to="/login">Back to sign in</TextLink>}
    >
      {linkDead ? (
        <Alert variant="error">{failure.message}</Alert>
      ) : (
        <form ref={formRef} onSubmit={onSubmit} noValidate className="space-y-4">
          {failure && <Alert variant="error">{failure.message}</Alert>}
          <div className="space-y-3">
            <PasswordField
              label="Password"
              name="password"
              autoComplete="new-password"
              value={password}
              error={errors.password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <PasswordRules password={password} />
          </div>
          <PasswordField
            label="Confirm password"
            name="password_confirm"
            autoComplete="new-password"
            value={confirm}
            error={errors.password_confirm}
            onChange={(event) => setConfirm(event.target.value)}
          />
          <Button type="submit" fullWidth loading={isLoading}>
            Create my account
          </Button>
        </form>
      )}
    </AuthLayout>
  );
}