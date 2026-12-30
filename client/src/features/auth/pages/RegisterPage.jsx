import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { parseApiError } from "../../../api/errors";
import Alert from "../../../components/ui/Alert";
import Button from "../../../components/ui/Button";
import Checkbox from "../../../components/ui/Checkbox";
import PasswordField from "../../../components/ui/PasswordField";
import TextField from "../../../components/ui/TextField";
import TextLink from "../../../components/ui/TextLink";
import { useRegisterMutation } from "../authApi";
import AuthLayout from "../components/AuthLayout";
import GoogleSignIn from "../google/GoogleSignIn";
import PasswordRules from "../components/PasswordRules";
import { validateRegister } from "../validators";

const EMPTY = { full_name: "", email: "", password: "", password_confirm: "", accept_terms: false };

export default function RegisterPage() {
  const navigate = useNavigate();
  const formRef = useRef(null);
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [alert, setAlert] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [register, { isLoading }] = useRegisterMutation();

  // After a failed submit, move the cursor to the first field with a problem
  useEffect(() => {
    if (attempt > 0) formRef.current?.querySelector('[aria-invalid="true"]')?.focus();
  }, [attempt, errors]);

  const change = (field) => (event) => {
    const value = event.target.type === "checkbox" ? event.target.checked : event.target.value;
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  };

  async function onSubmit(event) {
    event.preventDefault();
    setAlert(null);
    const problems = validateRegister(values);
    if (Object.keys(problems).length) {
      setErrors(problems);
      setAttempt((n) => n + 1);
      return;
    }

    const email = values.email.trim();
    const result = await register({
      full_name: values.full_name.trim(),
      email,
      password: values.password,
      password_confirm: values.password_confirm,
      accept_terms: values.accept_terms,
    });

    if (!result.error) {
      navigate("/check-email", { state: { email }, replace: true });
      return;
    }
    const error = parseApiError(result.error);
    const fields = {};
    for (const [field, messages] of Object.entries(error.fieldErrors)) fields[field] = messages.join(" ");
    setErrors(fields);
    if (error.code !== "validation") setAlert(error.message); // network, rate limit, server
    setAttempt((n) => n + 1);
  }

  const emailTaken = /already exists/i.test(errors.email ?? "");
  const emailError = emailTaken ? (
    <>
      {errors.email} <TextLink to="/login">Sign in instead</TextLink>
    </>
  ) : (
    errors.email
  );

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Check news, posts and images with the help of AI."
      footer={
        <>
          Already have an account? <TextLink to="/login">Sign in</TextLink>
        </>
      }
    >
      <form ref={formRef} onSubmit={onSubmit} noValidate className="space-y-4">
        {alert && <Alert variant="error">{alert}</Alert>}
        <TextField
          label="Full name"
          name="full_name"
          autoComplete="name"
          value={values.full_name}
          error={errors.full_name}
          onChange={change("full_name")}
        />
        <TextField
          label="Email address"
          name="email"
          type="email"
          autoComplete="email"
          value={values.email}
          error={emailError}
          onChange={change("email")}
        />
        <div className="space-y-3">
          <PasswordField
            label="Password"
            name="password"
            autoComplete="new-password"
            value={values.password}
            error={errors.password}
            onChange={change("password")}
          />
          <PasswordRules password={values.password} />
        </div>
        <PasswordField
          label="Confirm password"
          name="password_confirm"
          autoComplete="new-password"
          value={values.password_confirm}
          error={errors.password_confirm}
          onChange={change("password_confirm")}
        />
        <Checkbox
          name="accept_terms"
          checked={values.accept_terms}
          error={errors.accept_terms}
          onChange={change("accept_terms")}
          label={
            <>
              I accept the{" "}
              <TextLink to="/terms" target="_blank">
                terms of use
              </TextLink>{" "}
              and the{" "}
              <TextLink to="/privacy" target="_blank">
                privacy notice
              </TextLink>
              .
            </>
          }
        />
        <Button type="submit" fullWidth loading={isLoading}>
          Create account
        </Button>
      </form>
      <GoogleSignIn text="signup_with" />
    </AuthLayout>
  );
}