import { useId } from "react";
import { cx } from "../../lib/cx";

/** A labelled drop-down list. `options` is [{ value, label }]. */
export default function SelectField({ label, options, id, className, ...props }) {
  const autoId = useId();
  const selectId = id ?? autoId;
  return (
    <div className={className}>
      <label htmlFor={selectId} className="mb-1.5 block text-sm font-medium text-slate-700">
        {label}
      </label>
      <select
        id={selectId}
        className={cx(
          "block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900",
          "focus:outline-2 focus:outline-offset-0 focus:outline-indigo-600",
        )}
        {...props}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}