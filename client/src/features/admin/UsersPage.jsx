import { useEffect, useState } from "react";
import { useSelector } from "react-redux";
import { Link, useSearchParams } from "react-router-dom";
import { parseApiError } from "../../api/errors";
import Alert from "../../components/ui/Alert";
import Button from "../../components/ui/Button";
import ConfirmDialog from "../../components/ui/ConfirmDialog";
import SelectField from "../../components/ui/SelectField";
import Spinner from "../../components/Spinner";
import TextField from "../../components/ui/TextField";
import { selectCurrentUser } from "../auth/authSlice";
import { useListUsersQuery, useSetUserStatusMutation } from "./adminApi";
import UsersTable from "./UsersTable";

const PAGE_SIZE = 20;
const DEFAULT_ORDERING = "-created_at";

const ROLE_OPTIONS = [
  { value: "", label: "All roles" },
  { value: "user", label: "Users" },
  { value: "admin", label: "Admins" },
  { value: "super_admin", label: "Super admin" },
];
const STATUS_OPTIONS = [
  { value: "", label: "All statuses" },
  { value: "active", label: "Active" },
  { value: "suspended", label: "Suspended" },
  { value: "deleted", label: "Deleted" },
];
const VERIFIED_OPTIONS = [
  { value: "", label: "Verified or not" },
  { value: "true", label: "Email verified" },
  { value: "false", label: "Email not verified" },
];

/** The user list for admins. The search, filters, order and page live in the address bar. */
export default function UsersPage() {
  const actor = useSelector(selectCurrentUser);
  const [params, setParams] = useSearchParams();
  const search = params.get("search") ?? "";
  const role = params.get("role") ?? "";
  const status = params.get("status") ?? "";
  const verified = params.get("verified") ?? "";
  const ordering = params.get("ordering") ?? DEFAULT_ORDERING;
  const page = Math.max(1, Number(params.get("page")) || 1);

  // The search box updates at once; the list and address follow when typing pauses
  const [searchText, setSearchText] = useState(search);
  const [notice, setNotice] = useState(null);
  const [asking, setAsking] = useState(null); // { user, action }
  const [dialogError, setDialogError] = useState(null);
  const [setUserStatus, { isLoading: changing }] = useSetUserStatusMutation();

  function update(changes, { keepPage = false } = {}) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        for (const [key, value] of Object.entries(changes)) {
          if (value) next.set(key, value);
          else next.delete(key);
        }
        if (!keepPage) next.delete("page");
        return next;
      },
      { replace: true },
    );
  }

  useEffect(() => {
    if (searchText.trim() === search) return undefined;
    const timer = setTimeout(() => update({ search: searchText.trim() }), 400);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchText, search]);

  const query = {
    page,
    ...(search && { search }),
    ...(role && { role }),
    ...(status && { status }),
    ...(verified && { is_email_verified: verified }),
    ordering,
  };
  const { data, error, isFetching, isLoading, refetch } = useListUsersQuery(query);
  const failure = error ? parseApiError(error) : null;

  // A page past the end (for example after deleting the last row of it) goes back to page 1
  useEffect(() => {
    if (failure?.status === 404 && page > 1) update({ page: "" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [failure?.status, page]);

  const total = data?.count ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const first = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const last = Math.min(total, page * PAGE_SIZE);
  const filtered = Boolean(search || role || status || verified);

  function onSort(field) {
    const current = ordering.replace(/^-/, "");
    const next = current === field ? (ordering.startsWith("-") ? field : `-${field}`) : field;
    update({ ordering: next === DEFAULT_ORDERING ? "" : next });
  }

  async function confirm() {
    const { user, action } = asking;
    setDialogError(null);
    const result = await setUserStatus({ id: user.id, status: action.status });
    if (result.error) {
      setDialogError(parseApiError(result.error).message);
      return;
    }
    setAsking(null);
    setNotice(`${user.full_name} ${action.done}`);
  }

  function clearFilters() {
    setSearchText("");
    setParams({}, { replace: true });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-slate-900">Users</h1>
        {actor.role === "super_admin" && (
          <Link
            to="/admin/invite"
            className="rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Invite an admin
          </Link>
        )}
      </div>

      {notice && (
        <Alert variant="success">
          <div className="flex items-start justify-between gap-3">
            <span>{notice}</span>
            <button type="button" onClick={() => setNotice(null)} className="font-medium underline">
              Dismiss
            </button>
          </div>
        </Alert>
      )}

      <form
        role="search"
        aria-label="Filter users"
        onSubmit={(event) => event.preventDefault()}
        className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <TextField
          label="Search"
          name="search"
          type="search"
          placeholder="Name or email"
          value={searchText}
          onChange={(event) => setSearchText(event.target.value)}
        />
        <SelectField
          label="Role"
          options={ROLE_OPTIONS}
          value={role}
          onChange={(event) => update({ role: event.target.value })}
        />
        <SelectField
          label="Status"
          options={STATUS_OPTIONS}
          value={status}
          onChange={(event) => update({ status: event.target.value })}
        />
        <SelectField
          label="Email"
          options={VERIFIED_OPTIONS}
          value={verified}
          onChange={(event) => update({ verified: event.target.value })}
        />
      </form>

      {isLoading && <Spinner label="Loading users" />}

      {failure && failure.status !== 404 && (
        <Alert variant="error">
          <p>{failure.message}</p>
          <Button variant="secondary" className="mt-3" onClick={refetch}>
            Try again
          </Button>
        </Alert>
      )}

      {data && (
        <>
          <p className="text-sm text-slate-600" aria-live="polite">
            {total === 0
              ? "No users found."
              : `Showing ${first}–${last} of ${total} user${total === 1 ? "" : "s"}`}
          </p>
          {total === 0 ? (
            filtered && (
              <Button variant="secondary" onClick={clearFilters}>
                Clear search and filters
              </Button>
            )
          ) : (
            <UsersTable
              users={data.results}
              actor={actor}
              ordering={ordering}
              onSort={onSort}
              onAction={(user, action) => {
                setDialogError(null);
                setNotice(null);
                setAsking({ user, action });
              }}
              dimmed={isFetching}
            />
          )}
          {pages > 1 && (
            <nav aria-label="Pages" className="flex items-center justify-between">
              <Button
                variant="secondary"
                disabled={page <= 1}
                onClick={() => update({ page: String(page - 1) }, { keepPage: true })}
              >
                Previous
              </Button>
              <span className="text-sm text-slate-600">
                Page {page} of {pages}
              </span>
              <Button
                variant="secondary"
                disabled={page >= pages}
                onClick={() => update({ page: String(page + 1) }, { keepPage: true })}
              >
                Next
              </Button>
            </nav>
          )}
        </>
      )}

      {asking && (
        <ConfirmDialog
          title={`${asking.action.label} ${asking.user.full_name}?`}
          confirmLabel={asking.action.confirmLabel}
          variant={asking.action.variant}
          loading={changing}
          error={dialogError}
          onConfirm={confirm}
          onCancel={() => setAsking(null)}
        >
          <p>
            {asking.user.email}. {asking.action.message}
          </p>
        </ConfirmDialog>
      )}
    </div>
  );
}