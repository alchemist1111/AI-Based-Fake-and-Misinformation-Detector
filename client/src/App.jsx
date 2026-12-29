import { useState } from "react";
import { useSelector } from "react-redux";
import Alert from "./components/ui/Alert";
import Button from "./components/ui/Button";
import Checkbox from "./components/ui/Checkbox";
import PasswordField from "./components/ui/PasswordField";
import TextField from "./components/ui/TextField";
import AuthLayout from "./features/auth/components/AuthLayout";
import PasswordRules from "./features/auth/components/PasswordRules";
import { selectAuthStatus } from "./features/auth/authSlice";


export default function App() {
  const status = useSelector(selectAuthStatus);
  const [password, setPassword] = useState("");
  return (
    <AuthLayout
      title="UI preview"
      subtitle={`Session: ${status}. This page is replaced in step 3.`}
      footer="Footer text and links go here"
    >
      <form className="space-y-4" onSubmit={(event) => event.preventDefault()}>
        <Alert variant="info">An information message.</Alert>
        <TextField label="Email address" type="email" placeholder="you@example.com" />
        <TextField label="With an error" error="This field is required." />
        <PasswordField
          label="Password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <PasswordRules password={password} />
        <Checkbox label="I accept the terms of use" />
        <Button type="submit" fullWidth>
          Primary button
        </Button>
        <Button variant="secondary" fullWidth loading>
          Loading
        </Button>
      </form>
    </AuthLayout>
  );
}