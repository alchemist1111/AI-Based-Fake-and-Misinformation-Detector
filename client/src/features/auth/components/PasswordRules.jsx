import { cx } from "../../../lib/cx";
import { checkPassword } from "../passwordRules";

/** A live checklist under a new-password field. Each rule turns green once it is met. */
export default function PasswordRules({ password, id }) {
  return (
    <ul id={id} aria-label="Password requirements" className="space-y-1 text-xs">
      {checkPassword(password).map((rule) => (
        <li
          key={rule.id}
          className={cx("flex items-center gap-2", rule.met ? "text-green-700" : "text-slate-500")}
        >
          <span aria-hidden="true">{rule.met ? "✓" : "○"}</span>
          <span>
            {rule.label}
            <span className="sr-only"> {rule.met ? "(met)" : "(not met)"}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}