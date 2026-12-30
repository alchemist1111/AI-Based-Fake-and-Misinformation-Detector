import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { Provider } from "react-redux";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import AppRoutes from "../../routes/AppRoutes";
import { makeStore } from "../../store";
import { server } from "../../tests/server";
import { API } from "../../tests/utils";
import { authApi } from "./authApi";
import { sessionEnded } from "./authSlice";
import SessionGate from "./SessionGate";
import { restoreSession } from "./session";

// What happens when someone opens a link from an email: a brand new page load, with the session
// check still running while the page they asked for is about to start its own request.
function openFresh(entry, { refresh }) {
  server.use(http.post(`${API}/auth/refresh/`, refresh));
  const store = makeStore();
  store.dispatch(restoreSession());
  render(
    <Provider store={store}>
      <SessionGate>
        <MemoryRouter initialEntries={[entry]}>
          <AppRoutes />
        </MemoryRouter>
      </SessionGate>
    </Provider>,
  );
  return store;
}

const noSession = () =>
  HttpResponse.json({ detail: "You are not signed in.", code: "no_session" }, { status: 401 });

describe("opening a link from an email in a new browser tab", () => {
  it("verifies the email even though the session check ends just before", async () => {
    let verified;
    server.use(
      http.post(`${API}/auth/verify-email/`, async ({ request }) => {
        verified = await request.json();
        return HttpResponse.json({ message: "Your email address is verified." });
      }),
    );
    openFresh("/verify-email?token=abc", { refresh: noSession });
    expect(await screen.findByRole("heading", { name: "Email verified" })).toBeInTheDocument();
    expect(verified).toEqual({ token: "abc" });
  });

  it("shows a reset-password form and sends it, with no session", async () => {
    let body;
    server.use(
      http.post(`${API}/auth/password-reset/confirm/`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ message: "Your password has been changed. You can now sign in." });
      }),
    );
    openFresh("/reset-password?token=abc", { refresh: noSession });
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("New password"), "Sunshine2026");
    await user.type(screen.getByLabelText("Confirm new password"), "Sunshine2026");
    await user.click(screen.getByRole("button", { name: "Change password" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(body.token).toBe("abc");
  });

  it("still empties the cache when a signed-in person's session ends", async () => {
    const account = { id: "1", email: "a@b.com", full_name: "Jane Doe", role: "user", is_email_verified: true, profile: {} };
    server.use(http.get(`${API}/auth/me/`, () => HttpResponse.json(account)));
    const store = openFresh("/", { refresh: () => HttpResponse.json({ access: "tok", user: account }) });
    await screen.findByRole("button", { name: /jane doe/i });
    await store.dispatch(authApi.endpoints.getMe.initiate(undefined, { forceRefetch: true }));
    expect(Object.keys(store.getState().api.queries)).toHaveLength(1);
    store.dispatch(sessionEnded());
    expect(Object.keys(store.getState().api.queries)).toHaveLength(0);
    expect(store.getState().auth.status).toBe("anonymous");
  });
});