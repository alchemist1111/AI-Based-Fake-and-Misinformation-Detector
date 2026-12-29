import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { makeStore } from "../../store";
import { server } from "../../tests/server";
import { API, renderApp } from "../../tests/utils";
import { sessionStarted } from "./authSlice";

const user = userEvent.setup();
const account = {
  id: "1",
  email: "jane@example.com",
  full_name: "Jane Doe",
  role: "user",
  is_email_verified: true,
  profile: { picture_url: "" },
};

async function signOutFromMenu() {
  await user.click(screen.getByRole("button", { name: /jane doe/i }));
  await user.click(screen.getByRole("button", { name: "Sign out" }));
}

function signedInStore() {
  const store = makeStore();
  store.dispatch(sessionStarted({ access: "tok", user: account }));
  return store;
}

describe("signing out", () => {
  it("ends the session on the server and here, and says so on the sign-in page", async () => {
    let called = 0;
    let sentToken;
    server.use(
      http.post(`${API}/auth/logout/`, ({ request }) => {
        called += 1;
        sentToken = request.headers.get("authorization");
        return new HttpResponse(null, { status: 204 });
      }),
    );
    const store = signedInStore();
    renderApp("/", { store });
    await signOutFromMenu();

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("You have been signed out.");
    expect(called).toBe(1);
    expect(sentToken).toBe("Bearer tok");
    expect(store.getState().auth).toEqual({ status: "anonymous", accessToken: null, user: null });
  });

  it("still signs out on this device when the server cannot be reached, and warns", async () => {
    server.use(http.post(`${API}/auth/logout/`, () => HttpResponse.error()));
    const store = signedInStore();
    renderApp("/", { store });
    await signOutFromMenu();

    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/could not reach the server/i);
    expect(store.getState().auth.status).toBe("anonymous");
  });

  it("clears everything fetched for the person who signed out", async () => {
    server.use(http.post(`${API}/auth/logout/`, () => new HttpResponse(null, { status: 204 })));
    const store = signedInStore();
    renderApp("/", { store });
    await signOutFromMenu();
    await screen.findByRole("heading", { name: "Sign in" });
    expect(Object.keys(store.getState().api.queries)).toHaveLength(0);
    expect(Object.keys(store.getState().api.mutations)).toHaveLength(0);
  });
});