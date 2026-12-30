import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { server } from "../../../tests/server";
import { API, renderApp } from "../../../tests/utils";

const user = userEvent.setup();
const URL = `${API}/auth/password-reset/confirm/`;

async function fill(password = "Sunshine2026", confirm = password) {
  if (password) await user.type(screen.getByLabelText("New password"), password);
  if (confirm) await user.type(screen.getByLabelText("Confirm new password"), confirm);
  await user.click(screen.getByRole("button", { name: "Change password" }));
}

describe("ResetPasswordPage", () => {
  it("explains a link without a code", () => {
    renderApp("/reset-password");
    expect(screen.getByRole("heading", { name: "This link is incomplete" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ask for a new link" })).toHaveAttribute("href", "/forgot-password");
  });

  it("checks the new password before sending anything", async () => {
    let requests = 0;
    server.use(http.post(URL, () => (requests += 1, HttpResponse.json({}))));
    renderApp("/reset-password?token=abc");
    await fill("short", "different");
    expect(screen.getByLabelText("New password")).toHaveAccessibleDescription(/does not meet/i);
    expect(screen.getByLabelText("New password")).toHaveFocus();
    expect(requests).toBe(0);
  });

  it("asks for the confirmation to match", async () => {
    renderApp("/reset-password?token=abc");
    await fill("Sunshine2026", "Sunshine2027");
    expect(screen.getByLabelText("Confirm new password")).toHaveAccessibleDescription(/do not match/i);
  });

  it("sends the token and goes to sign in with the server's message", async () => {
    let body;
    server.use(
      http.post(URL, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: "Your password has been changed. You can now sign in." });
      }),
    );
    renderApp("/reset-password?token=abc");
    await fill();
    expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Your password has been changed. You can now sign in.");
    expect(body).toEqual({ token: "abc", password: "Sunshine2026", password_confirm: "Sunshine2026" });
  });

  it("shows the server's password complaints under the field", async () => {
    server.use(
      http.post(URL, () =>
        HttpResponse.json({ password: ["This password is too common."] }, { status: 400 }),
      ),
    );
    renderApp("/reset-password?token=abc");
    await fill("Password123");
    expect(screen.getByLabelText("New password")).toHaveAccessibleDescription(/too common/i);
    await waitFor(() => expect(screen.getByLabelText("New password")).toHaveFocus());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("offers a new link when the link is old or already used", async () => {
    server.use(
      http.post(URL, () =>
        HttpResponse.json(
          { detail: "This link is invalid, expired or already used. Please ask for a new one.", code: "invalid_token" },
          { status: 400 },
        ),
      ),
    );
    renderApp("/reset-password?token=abc");
    await fill();
    expect(await screen.findByRole("heading", { name: "This link has expired" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/expired or already used/i);
    expect(screen.getByRole("link", { name: "Ask for a new link" })).toBeInTheDocument();
  });

  it("keeps what was typed when the network fails", async () => {
    server.use(http.post(URL, () => HttpResponse.error()));
    renderApp("/reset-password?token=abc");
    await fill();
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    expect(screen.getByLabelText("New password")).toHaveValue("Sunshine2026");
  });
});