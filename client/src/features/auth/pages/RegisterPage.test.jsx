import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { server } from "../../../tests/server";
import { API, renderApp } from "../../../tests/utils";

const user = userEvent.setup();

async function fillForm(overrides = {}) {
  const values = {
    name: "Jane Doe",
    email: "jane@example.com",
    password: "Sunshine2026",
    confirm: "Sunshine2026",
    terms: true,
    ...overrides,
  };
  if (values.name) await user.type(screen.getByLabelText("Full name"), values.name);
  if (values.email) await user.type(screen.getByLabelText("Email address"), values.email);
  if (values.password) await user.type(screen.getByLabelText("Password"), values.password);
  if (values.confirm) await user.type(screen.getByLabelText("Confirm password"), values.confirm);
  if (values.terms) await user.click(screen.getByRole("checkbox"));
}

const submit = () => user.click(screen.getByRole("button", { name: "Create account" }));

describe("RegisterPage", () => {
  it("shows the form", () => {
    renderApp("/register");
    expect(screen.getByRole("heading", { name: "Create your account" })).toBeInTheDocument();
    expect(screen.getByLabelText("Full name")).toHaveAttribute("autocomplete", "name");
    expect(screen.getByLabelText("Email address")).toHaveAttribute("autocomplete", "email");
    expect(screen.getByLabelText("Password")).toHaveAttribute("autocomplete", "new-password");
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login");
  });

  it("ticks the password rules as the person types", async () => {
    renderApp("/register");
    await user.type(screen.getByLabelText("Password"), "Sunshine2026");
    const items = screen.getAllByRole("listitem");
    expect(items.every((item) => item.textContent.startsWith("✓"))).toBe(true);
  });

  it("sends nothing and explains each problem when the form is wrong", async () => {
    let requests = 0;
    server.use(http.post(`${API}/auth/register/`, () => (requests += 1, HttpResponse.json({}))));
    renderApp("/register");
    await submit();
    expect(screen.getByLabelText("Full name")).toHaveAccessibleDescription(/at least 2 characters/i);
    expect(screen.getByLabelText("Email address")).toHaveAccessibleDescription(/enter your email/i);
    expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(/choose a password/i);
    expect(screen.getByRole("checkbox")).toHaveAccessibleDescription(/must accept/i);
    expect(screen.getByLabelText("Full name")).toHaveFocus(); // the first problem
    expect(requests).toBe(0);
  });

  it("clears a field's error when the person edits it", async () => {
    renderApp("/register");
    await submit();
    await user.type(screen.getByLabelText("Full name"), "Jane");
    expect(screen.getByLabelText("Full name")).not.toHaveAttribute("aria-invalid");
  });

  it("does not accept different passwords", async () => {
    renderApp("/register");
    await fillForm({ confirm: "Different2026" });
    await submit();
    expect(screen.getByLabelText("Confirm password")).toHaveAccessibleDescription(/do not match/i);
  });

  it("creates the account and goes to the check-your-email page", async () => {
    let body;
    server.use(
      http.post(`${API}/auth/register/`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: "Account created.", user: {} }, { status: 201 });
      }),
    );
    renderApp("/register");
    await fillForm({ name: "  Jane  Doe ", email: " jane@example.com " });
    await submit();

    expect(await screen.findByRole("heading", { name: "Check your email" })).toBeInTheDocument();
    expect(screen.getByText("jane@example.com")).toBeInTheDocument();
    expect(body).toEqual({
      full_name: "Jane  Doe", // trimmed; the server tidies the inner spaces
      email: "jane@example.com",
      password: "Sunshine2026",
      password_confirm: "Sunshine2026",
      accept_terms: true,
    });
  });

  it("shows the server's field errors, with a sign-in link for a used email", async () => {
    server.use(
      http.post(`${API}/auth/register/`, () =>
        HttpResponse.json(
          {
            email: ["An account with this email already exists."],
            password: ["This password is too common."],
          },
          { status: 400 },
        ),
      ),
    );
    renderApp("/register");
    await fillForm();
    await submit();

    const email = screen.getByLabelText("Email address");
    await waitFor(() => expect(email).toHaveAttribute("aria-invalid", "true"));
    expect(email).toHaveAccessibleDescription(/already exists.*sign in instead/i);
    expect(screen.getByRole("link", { name: "Sign in instead" })).toHaveAttribute("href", "/login");
    expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(/too common/i);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument(); // field errors need no banner
    expect(email).toHaveFocus();
  });

  it("shows a banner when the server cannot be reached", async () => {
    server.use(http.post(`${API}/auth/register/`, () => HttpResponse.error()));
    renderApp("/register");
    await fillForm();
    await submit();
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
    expect(screen.getByLabelText("Full name")).toHaveValue("Jane Doe"); // nothing typed is lost
  });

  it("explains a rate limit", async () => {
    server.use(
      http.post(`${API}/auth/register/`, () =>
        HttpResponse.json({ detail: "Request was throttled. Expected available in 100 seconds." }, { status: 429 }),
      ),
    );
    renderApp("/register");
    await fillForm();
    await submit();
    expect(await screen.findByRole("alert")).toHaveTextContent(/too many attempts/i);
  });

  it("cannot be sent twice while it is working", async () => {
    let requests = 0;
    server.use(
      http.post(`${API}/auth/register/`, async () => {
        requests += 1;
        await new Promise((resolve) => setTimeout(resolve, 50));
        return HttpResponse.json({ message: "ok", user: {} }, { status: 201 });
      }),
    );
    renderApp("/register");
    await fillForm();
    await submit();
    expect(screen.getByRole("button", { name: "Create account" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Create account" }));
    await screen.findByRole("heading", { name: "Check your email" });
    expect(requests).toBe(1);
  });

  it("links to the terms and privacy pages", () => {
    renderApp("/register");
    expect(screen.getByRole("link", { name: "terms of use" })).toHaveAttribute("href", "/terms");
    expect(screen.getByRole("link", { name: "privacy notice" })).toHaveAttribute("href", "/privacy");
  });
});