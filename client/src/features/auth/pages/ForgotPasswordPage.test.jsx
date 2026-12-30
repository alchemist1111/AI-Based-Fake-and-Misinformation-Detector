import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { server } from "../../../tests/server";
import { API, renderApp } from "../../../tests/utils";

const user = userEvent.setup();
const URL = `${API}/auth/password-reset/request/`;
const MESSAGE = "If an account exists for this address, we have sent an email.";

describe("ForgotPasswordPage", () => {
  it("is reachable from the sign-in page", async () => {
    renderApp("/login");
    await user.click(screen.getByRole("link", { name: "Forgot your password?" }));
    expect(screen.getByRole("heading", { level: 1, name: "Forgot your password?" })).toBeInTheDocument();
  });

  it("checks the address before sending anything", async () => {
    let requests = 0;
    server.use(http.post(URL, () => (requests += 1, HttpResponse.json({}, { status: 202 }))));
    renderApp("/forgot-password");
    await user.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(/enter your email/i);
    expect(screen.getByLabelText("Email address")).toHaveFocus();
    await user.type(screen.getByLabelText("Email address"), "not-an-email");
    await user.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(/valid email/i);
    expect(requests).toBe(0);
  });

  it("shows the server's answer and makes the person wait before sending again", async () => {
    let body;
    server.use(
      http.post(URL, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: MESSAGE }, { status: 202 });
      }),
    );
    renderApp("/forgot-password");
    await user.type(screen.getByLabelText("Email address"), " jane@example.com ");
    await user.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(await screen.findByRole("status")).toHaveTextContent(MESSAGE);
    expect(body).toEqual({ email: "jane@example.com" });
    expect(screen.getByRole("button", { name: /you can send it again in/i })).toBeDisabled();
  });

  it("explains a rate limit and waits the time the server asks for", async () => {
    server.use(
      http.post(URL, () =>
        HttpResponse.json({ detail: "Request was throttled. Expected available in 120 seconds." }, { status: 429 }),
      ),
    );
    renderApp("/forgot-password");
    await user.type(screen.getByLabelText("Email address"), "jane@example.com");
    await user.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(await screen.findByRole("status")).toHaveTextContent(/too many times.*2 minutes/i);
    expect(screen.getByRole("button", { name: /you can send it again in/i })).toBeDisabled();
  });

  it("shows a network problem and keeps the address", async () => {
    server.use(http.post(URL, () => HttpResponse.error()));
    renderApp("/forgot-password");
    await user.type(screen.getByLabelText("Email address"), "jane@example.com");
    await user.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    expect(screen.getByLabelText("Email address")).toHaveValue("jane@example.com");
  });
});