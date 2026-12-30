import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { parseApiError } from "../../../api/errors";
import Alert from "../../../components/ui/Alert";
import Button from "../../../components/ui/Button";
import PasswordField from "../../../components/ui/PasswordField";
import TextField from "../../../components/ui/TextField";
import TextLink from "../../../components/ui/TextLink";
import { useLoginMutation } from "../authApi";
import AuthLayout from "../components/AuthLayout";
import GoogleSignIn from "../google/GoogleSignIn";
import ResendVerification from "../components/ResendVerification";
import { isValidEmail } from "../validators";

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const formRef = useRef(null);
  const passwordRef = useRef(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState({});
  const [failure, setFailure] = useState(null); // { message, code }
  const [attempt, setAttempt] = useState(0);
  const [login, { isLoading }] = useLoginMutation();

  const notice = location.state?.notice; 
  const from = location.state?.from?.pathname ?? "/";

  // After a failed attempt, put the cursor where the person must act
  useEffect(() => {
    if (attempt === 0) return;
    const invalid = formRef.current?.querySelector('[aria-invalid="true"]');
    if (invalid) invalid.focus();
    else if (failure?.code === "invalid_credentials") passwordRef.current?.focus();
  }, [attempt, errors, failure]);

  async function onSubmit(event) {
    event.preventDefault();
    setFailure(null);
    const problems = {};
    if (!email.trim()) problems.email = "Enter your email address.";
    else if (!isValidEmail(email)) problems.email = "Enter a valid email address.";
    if (!password) problems.password = "Enter your password.";
    setErrors(problems);
    if (Object.keys(problems).length) {
      setAttempt((n) => n + 1);
      return;
    }

    const result = await login({ email: email.trim(), password });
    if (!result.error) {
      navigate(from, { replace: true });
      return;
    }
    const error = parseApiError(result.error);
    setFailure({ message: error.message, code: error.code });
    if (error.code === "invalid_credentials") setPassword(""); 
    setAttempt((n) => n + 1);
  }

  return (
    <AuthLayout
      title="Sign in"
      subtitle="Welcome back. Sign in to check news, posts and images."
      footer={
        <>
          New here? <TextLink to="/register">Create an account</TextLink>
        </>
      }
    >
      <form ref={formRef} onSubmit={onSubmit} noValidate className="space-y-4">
        {notice && <Alert variant={notice.variant}>{notice.message}</Alert>}
        {failure && <Alert variant="error">{failure.message}</Alert>}
        <TextField
          label="Email address"
          name="email"
          type="email"
          autoComplete="username"
          value={email}
          error={errors.email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <div>
          <PasswordField
            ref={passwordRef}
            label="Password"
            name="password"
            autoComplete="current-password"
            value={password}
            error={errors.password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <p className="mt-2 text-right text-sm">
            <TextLink to="/forgot-password">Forgot your password?</TextLink>
          </p>
        </div>
        <Button type="submit" fullWidth loading={isLoading}>
          Sign in
        </Button>
      </form>
      <GoogleSignIn text="signin_with" />
      {failure?.code === "email_not_verified" && (
        <div className="mt-4 border-t border-slate-200 pt-4">
          <ResendVerification email={email.trim()} />
        </div>
      )}
    </AuthLayout>
  );
}