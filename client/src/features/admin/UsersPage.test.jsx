import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { server } from "../../tests/server";
import { API, renderApp, signedInStore } from "../../tests/utils";

const user = userEvent.setup();
const LIST = `${API}/auth/users/`;

const person = (n, extra = {}) => ({
  id: `id-${n}`,
  email: `person${n}@example.com`,
  full_name: `Person ${n}`,
  role: "user",
  status: "active",
  is_active: true,
  is_pending_invite: false,
  is_email_verified: true,
  has_google: false,
  has_password: true,
  created_at: "2026-03-05T12:00:00Z",
  last_login: null,
  locked_until: null,
  profile: { picture_url: "" },
  ...extra,
});

const admin = () => signedInStore({ id: "me", role: "admin", full_name: "Admin Me" });
const boss = () => signedInStore({ id: "me", role: "super_admin", full_name: "Boss Me" });

/** Answers the list with `rows` and records the query of every request. */
function serveList(rows, { count = rows.length } = {}) {
  const requests = [];
  server.use(
    http.get(LIST, ({ request }) => {
      requests.push(Object.fromEntries(new URL(request.url).searchParams));
      return HttpResponse.json({ count, next: null, previous: null, results: rows });
    }),
  );
  return requests;
}

const rowFor = (name) => screen.getByRole("row", { name: new RegExp(name) });

describe("UsersPage: the list", () => {
  it("asks for the newest first, with no filters, and shows each account", async () => {
    const requests = serveList([
      person(1, { last_login: "2026-04-10T12:00:00Z" }),
      person(2, { is_email_verified: false, role: "admin" }),
      person(3, { id: "me", full_name: "Admin Me", role: "admin" }),
    ]);
    renderApp("/admin/users", { store: admin() });
    expect(await screen.findByText("Person 1")).toBeInTheDocument();
    expect(requests[0]).toEqual({ page: "1", ordering: "-created_at" });
    expect(screen.getByText("Showing 1–3 of 3 users")).toBeInTheDocument();
    expect(within(rowFor("Person 1")).getByText("10 Apr 2026")).toBeInTheDocument();
    expect(within(rowFor("Person 1")).getByText("5 Mar 2026")).toBeInTheDocument();
    expect(within(rowFor("Person 2")).getByText("Never")).toBeInTheDocument();
    expect(within(rowFor("Person 2")).getByText("Admin")).toBeInTheDocument();
    expect(within(rowFor("Person 2")).getByText("No")).toBeInTheDocument();
    expect(within(rowFor("Admin Me")).getByText("(you)")).toBeInTheDocument();
  });

  it("starts from what is in the address", async () => {
    const requests = serveList([person(1)]);
    renderApp("/admin/users?search=ada&role=admin&status=suspended&verified=false&ordering=email&page=1", {
      store: boss(),
    });
    await screen.findByText("Person 1");
    expect(requests[0]).toEqual({
      page: "1",
      search: "ada",
      role: "admin",
      status: "suspended",
      is_email_verified: "false",
      ordering: "email",
    });
    expect(screen.getByLabelText("Search")).toHaveValue("ada");
    expect(screen.getByLabelText("Role")).toHaveValue("admin");
    expect(screen.getByLabelText("Status")).toHaveValue("suspended");
    expect(screen.getByLabelText("Email")).toHaveValue("false");
  });

  it("shows how many users there are and moves between pages of 20", async () => {
    const requests = serveList(Array.from({ length: 20 }, (_, i) => person(i + 1)), { count: 45 });
    renderApp("/admin/users", { store: admin() });
    expect(await screen.findByText("Showing 1–20 of 45 users")).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Showing 21–40 of 45 users")).toBeInTheDocument();
    expect(requests.at(-1).page).toBe("2");

    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Page 3 of 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(await screen.findByText("Page 2 of 3")).toBeInTheDocument();
  });

  it("shows no page buttons when everything fits on one page", async () => {
    serveList([person(1)]);
    renderApp("/admin/users", { store: admin() });
    await screen.findByText("Person 1");
    expect(screen.queryByRole("navigation", { name: "Pages" })).not.toBeInTheDocument();
  });

  it("searches after the person stops typing, and goes back to the first page", async () => {
    const requests = serveList([person(1)]);
    renderApp("/admin/users?page=2", { store: admin() });
    await screen.findByText("Person 1");
    await user.type(screen.getByLabelText("Search"), "ada");
    await waitFor(() => expect(requests.at(-1)).toMatchObject({ search: "ada", page: "1" }));
    expect(requests.filter((query) => query.search).length).toBe(1); // not one request per letter
  });

  it("filters by role, status and email verification", async () => {
    const requests = serveList([person(1)]);
    renderApp("/admin/users", { store: admin() });
    await screen.findByText("Person 1");
    await user.selectOptions(screen.getByLabelText("Role"), "admin");
    await waitFor(() => expect(requests.at(-1).role).toBe("admin"));
    await user.selectOptions(screen.getByLabelText("Status"), "suspended");
    await waitFor(() => expect(requests.at(-1)).toMatchObject({ role: "admin", status: "suspended" }));
    await user.selectOptions(screen.getByLabelText("Email"), "false");
    await waitFor(() => expect(requests.at(-1)).toMatchObject({ is_email_verified: "false" }));
  });

  it("sorts by a column, then reverses, and marks the column for screen readers", async () => {
    const requests = serveList([person(1)]);
    renderApp("/admin/users", { store: admin() });
    await screen.findByText("Person 1");
    const nameHeader = screen.getByRole("columnheader", { name: /^Name/ });
    expect(nameHeader).toHaveAttribute("aria-sort", "none");
    expect(screen.getByRole("columnheader", { name: /^Joined/ })).toHaveAttribute("aria-sort", "descending");

    await user.click(within(nameHeader).getByRole("button"));
    await waitFor(() => expect(requests.at(-1).ordering).toBe("full_name"));
    expect(screen.getByRole("columnheader", { name: /^Name/ })).toHaveAttribute("aria-sort", "ascending");

    await user.click(within(screen.getByRole("columnheader", { name: /^Name/ })).getByRole("button"));
    await waitFor(() => expect(requests.at(-1).ordering).toBe("-full_name"));
    expect(screen.getByRole("columnheader", { name: /^Name/ })).toHaveAttribute("aria-sort", "descending");
  });

  it("says when nothing matches and clears the filters", async () => {
    const requests = serveList([]);
    renderApp("/admin/users?role=admin", { store: admin() });
    expect(await screen.findByText("No users found.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear search and filters" }));
    await waitFor(() => expect(requests.at(-1)).toEqual({ page: "1", ordering: "-created_at" }));
    expect(screen.getByLabelText("Role")).toHaveValue("");
  });

  it("shows an error and tries again", async () => {
    let calls = 0;
    server.use(
      http.get(LIST, () => {
        calls += 1;
        if (calls === 1) return HttpResponse.json({}, { status: 500 });
        return HttpResponse.json({ count: 1, next: null, previous: null, results: [person(1)] });
      }),
    );
    renderApp("/admin/users", { store: admin() });
    expect(await screen.findByRole("alert")).toHaveTextContent(/went wrong on our side/i);
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Person 1")).toBeInTheDocument();
  });

  it("goes back to the first page when the page asked for no longer exists", async () => {
    const pages = [];
    server.use(
      http.get(LIST, ({ request }) => {
        const page = new URL(request.url).searchParams.get("page");
        pages.push(page);
        if (page !== "1") return HttpResponse.json({ detail: "Invalid page." }, { status: 404 });
        return HttpResponse.json({ count: 1, next: null, previous: null, results: [person(1)] });
      }),
    );
    renderApp("/admin/users?page=5", { store: admin() });
    expect(await screen.findByText("Person 1")).toBeInTheDocument();
    expect(pages).toEqual(["5", "1"]);
  });
});

describe("UsersPage: who sees which buttons", () => {
  const rows = [
    person(1, { full_name: "Ordinary Ann" }),
    person(2, { full_name: "Other Admin", role: "admin" }),
    person(3, { full_name: "Chief Boss", role: "super_admin" }),
    person(4, { id: "me", full_name: "Me Myself", role: "admin" }),
  ];

  it("lets an admin change ordinary users only", async () => {
    serveList(rows);
    renderApp("/admin/users", { store: admin() });
    await screen.findByText("Ordinary Ann");
    expect(screen.getByRole("button", { name: "Suspend Ordinary Ann" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Other Admin/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Chief Boss/ })).not.toBeInTheDocument();
    expect(within(screen.getByRole("table")).queryByRole("button", { name: /Me Myself/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Invite an admin" })).not.toBeInTheDocument();
  });

  it("lets the super admin change users and admins, but not the super admin or themselves", async () => {
    serveList([...rows.slice(0, 3), person(5, { id: "me", full_name: "Boss Me", role: "super_admin" })]);
    renderApp("/admin/users", { store: boss() });
    await screen.findByText("Ordinary Ann");
    expect(screen.getByRole("button", { name: "Suspend Ordinary Ann" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Suspend Other Admin" })).toBeInTheDocument();
    const table = within(screen.getByRole("table"));
    expect(table.queryByRole("button", { name: /Chief Boss/ })).not.toBeInTheDocument();
    expect(table.queryByRole("button", { name: /Boss Me/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Invite an admin" })).toHaveAttribute("href", "/admin/invite");
  });

  it("offers the right buttons for each state", async () => {
    serveList([
      person(1, { full_name: "Active Ann" }),
      person(2, { full_name: "Suspended Sam", status: "suspended" }),
      person(3, { full_name: "Deleted Dan", status: "deleted" }),
    ]);
    renderApp("/admin/users", { store: admin() });
    await screen.findByText("Active Ann");
    expect(within(rowFor("Active Ann")).getAllByRole("button").map((b) => b.textContent)).toEqual(["Suspend", "Delete"]);
    expect(within(rowFor("Suspended Sam")).getAllByRole("button").map((b) => b.textContent)).toEqual(["Reactivate", "Delete"]);
    expect(within(rowFor("Deleted Dan")).getAllByRole("button").map((b) => b.textContent)).toEqual(["Restore"]);
  });

  it("marks pending invitations, and only the super admin can resend them", async () => {
    const rowsWithInvite = [person(1, { full_name: "Invited Ida", role: "admin", is_active: false, is_pending_invite: true })];
    serveList(rowsWithInvite);
    renderApp("/admin/users", { store: boss() });
    await screen.findByText("Invited Ida");
    expect(within(rowFor("Invited Ida")).getByText("Pending invite")).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Resend invitation to Invited Ida" }));
    expect(await screen.findByRole("heading", { name: "Invite an admin" })).toBeInTheDocument();
    expect(screen.getByLabelText("Email address")).toHaveValue("person1@example.com");
  });

  it("does not offer 'resend' to an admin", async () => {
    serveList([person(1, { full_name: "Invited Ida", is_pending_invite: true, is_active: false })]);
    renderApp("/admin/users", { store: admin() });
    await screen.findByText("Invited Ida");
    expect(screen.queryByRole("link", { name: /Resend invitation/ })).not.toBeInTheDocument();
  });
});

describe("UsersPage: changing an account", () => {
  function serveChanges(initial, { statusAnswer } = {}) {
    let rows = initial;
    const posts = [];
    server.use(
      http.get(LIST, () => HttpResponse.json({ count: rows.length, next: null, previous: null, results: rows })),
      http.post(`${API}/auth/users/:id/status/`, async ({ params, request }) => {
        const body = await request.json();
        posts.push({ id: params.id, ...body });
        if (statusAnswer) return statusAnswer();
        rows = rows.map((row) => (row.id === params.id ? { ...row, status: body.status } : row));
        return HttpResponse.json(rows.find((row) => row.id === params.id));
      }),
    );
    return posts;
  }

  it("asks first, and does nothing if the person cancels", async () => {
    const posts = serveChanges([person(1, { full_name: "Ben Otieno" })]);
    renderApp("/admin/users", { store: admin() });
    await user.click(await screen.findByRole("button", { name: "Suspend Ben Otieno" }));
    const dialog = screen.getByRole("dialog", { name: "Suspend Ben Otieno?" });
    expect(within(dialog).getByText(/signed out right away/i)).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(posts).toEqual([]);
  });

  it("suspends, says so, and shows the new state in the list", async () => {
    const posts = serveChanges([person(1, { full_name: "Ben Otieno" })]);
    renderApp("/admin/users", { store: admin() });
    await user.click(await screen.findByRole("button", { name: "Suspend Ben Otieno" }));
    await user.click(screen.getByRole("button", { name: "Suspend account" }));
    expect(await screen.findByText("Ben Otieno has been suspended.")).toBeInTheDocument();
    expect(posts).toEqual([{ id: "id-1", status: "suspended" }]);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(await within(rowFor("Ben Otieno")).findByText("Suspended")).toBeInTheDocument();
    expect(within(rowFor("Ben Otieno")).getByRole("button", { name: "Reactivate Ben Otieno" })).toBeInTheDocument();
  });

  it("deletes and then restores", async () => {
    const posts = serveChanges([person(1, { full_name: "Ben Otieno" })]);
    renderApp("/admin/users", { store: admin() });
    await user.click(await screen.findByRole("button", { name: "Delete Ben Otieno" }));
    await user.click(screen.getByRole("button", { name: "Delete account" }));
    expect(await screen.findByText("Ben Otieno has been deleted.")).toBeInTheDocument();

    await user.click(await screen.findByRole("button", { name: "Restore Ben Otieno" }));
    await user.click(screen.getByRole("button", { name: "Restore account" }));
    expect(await screen.findByText("Ben Otieno has been restored.")).toBeInTheDocument();
    expect(posts.map((post) => post.status)).toEqual(["deleted", "active"]);
  });

  it("keeps the dialog open and shows the server's refusal", async () => {
    serveChanges([person(1, { full_name: "Ben Otieno" })], {
      statusAnswer: () =>
        HttpResponse.json(
          { detail: "Only the super admin can manage admin accounts.", code: "not_allowed" },
          { status: 403 },
        ),
    });
    renderApp("/admin/users", { store: admin() });
    await user.click(await screen.findByRole("button", { name: "Suspend Ben Otieno" }));
    await user.click(screen.getByRole("button", { name: "Suspend account" }));
    const dialog = screen.getByRole("dialog");
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(/only the super admin/i);
    expect(screen.queryByText(/has been suspended/)).not.toBeInTheDocument();
  });

  it("closes with Escape and gives focus back to the button that opened it", async () => {
    serveChanges([person(1, { full_name: "Ben Otieno" })]);
    renderApp("/admin/users", { store: admin() });
    const trigger = await screen.findByRole("button", { name: "Suspend Ben Otieno" });
    await user.click(trigger);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it("keeps Tab inside the dialog", async () => {
    serveChanges([person(1, { full_name: "Ben Otieno" })]);
    renderApp("/admin/users", { store: admin() });
    await user.click(await screen.findByRole("button", { name: "Suspend Ben Otieno" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.tab();
    expect(within(dialog).getByRole("button", { name: "Suspend account" })).toHaveFocus();
    await user.tab();
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.tab({ shift: true });
    expect(within(dialog).getByRole("button", { name: "Suspend account" })).toHaveFocus();
  });

  it("can dismiss the confirmation message", async () => {
    serveChanges([person(1, { full_name: "Ben Otieno" })]);
    renderApp("/admin/users", { store: admin() });
    await user.click(await screen.findByRole("button", { name: "Suspend Ben Otieno" }));
    await user.click(screen.getByRole("button", { name: "Suspend account" }));
    await screen.findByText("Ben Otieno has been suspended.");
    await user.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText("Ben Otieno has been suspended.")).not.toBeInTheDocument();
  });
});