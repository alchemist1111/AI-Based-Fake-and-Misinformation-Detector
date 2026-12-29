import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { server } from "../../../tests/server";
import { API, renderApp } from "../../../tests/utils";

const user = userEvent.setup();
const LOGIN = `${API}/auth/login/`;
const account = { id: "1", email: "jane@example.com", full_name: "Jane Doe", role: "user" };

async function signIn(email = "jane@example.com", password = "Sunshine2026") {
  if (email) await user.type(screen.getByLabelText("Email address"), email);
  if (password) await user.type(screen.getByLabelText("Password"), password);
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

const fail = (status, detail, code) =>
  http.post(LOGIN, () => HttpResponse.json({ detail, code }, { status }));

describe("LoginPage", () => {
  it("shows the form with the right autocomplete hints and links", () => {
    renderApp("/login");
    expect(screen.getByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByLabelText("Email address")).toHaveAttribute("autocomplete", "username");
    expect(screen.getByLabelText("Password")).toHaveAttribute("autocomplete", "current-password");
    expect(screen.getByRole("link", { name: "Forgot your password?" })).toHaveAttribute(
      "href",
      "/forgot-password",
    );
    expect(screen.getByRole("link", { name: "Create an account" })).toHaveAttribute("href", "/register");
  });

  it("asks for both fields without sending anything", async () => {
    let requests = 0;
    server.use(http.post(LOGIN, () => (requests += 1, HttpResponse.json({}))));
    renderApp("/login");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(/enter your email/i);
    expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(/enter your password/i);
    expect(screen.getByLabelText("Email address")).toHaveFocus();
    expect(requests).toBe(0);
  });

  it("does not hold a sign-in password to the sign-up rules", async () => {
    let body;
    server.use(
      http.post(LOGIN, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ access: "tok", user: account });
      }),
    );
    renderApp("/login");
    await signIn("jane@example.com", "x"); // a one-letter password is still sent to the server
    await screen.findByText(/signed in as/i);
    expect(body).toEqual({ email: "jane@example.com", password: "x" });
  });

  it("signs in, starts the session and goes to the start page", async () => {
    server.use(http.post(LOGIN, () => HttpResponse.json({ access: "tok", user: account })));
    const { store } = renderApp("/login");
    await signIn();
    expect(await screen.findByText("Signed in as jane@example.com")).toBeInTheDocument();
    expect(store.getState().auth).toMatchObject({ status: "authenticated", accessToken: "tok" });
  });

  it("goes back to the page the person was trying to reach", async () => {
    server.use(http.post(LOGIN, () => HttpResponse.json({ access: "tok", user: account })));
    renderApp({ pathname: "/login", state: { from: { pathname: "/terms" } } });
    await signIn();
    expect(await screen.findByRole("heading", { name: "Terms of use" })).toBeInTheDocument();
  });

  it("shows a wrong email or password, clears the password and returns to its field", async () => {
    server.use(fail(401, "The email or password is incorrect.", "invalid_credentials"));
    const { store } = renderApp("/login");
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent("The email or password is incorrect.");
    expect(screen.getByLabelText("Email address")).toHaveValue("jane@example.com");
    expect(screen.getByLabelText("Password")).toHaveValue("");
    expect(screen.getByLabelText("Password")).toHaveFocus();
    expect(store.getState().auth.accessToken).toBeNull();
  });

  it("shows that the account is locked", async () => {
    server.use(fail(429, "Too many failed attempts. Please try again in 15 minutes.", "account_locked"));
    renderApp("/login");
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent(/try again in 15 minutes/i);
  });

  it("explains a deactivated account", async () => {
    server.use(fail(403, "This account has been deactivated. Please contact the administrator.", "account_deactivated"));
    renderApp("/login");
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent(/deactivated/i);
    expect(screen.queryByRole("button", { name: /send the email again/i })).not.toBeInTheDocument();
  });

  it("offers a new verification email when the address is not verified", async () => {
    let resent;
    server.use(
      fail(403, "Please verify your email address first. You can ask for a new verification email.", "email_not_verified"),
      http.post(`${API}/auth/resend-verification/`, async ({ request }) => {
        resent = await request.json();
        return HttpResponse.json({ message: "If this address has an unverified account, we have sent a new link." }, { status: 202 });
      }),
    );
    renderApp("/login");
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent(/verify your email address/i);
    await user.click(screen.getByRole("button", { name: "Send the email again" }));
    expect(await screen.findByText(/we have sent a new link/i)).toBeInTheDocument();
    expect(resent).toEqual({ email: "jane@example.com" });
  });

  it("explains a rate limit", async () => {
    server.use(
      http.post(LOGIN, () =>
        HttpResponse.json({ detail: "Request was throttled. Expected available in 30 seconds." }, { status: 429 }),
      ),
    );
    renderApp("/login");
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent(/too many attempts/i);
  });

  it("shows a network problem and keeps what was typed", async () => {
    server.use(http.post(LOGIN, () => HttpResponse.error()));
    renderApp("/login");
    await signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    expect(screen.getByLabelText("Email address")).toHaveValue("jane@example.com");
    expect(screen.getByLabelText("Password")).toHaveValue("Sunshine2026");
  });

  it("cannot be sent twice while it is working", async () => {
    let requests = 0;
    server.use(
      http.post(LOGIN, async () => {
        requests += 1;
        await new Promise((resolve) => setTimeout(resolve, 50));
        return HttpResponse.json({ access: "tok", user: account });
      }),
    );
    renderApp("/login");
    await signIn();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeDisabled();
    await screen.findByText(/signed in as/i);
    expect(requests).toBe(1);
  });

  it("shows a note passed from another page", () => {
    renderApp({
      pathname: "/login",
      state: { notice: { variant: "success", message: "You have been signed out." } },
    });
    expect(screen.getByRole("status")).toHaveTextContent("You have been signed out.");
  });
});