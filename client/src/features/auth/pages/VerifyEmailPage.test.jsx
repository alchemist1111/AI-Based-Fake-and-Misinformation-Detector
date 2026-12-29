import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { StrictMode } from "react";
import { describe, expect, it } from "vitest";
import { server } from "../../../tests/server";
import { API, renderApp } from "../../../tests/utils";

const user = userEvent.setup();
const VERIFY = `${API}/auth/verify-email/`;

describe("VerifyEmailPage", () => {
  it("verifies the email from the link and offers to sign in", async () => {
    let body;
    server.use(
      http.post(VERIFY, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: "Your email address is verified. You can now sign in." });
      }),
    );
    renderApp("/verify-email?token=abc123");
    expect(screen.getByRole("status")).toHaveTextContent(/verifying/i);
    expect(await screen.findByRole("heading", { name: "Email verified" })).toBeInTheDocument();
    expect(body).toEqual({ token: "abc123" });
    expect(screen.getByRole("link", { name: "Continue to sign in" })).toHaveAttribute("href", "/login");
  });

  it("uses the link only once, even when React runs effects twice", async () => {
    let requests = 0;
    server.use(
      http.post(VERIFY, () => {
        requests += 1;
        return requests === 1
          ? HttpResponse.json({ message: "ok" })
          : HttpResponse.json({ detail: "used", code: "invalid_token" }, { status: 400 });
      }),
    );
    renderApp("/verify-email?token=abc123", { wrapper: StrictMode });
    expect(await screen.findByRole("heading", { name: "Email verified" })).toBeInTheDocument();
    expect(requests).toBe(1);
  });

  it("offers a new link when this one is expired or used", async () => {
    server.use(
      http.post(VERIFY, () =>
        HttpResponse.json(
          { detail: "This link is invalid, expired or already used. You can ask for a new one.", code: "invalid_token" },
          { status: 400 },
        ),
      ),
      http.post(`${API}/auth/resend-verification/`, () =>
        HttpResponse.json({ message: "If this address has an unverified account, we have sent a new link." }, { status: 202 }),
      ),
    );
    renderApp("/verify-email?token=old");
    expect(await screen.findByRole("heading", { name: "This link has expired" })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/invalid, expired or already used/i);

    await user.type(screen.getByLabelText("Email address"), "jane@example.com");
    await user.click(screen.getByRole("button", { name: "Send the email again" }));
    expect(await screen.findByText(/we have sent a new link/i)).toBeInTheDocument();
  });

  it("explains a link with no code and lets the person ask for a new one", () => {
    renderApp("/verify-email");
    expect(screen.getByRole("heading", { name: "This link is incomplete" })).toBeInTheDocument();
    expect(screen.getByLabelText("Email address")).toBeInTheDocument();
  });

  it("lets the person try again after a network problem", async () => {
    let calls = 0;
    server.use(
      http.post(VERIFY, () => {
        calls += 1;
        return calls === 1 ? HttpResponse.error() : HttpResponse.json({ message: "ok" });
      }),
    );
    renderApp("/verify-email?token=abc123");
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "Email verified" })).toBeInTheDocument();
  });
});