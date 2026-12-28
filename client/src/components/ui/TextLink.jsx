import { Link } from "react-router-dom";
import { cx } from "../../lib/cx";

/** A link to another page of the app. */
export default function TextLink({ className, ...props }) {
  return (
    <Link
      className={cx(
        "font-medium text-indigo-700 hover:text-indigo-900 hover:underline",
        "focus-visible:outline-2 focus-visible:outline-indigo-600",
        className,
      )}
      {...props}
    />
  );
}