import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { server } from "../../tests/server";
import { API, renderApp, signedInStore } from "../../tests/utils";

const user = userEvent.setup();
const URL = `${API}/auth/admin/invite/`;
const boss = () => signedInStore({ role: "super_admin", full_name: "Boss Person" });

async function fill(name = "Ada Admin", email = "ada@example.com") {
  if (name) await user.type(screen.getByLabelText("Full name"), name);
  if (email) await user.type(screen.getByLabelText("Email address"), email);
  await user.click(screen.getByRole("button", { name: "Send invitation" }));
}

describe("InviteAdminPage", () => {
  it("asks for both fields before sending", async () => {
    let requests = 0;
    server.use(http.post(URL, () => (requests += 1, HttpResponse.json({}))));
    renderApp("/admin/invite", { store: boss() });
    await user.click(screen.getByRole("button", { name: "Send invitation" }));
    expect(screen.getByLabelText("Full name")).toHaveAccessibleDescription(/at least 2 characters/i);
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(/enter the email/i);
    expect(screen.getByLabelText("Full name")).toHaveFocus();
    expect(requests).toBe(0);
  });

  it("refuses an invalid email without sending", async () => {
    renderApp("/admin/invite", { store: boss() });
    await fill("Ada Admin", "not-an-email");
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(/valid email/i);
  });

  it("sends the invitation, shows the server's message and clears the form", async () => {
    let body;
    server.use(
      http.post(URL, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json(
          { message: "An invitation has been sent to ada@example.com.", user: {} },
          { status: 201 },
        );
      }),
    );
    renderApp("/admin/invite", { store: boss() });
    await fill(" Ada Admin ", " ada@example.com ");
    expect(await screen.findByRole("status")).toHaveTextContent("An invitation has been sent to ada@example.com.");
    expect(body).toEqual({ full_name: "Ada Admin", email: "ada@example.com" });
    expect(screen.getByLabelText("Full name")).toHaveValue("");
    expect(screen.getByLabelText("Email address")).toHaveValue("");
  });

  it("says when an account with that email already exists", async () => {
    server.use(
      http.post(URL, () =>
        HttpResponse.json(
          { detail: "An account with this email already exists.", code: "account_exists" },
          { status: 400 },
        ),
      ),
    );
    renderApp("/admin/invite", { store: boss() });
    await fill();
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(/already exists/i);
    await waitFor(() => expect(screen.getByLabelText("Email address")).toHaveFocus());
    expect(screen.getByLabelText("Full name")).toHaveValue("Ada Admin");
  });

  it("shows the server's complaint about a field", async () => {
    server.use(http.post(URL, () => HttpResponse.json({ full_name: ["Enter a valid name."] }, { status: 400 })));
    renderApp("/admin/invite", { store: boss() });
    await fill();
    expect(screen.getByLabelText("Full name")).toHaveAccessibleDescription(/enter a valid name/i);
  });

  it("shows a rate limit", async () => {
    server.use(
      http.post(URL, () =>
        HttpResponse.json({ detail: "Request was throttled. Expected available in 30 seconds." }, { status: 429 }),
      ),
    );
    renderApp("/admin/invite", { store: boss() });
    await fill();
    expect(await screen.findByRole("alert")).toHaveTextContent(/too many attempts/i);
  });

  it("is filled in when it comes from 'Resend invitation'", () => {
    renderApp(
      { pathname: "/admin/invite", state: { email: "ada@example.com", full_name: "Ada Admin" } },
      { store: boss() },
    );
    expect(screen.getByLabelText("Full name")).toHaveValue("Ada Admin");
    expect(screen.getByLabelText("Email address")).toHaveValue("ada@example.com");
  });
});