import { useState } from "react";
import TextField from "./TextField";

/** A password input with a button to show or hide what was typed. */
export default function PasswordField({ autoComplete = "current-password", ...props }) {
  const [visible, setVisible] = useState(false);
  return (
    <TextField
      {...props}
      type={visible ? "text" : "password"}
      autoComplete={autoComplete}
      suffix={
        <button
          type="button"
          onClick={() => setVisible((shown) => !shown)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
          className="rounded-md px-2 py-1 text-xs font-medium text-slate-500 hover:text-slate-800 focus-visible:outline-2 focus-visible:outline-indigo-600"
        >
          {visible ? "Hide" : "Show"}
        </button>
      }
    />
  );
}