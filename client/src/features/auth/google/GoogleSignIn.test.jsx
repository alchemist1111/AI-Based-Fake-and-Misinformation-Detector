import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { StrictMode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { server } from "../../../tests/server";
import { API, renderApp } from "../../../tests/utils";
import { loadGoogle } from "./loadGoogle";

const settings = vi.hoisted(() => ({ id: "test-client-id" }));
vi.mock("../../../config", () => ({
  API_BASE: "/api",
  get GOOGLE_CLIENT_ID() {
    return settings.id;
  },
}));

const user = userEvent.setup();
const NONCE = `${API}/auth/google/nonce/`;
const GOOGLE = `${API}/auth/google/`;
const account = {
  id: "1",
  email: "jane@example.com",
  full_name: "Jane Doe",
  role: "user",
  is_email_verified: true,
  has_password: false,
  profile: { picture_url: "https://example.com/jane.png" },
};

let gsi;
let nonceRequests;
let googleBodies;

function installGoogle() {
  gsi = {
    initialize: vi.fn((config) => {
      gsi.config = config;
    }),
    renderButton: vi.fn((element, options) => {
      element.innerHTML = `<button type="button">Google button ${options.text}</button>`;
    }),
  };
  window.google = { accounts: { id: gsi } };
}

function serverNonces() {
  nonceRequests = 0;
  server.use(
    http.post(NONCE, () => {
      nonceRequests += 1;
      return HttpResponse.json({ nonce: `nonce-${nonceRequests}` });
    }),
  );
}

function googleAnswers(...answers) {
  googleBodies = [];
  let call = 0;
  server.use(
    http.post(GOOGLE, async ({ request }) => {
      googleBodies.push(await request.json());
      const answer = answers[Math.min(call, answers.length - 1)];
      call += 1;
      return answer();
    }),
  );
}

const ok = () => HttpResponse.json({ access: "tok", user: account });
const failWith = (status, detail, code) => () => HttpResponse.json({ detail, code }, { status });
const termsNeeded = failWith(400, "Please accept the terms of use to create your account.", "terms_not_accepted");

// What Google does when the person picks an account
const pick = (credential = "google-token") => act(async () => gsi.config.callback({ credential }));

beforeEach(() => {
  settings.id = "test-client-id";
  installGoogle();
  serverNonces();
});
afterEach(() => {
  delete window.google;
  document.querySelectorAll('script[src*="gsi/client"]').forEach((node) => node.remove());
});

describe("GoogleSignIn: showing the button", () => {
  it("shows nothing at all when no Google client is configured", () => {
    settings.id = "";
    renderApp("/login");
    expect(screen.queryByText("or")).not.toBeInTheDocument();
    expect(nonceRequests).toBe(0);
    expect(gsi.initialize).not.toHaveBeenCalled();
  });

  it("asks for a nonce and gives it to Google with the client id", async () => {
    renderApp("/login");
    expect(await screen.findByRole("button", { name: /google button signin_with/i })).toBeInTheDocument();
    expect(gsi.initialize).toHaveBeenCalledTimes(1);
    expect(gsi.config).toMatchObject({ client_id: "test-client-id", nonce: "nonce-1" });
    expect(nonceRequests).toBe(1);
  });

  it("says 'sign up' on the register page", async () => {
    renderApp("/register");
    expect(await screen.findByRole("button", { name: /google button signup_with/i })).toBeInTheDocument();
  });

  it("asks for only one nonce even when React starts the page twice", async () => {
    renderApp("/login", { wrapper: StrictMode });
    await screen.findByRole("button", { name: /google button/i });
    expect(nonceRequests).toBe(1);
    expect(gsi.config.nonce).toBe("nonce-1");
  });

  it("says so when Google's script cannot be loaded, and leaves the form usable", async () => {
    delete window.google;
    renderApp("/login");
    await waitFor(() => expect(document.querySelector('script[src*="gsi/client"]')).not.toBeNull());
    act(() => document.querySelector('script[src*="gsi/client"]').dispatchEvent(new Event("error")));
    expect(await screen.findByText(/google sign-in is not available right now/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });

  it("says so when the server will not give a nonce", async () => {
    server.use(http.post(NONCE, () => HttpResponse.json({}, { status: 500 })));
    renderApp("/login");
    expect(await screen.findByText(/google sign-in is not available right now/i)).toBeInTheDocument();
  });
});

describe("GoogleSignIn: signing in", () => {
  it("sends Google's token, starts the session and opens the dashboard", async () => {
    googleAnswers(ok);
    const { store } = renderApp("/login");
    await screen.findByRole("button", { name: /google button/i });
    await pick("google-token");
    expect(await screen.findByRole("heading", { name: "Welcome, Jane" })).toBeInTheDocument();
    expect(googleBodies).toEqual([{ credential: "google-token", accept_terms: false }]);
    expect(store.getState().auth).toMatchObject({ status: "authenticated", accessToken: "tok" });
  });

  it("goes back to the page the person was trying to reach", async () => {
    googleAnswers(ok);
    renderApp({ pathname: "/login", state: { from: { pathname: "/profile" } } });
    await screen.findByRole("button", { name: /google button/i });
    await pick();
    expect(await screen.findByRole("heading", { name: "Your account" })).toBeInTheDocument();
  });

  it.each([
    ["google_sign_in_failed", 401, "We could not verify your Google sign-in. Please try again."],
    ["google_email_not_verified", 403, "Your Google email address is not verified."],
    ["google_account_mismatch", 403, "This email is linked to a different Google account."],
    ["invite_pending", 403, "This account is an invitation that has not been accepted yet."],
    ["account_deactivated", 403, "This account has been deactivated. Please contact the administrator."],
  ])("shows the server's message for %s and prepares a fresh nonce", async (code, status, message) => {
    googleAnswers(failWith(status, message, code));
    const { store } = renderApp("/login");
    await screen.findByRole("button", { name: /google button/i });
    await pick();
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    await waitFor(() => expect(gsi.initialize).toHaveBeenCalledTimes(2));
    expect(gsi.config.nonce).toBe("nonce-2");
    expect(nonceRequests).toBe(2);
    expect(store.getState().auth.accessToken).toBeNull();
  });

  it("shows a general message when Google or our server is unavailable", async () => {
    googleAnswers(failWith(503, "Google sign-in is unavailable. Please try again later.", "google_unavailable"));
    renderApp("/login");
    await screen.findByRole("button", { name: /google button/i });
    await pick();
    expect(await screen.findByRole("alert")).toHaveTextContent(/something went wrong on our side/i);
    await waitFor(() => expect(gsi.initialize).toHaveBeenCalledTimes(2));
  });

  it("works again after a failure, with the new nonce", async () => {
    googleAnswers(failWith(401, "We could not verify your Google sign-in. Please try again.", "google_sign_in_failed"), ok);
    renderApp("/login");
    await screen.findByRole("button", { name: /google button/i });
    await pick("first");
    await screen.findByRole("alert");
    await waitFor(() => expect(gsi.initialize).toHaveBeenCalledTimes(2));
    await pick("second");
    expect(await screen.findByRole("heading", { name: "Welcome, Jane" })).toBeInTheDocument();
    expect(googleBodies.map((body) => body.credential)).toEqual(["first", "second"]);
  });

  it("shows a network problem", async () => {
    server.use(http.post(GOOGLE, () => HttpResponse.error()));
    renderApp("/login");
    await screen.findByRole("button", { name: /google button/i });
    await pick();
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot reach the server/i);
  });
});

describe("GoogleSignIn: a new account must accept the terms", () => {
  it("asks for the terms, then sends the same token again with accept_terms", async () => {
    googleAnswers(termsNeeded, ok);
    renderApp("/login");
    await screen.findByRole("button", { name: /google button/i });
    await pick("new-person-token");

    const box = await screen.findByRole("checkbox", { name: /i accept the terms of use/i });
    expect(box).toHaveFocus();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /google button/i })).toBeNull(); // hidden while the terms are asked

    await user.click(screen.getByRole("button", { name: "Create account with Google" }));
    expect(box).toHaveAccessibleDescription(/must accept the terms/i);
    expect(googleBodies).toHaveLength(1); // nothing was sent without the checkbox

    await user.click(box);
    await user.click(screen.getByRole("button", { name: "Create account with Google" }));
    expect(await screen.findByRole("heading", { name: "Welcome, Jane" })).toBeInTheDocument();
    expect(googleBodies).toEqual([
      { credential: "new-person-token", accept_terms: false },
      { credential: "new-person-token", accept_terms: true },
    ]);
    expect(nonceRequests).toBe(1); // the nonce was kept, so no new one was needed
  });

  it("goes back to the Google button when the person cancels", async () => {
    googleAnswers(termsNeeded);
    renderApp("/login");
    await screen.findByRole("button", { name: /google button/i });
    await pick();
    await user.click(await screen.findByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /google button/i })).toBeVisible();
    await waitFor(() => expect(gsi.initialize).toHaveBeenCalledTimes(2));
  });

  it("shows the reason and starts over if the second try fails", async () => {
    googleAnswers(termsNeeded, failWith(401, "We could not verify your Google sign-in. Please try again.", "google_sign_in_failed"));
    renderApp("/login");
    await screen.findByRole("button", { name: /google button/i });
    await pick();
    await user.click(await screen.findByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Create account with Google" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not verify your google sign-in/i);
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /google button/i })).toBeVisible();
  });
});

describe("loadGoogle", () => {
  it("adds the script once for several callers and reuses an already loaded Google", async () => {
    delete window.google;
    const first = loadGoogle();
    const second = loadGoogle();
    expect(document.querySelectorAll('script[src*="gsi/client"]')).toHaveLength(1);
    installGoogle();
    document.querySelector('script[src*="gsi/client"]').dispatchEvent(new Event("load"));
    await expect(first).resolves.toBe(gsi);
    await expect(second).resolves.toBe(gsi);
    await expect(loadGoogle()).resolves.toBe(gsi);
  });

  it("rejects when the script fails, and tries again next time", async () => {
    delete window.google;
    const failed = loadGoogle();
    document.querySelector('script[src*="gsi/client"]').dispatchEvent(new Event("error"));
    await expect(failed).rejects.toThrow(/could not be loaded/i);
    loadGoogle().catch(() => {});
    expect(document.querySelectorAll('script[src*="gsi/client"]')).toHaveLength(1);
  });
});