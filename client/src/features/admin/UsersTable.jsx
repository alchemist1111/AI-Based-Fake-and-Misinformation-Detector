import { Link } from "react-router-dom";
import { cx } from "../../lib/cx";
import { formatDate } from "../../lib/time";
import { actionsFor, canManage } from "./userActions";

const ROLE_LABELS = { user: "User", admin: "Admin", super_admin: "Super admin" };
const STATUS_STYLES = {
  active: "bg-green-100 text-green-800",
  suspended: "bg-amber-100 text-amber-900",
  deleted: "bg-red-100 text-red-800",
};

function Badge({ tone, children }) {
  return (
    <span className={cx("inline-block rounded-full px-2 py-0.5 text-xs font-medium", tone)}>
      {children}
    </span>
  );
}

function StatusBadge({ user }) {
  if (user.is_pending_invite && user.status === "active") {
    return <Badge tone="bg-sky-100 text-sky-800">Pending invite</Badge>;
  }
  const label = user.status[0].toUpperCase() + user.status.slice(1);
  return (
    <span className="inline-flex flex-wrap gap-1">
      <Badge tone={STATUS_STYLES[user.status]}>{label}</Badge>
      {user.is_pending_invite && <Badge tone="bg-sky-100 text-sky-800">Pending invite</Badge>}
    </span>
  );
}

function SortHeader({ field, ordering, onSort, children }) {
  const active = ordering.replace(/^-/, "") === field;
  const descending = active && ordering.startsWith("-");
  return (
    <th
      scope="col"
      aria-sort={active ? (descending ? "descending" : "ascending") : "none"}
      className="px-4 py-3 text-left"
    >
      <button
        type="button"
        onClick={() => onSort(field)}
        className="inline-flex items-center gap-1 font-semibold text-slate-700 hover:text-slate-900"
      >
        {children}
        <span aria-hidden="true" className="text-xs text-slate-400">
          {active ? (descending ? "▼" : "▲") : "↕"}
        </span>
      </button>
    </th>
  );
}

/** The user list. Buttons appear only for accounts the signed-in person may change. */
export default function UsersTable({ users, actor, ordering, onSort, onAction, dimmed }) {
  return (
    <div
      className={cx(
        "overflow-x-auto rounded-2xl bg-white shadow-sm ring-1 ring-slate-200",
        dimmed && "opacity-60",
      )}
    >
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <caption className="sr-only">Users</caption>
        <thead className="bg-slate-50">
          <tr>
            <SortHeader field="full_name" ordering={ordering} onSort={onSort}>
              Name
            </SortHeader>
            <SortHeader field="email" ordering={ordering} onSort={onSort}>
              Email
            </SortHeader>
            <th scope="col" className="px-4 py-3 text-left font-semibold text-slate-700">
              Role
            </th>
            <th scope="col" className="px-4 py-3 text-left font-semibold text-slate-700">
              Status
            </th>
            <th scope="col" className="px-4 py-3 text-left font-semibold text-slate-700">
              Email verified
            </th>
            <SortHeader field="created_at" ordering={ordering} onSort={onSort}>
              Joined
            </SortHeader>
            <SortHeader field="last_login" ordering={ordering} onSort={onSort}>
              Last sign-in
            </SortHeader>
            <th scope="col" className="px-4 py-3 text-left font-semibold text-slate-700">
              Actions
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {users.map((user) => (
            <tr key={user.id}>
              <th
                scope="row"
                className="whitespace-nowrap px-4 py-3 text-left font-medium text-slate-900"
              >
                {user.full_name}
                {user.id === actor.id && (
                  <span className="ml-2 text-xs font-normal text-slate-500">(you)</span>
                )}
              </th>
              <td className="px-4 py-3 text-slate-700">{user.email}</td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-700">
                {ROLE_LABELS[user.role] ?? user.role}
              </td>
              <td className="px-4 py-3">
                <StatusBadge user={user} />
              </td>
              <td className="px-4 py-3 text-slate-700">{user.is_email_verified ? "Yes" : "No"}</td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-700">
                {formatDate(user.created_at)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-700">
                {formatDate(user.last_login)}
              </td>
              <td className="px-4 py-3">
                <div className="flex flex-wrap gap-2">
                  {canManage(actor, user) &&
                    actionsFor(user).map((action) => (
                      <button
                        key={action.key}
                        type="button"
                        onClick={() => onAction(user, action)}
                        aria-label={`${action.label} ${user.full_name}`}
                        className="rounded-md px-2 py-1 text-sm font-medium text-indigo-700 hover:bg-indigo-50"
                      >
                        {action.label}
                      </button>
                    ))}
                  {actor.role === "super_admin" &&
                    user.is_pending_invite &&
                    user.status === "active" && (
                      <Link
                        to="/admin/invite"
                        state={{ email: user.email, full_name: user.full_name }}
                        aria-label={`Resend invitation to ${user.full_name}`}
                        className="rounded-md px-2 py-1 text-sm font-medium text-indigo-700 hover:bg-indigo-50"
                      >
                        Resend invitation
                      </Link>
                    )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}