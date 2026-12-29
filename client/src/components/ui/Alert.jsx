import { cx } from "../../lib/cx";

const VARIANTS = {
  error: "border-red-200 bg-red-50 text-red-800",
  success: "border-green-200 bg-green-50 text-green-800",
  info: "border-sky-200 bg-sky-50 text-sky-800",
  warning: "border-amber-200 bg-amber-50 text-amber-900",
};

/** A message box. Errors are announced at once by screen readers; the rest politely. */
export default function Alert({ variant = "info", title, children, className }) {
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={cx("rounded-lg border px-4 py-3 text-sm", VARIANTS[variant], className)}
    >
      {title && <p className="font-semibold">{title}</p>}
      {children && <div className={title ? "mt-1" : undefined}>{children}</div>}
    </div>
  );
}