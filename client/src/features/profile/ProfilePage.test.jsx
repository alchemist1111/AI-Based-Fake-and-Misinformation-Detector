import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { makeStore } from "../../store";
import { server } from "../../tests/server";
import { API, renderApp } from "../../tests/utils";
import { sessionStarted } from "../auth/authSlice";

const user = userEvent.setup();
const account = (extra = {}) => ({
  id: "1",
  email: "jane@example.com",
  full_name: "Jane Doe",
  role: "user",
  is_email_verified: true,
  has_password: true,
  profile: { picture_url: "" },
  ...extra,
});

function open(extra) {
  const store = makeStore();
  store.dispatch(sessionStarted({ access: "tok", user: account(extra) }));
  return renderApp("/profile", { store });
}

describe("ProfilePage: details", () => {
  it("is reached from the account menu", async () => {
    const store = makeStore();
    store.dispatch(sessionStarted({ access: "tok", user: account() }));
    renderApp("/", { store });
    await user.click(screen.getByRole("button", { name: /jane doe/i }));
    await user.click(screen.getByRole("link", { name: "Your account" }));
    expect(screen.getByRole("heading", { name: "Your account" })).toBeInTheDocument();
  });

  it("shows the name, email and role, and keeps Save off until the name changes", async () => {
    open();
    expect(screen.getByLabelText("Full name")).toHaveValue("Jane Doe");
    expect(screen.getByText(/jane@example.com \(verified\)/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save name" })).toBeDisabled();
    await user.type(screen.getByLabelText("Full name"), " Q");
    expect(screen.getByRole("button", { name: "Save name" })).toBeEnabled();
  });

  it("saves the new name and updates the header", async () => {
    let body;
    server.use(
      http.patch(`${API}/auth/me/`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(account({ full_name: "Jane Q Doe" }));
      }),
    );
    const { store } = open();
    const field = screen.getByLabelText("Full name");
    await user.clear(field);
    await user.type(field, "Jane Q Doe");
    await user.click(screen.getByRole("button", { name: "Save name" }));
    expect(await screen.findByText("Your name has been saved.")).toBeInTheDocument();
    expect(body).toEqual({ full_name: "Jane Q Doe" });
    expect(store.getState().auth.user.full_name).toBe("Jane Q Doe");
    expect(screen.getByRole("button", { name: /jane q doe/i })).toBeInTheDocument();
  });

  it("refuses a bad name without sending it", async () => {
    let requests = 0;
    server.use(http.patch(`${API}/auth/me/`, () => (requests += 1, HttpResponse.json(account()))));
    open();
    const field = screen.getByLabelText("Full name");
    await user.clear(field);
    await user.type(field, "J");
    await user.click(screen.getByRole("button", { name: "Save name" }));
    expect(field).toHaveAccessibleDescription(/at least 2 characters/i);
    expect(requests).toBe(0);
  });

  it("shows what the server says about the name", async () => {
    server.use(
      http.patch(`${API}/auth/me/`, () =>
        HttpResponse.json({ full_name: ["Enter a valid name."] }, { status: 400 }),
      ),
    );
    open();
    await user.type(screen.getByLabelText("Full name"), "x");
    await user.click(screen.getByRole("button", { name: "Save name" }));
    expect(await screen.findByText("Enter a valid name.")).toBeInTheDocument();
  });
});

describe("ProfilePage: change password", () => {
  const CHANGE = `${API}/auth/password/change/`;

  async function fill({ current = "OldPass123", password = "NewPass2026", confirm = password } = {}) {
    if (current) await user.type(screen.getByLabelText("Current password"), current);
    if (password) await user.type(screen.getByLabelText("New password"), password);
    if (confirm) await user.type(screen.getByLabelText("Confirm new password"), confirm);
    await user.click(screen.getByRole("button", { name: "Change password" }));
  }

  it("tells Google-only people there is no password", () => {
    open({ has_password: false });
    expect(screen.getByText(/you sign in with google/i)).toBeInTheDocument();
    expect(screen.queryByLabelText("Current password")).not.toBeInTheDocument();
  });

  it("asks for every field before sending", async () => {
    let requests = 0;
    server.use(http.post(CHANGE, () => (requests += 1, HttpResponse.json({}))));
    open();
    await user.click(screen.getByRole("button", { name: "Change password" }));
    expect(screen.getByLabelText("Current password")).toHaveAccessibleDescription(/enter your current/i);
    expect(screen.getByLabelText("Current password")).toHaveFocus();
    expect(requests).toBe(0);
  });

  it("changes the password, keeps this device signed in on the new session, and clears the form", async () => {
    let body;
    server.use(
      http.post(CHANGE, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ access: "new-token", user: account(), message: "Your password has been changed." });
      }),
    );
    const { store } = open();
    await fill();
    expect(await screen.findByRole("status")).toHaveTextContent(/signed out on all your other devices/i);
    expect(body).toEqual({
      current_password: "OldPass123",
      new_password: "NewPass2026",
      new_password_confirm: "NewPass2026",
    });
    expect(store.getState().auth.accessToken).toBe("new-token");
    expect(screen.getByLabelText("Current password")).toHaveValue("");
    expect(screen.getByLabelText("New password")).toHaveValue("");
  });

  it("shows a wrong current password under its field and clears it", async () => {
    server.use(
      http.post(CHANGE, () =>
        HttpResponse.json({ current_password: ["The current password is incorrect."] }, { status: 400 }),
      ),
    );
    open();
    await fill();
    expect(screen.getByLabelText("Current password")).toHaveAccessibleDescription(/current password is incorrect/i);
    expect(screen.getByLabelText("Current password")).toHaveValue("");
    await waitFor(() => expect(screen.getByLabelText("Current password")).toHaveFocus());
    expect(screen.getByLabelText("New password")).toHaveValue("NewPass2026");
  });

  it("shows the server's complaint about the new password", async () => {
    server.use(
      http.post(CHANGE, () =>
        HttpResponse.json({ new_password: ["The new password must be different from the current one."] }, { status: 400 }),
      ),
    );
    open();
    await fill({ current: "SamePass123", password: "SamePass123" });
    expect(screen.getByLabelText("New password")).toHaveAccessibleDescription(/must be different/i);
  });

  it("shows a message when the account turns out to have no password", async () => {
    server.use(
      http.post(CHANGE, () =>
        HttpResponse.json(
          { detail: "This account signs in with Google and has no password.", code: "no_password_set" },
          { status: 400 },
        ),
      ),
    );
    open();
    await fill();
    expect(await screen.findByRole("alert")).toHaveTextContent(/signs in with google/i);
  });

  it("shows a rate limit", async () => {
    server.use(
      http.post(CHANGE, () =>
        HttpResponse.json({ detail: "Request was throttled. Expected available in 30 seconds." }, { status: 429 }),
      ),
    );
    open();
    await fill();
    expect(await screen.findByRole("alert")).toHaveTextContent(/too many attempts/i);
  });
});