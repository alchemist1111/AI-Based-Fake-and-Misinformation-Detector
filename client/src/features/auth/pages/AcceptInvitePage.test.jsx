import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { server } from "../../../tests/server";
import { API, renderApp } from "../../../tests/utils";

const user = userEvent.setup();
const URL = `${API}/auth/admin/accept-invite/`;

async function fill(password = "Sunshine2026", confirm = password) {
  if (password) await user.type(screen.getByLabelText("Password"), password);
  if (confirm) await user.type(screen.getByLabelText("Confirm password"), confirm);
  await user.click(screen.getByRole("button", { name: "Create my account" }));
}

describe("AcceptInvitePage", () => {
  it("explains a link without a code", () => {
    renderApp("/accept-invite");
    expect(screen.getByRole("heading", { name: "This link is incomplete" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/ask the super admin/i);
  });

  it("checks the password before sending anything", async () => {
    let requests = 0;
    server.use(http.post(URL, () => (requests += 1, HttpResponse.json({}))));
    renderApp("/accept-invite?token=abc");
    await fill("short", "other");
    expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(/does not meet/i);
    expect(screen.getByLabelText("Password")).toHaveFocus();
    expect(requests).toBe(0);
  });

  it("asks for the confirmation to match", async () => {
    renderApp("/accept-invite?token=abc");
    await fill("Sunshine2026", "Sunshine2027");
    expect(screen.getByLabelText("Confirm password")).toHaveAccessibleDescription(/do not match/i);
  });

  it("sends the token and password, then goes to sign in with the server's message", async () => {
    let body;
    server.use(
      http.post(URL, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: "Your account is ready. You can now sign in." });
      }),
    );
    renderApp("/accept-invite?token=abc");
    await fill();
    expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Your account is ready. You can now sign in.");
    expect(body).toEqual({ token: "abc", password: "Sunshine2026", password_confirm: "Sunshine2026" });
  });

  it("shows the server's password complaints under the field", async () => {
    server.use(
      http.post(URL, () => HttpResponse.json({ password: ["This password is too common."] }, { status: 400 })),
    );
    renderApp("/accept-invite?token=abc");
    await fill("Password123");
    expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(/too common/i);
    await waitFor(() => expect(screen.getByLabelText("Password")).toHaveFocus());
  });

  it("explains an old or already used invitation", async () => {
    server.use(
      http.post(URL, () =>
        HttpResponse.json(
          {
            detail: "This invitation is invalid, expired or already used. Ask the super admin to send a new one.",
            code: "invalid_token",
          },
          { status: 400 },
        ),
      ),
    );
    renderApp("/accept-invite?token=abc");
    await fill();
    expect(await screen.findByRole("heading", { name: "This invitation has expired" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/ask the super admin to send a new one/i);
  });

  it("keeps what was typed when the network fails", async () => {
    server.use(http.post(URL, () => HttpResponse.error()));
    renderApp("/accept-invite?token=abc");
    await fill();
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    expect(screen.getByLabelText("Password")).toHaveValue("Sunshine2026");
  });
});