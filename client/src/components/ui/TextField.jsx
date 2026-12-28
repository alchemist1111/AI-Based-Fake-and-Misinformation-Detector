import { useId } from "react";
import { cx } from "../../lib/cx";

/**
 * A labelled text input with an optional hint and error message.
 * The label, hint and error are connected to the input for screen readers.
 * `suffix` is something shown inside the right edge of the input (the password eye button).
 */
export default function TextField({ label, error, hint, id, suffix, className, ref, ...props }) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const hintId = `${inputId}-hint`;
  const errorId = `${inputId}-error`;
  const describedBy = [hint && hintId, error && errorId].filter(Boolean).join(" ");

  return (
    <div className={className}>
      <label htmlFor={inputId} className="mb-1.5 block text-sm font-medium text-slate-700">
        {label}
      </label>
      <div className="relative">
        <input
          ref={ref}
          id={inputId}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy || undefined}
          className={cx(
            "block w-full rounded-lg border bg-white px-3 py-2.5 text-sm text-slate-900",
            "placeholder:text-slate-400 focus:outline-2 focus:outline-offset-0",
            error
              ? "border-red-400 focus:outline-red-500"
              : "border-slate-300 focus:outline-indigo-600",
            suffix && "pr-11",
          )}
          {...props}
        />
        {suffix && <div className="absolute inset-y-0 right-0 flex items-center pr-2">{suffix}</div>}
      </div>
      {hint && (
        <p id={hintId} className="mt-1.5 text-xs text-slate-500">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="mt-1.5 text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}