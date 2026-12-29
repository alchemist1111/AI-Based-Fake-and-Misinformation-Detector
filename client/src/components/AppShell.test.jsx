import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { sessionStarted } from "../features/auth/authSlice";
import { makeStore } from "../store";
import { server } from "../tests/server";
import { API, renderApp } from "../tests/utils";

const user = userEvent.setup();
const account = (extra = {}) => ({
  id: "1",
  email: "jane@example.com",
  full_name: "Jane Doe",
  role: "user",
  is_email_verified: true,
  profile: { picture_url: "" },
  ...extra,
});

function open(extra) {
  const store = makeStore();
  store.dispatch(sessionStarted({ access: "tok", user: account(extra) }));
  return renderApp("/", { store });
}

describe("AppShell", () => {
  it("shows initials when there is no picture", () => {
    open();
    expect(screen.getByRole("button", { name: /jane doe/i })).toHaveTextContent("JD");
  });

  it("shows the picture when there is one", () => {
    const { container } = open({ profile: { picture_url: "https://example.com/jane.png" } });
    expect(container.querySelector("img")).toHaveAttribute("src", "https://example.com/jane.png");
  });

  it("falls back to initials when the picture cannot load", () => {
    const { container } = open({ profile: { picture_url: "https://example.com/broken.png" } });
    const picture = container.querySelector("img");
    picture.dispatchEvent(new Event("error"));
    return screen.findByText("JD").then(() => expect(container.querySelector("img")).toBeNull());
  });

  it("opens the menu with name, email and role, and closes it with Escape", async () => {
    open({ role: "admin" });
    const button = screen.getByRole("button", { name: /jane doe/i });
    expect(button).toHaveAttribute("aria-expanded", "false");
    await user.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("jane@example.com")).toBeInTheDocument();
    expect(screen.getByText("Administrator")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();
  });

  it("closes the menu when the person clicks elsewhere", async () => {
    open();
    await user.click(screen.getByRole("button", { name: /jane doe/i }));
    await user.click(screen.getByRole("heading", { name: "Welcome, Jane" }));
    expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();
  });

  it("shows no banner for a verified address", () => {
    open();
    expect(screen.queryByText(/verify your email address/i)).not.toBeInTheDocument();
  });

  it("asks an unverified person to verify, with a way to resend", async () => {
    let body;
    server.use(
      http.post(`${API}/auth/resend-verification/`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: "A new link is on its way." }, { status: 202 });
      }),
    );
    open({ is_email_verified: false });
    expect(screen.getByText("Please verify your email address")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Send the email again" }));
    expect(await screen.findByText("A new link is on its way.")).toBeInTheDocument();
    expect(body).toEqual({ email: "jane@example.com" });
  });

  it("reads the account again when the person returns to the tab", async () => {
    server.use(
      http.get(`${API}/auth/me/`, () => HttpResponse.json(account({ full_name: "Jane Q Doe", role: "admin" }))),
    );
    const { store } = open();
    window.dispatchEvent(new Event("focus"));
    await screen.findByRole("heading", { name: "Welcome, Jane" });
    await vi.waitFor(() => expect(store.getState().auth.user).toMatchObject({ full_name: "Jane Q Doe", role: "admin" }));
  });
});