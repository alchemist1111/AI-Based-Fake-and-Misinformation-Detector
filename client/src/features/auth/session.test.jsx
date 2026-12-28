import { render, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { Provider } from "react-redux";
import { describe, expect, it } from "vitest";
import { makeStore } from "../../store";
import { server } from "../../tests/server";
import SessionGate from "./SessionGate";
import { restoreSession } from "./session";

const URL = "http://localhost:3000/api/auth/refresh/";
const user = { id: "1", email: "jane@example.com", role: "user" };

describe("restoreSession", () => {
  it("signs the person in again when the refresh cookie is valid", async () => {
    server.use(http.post(URL, () => HttpResponse.json({ access: "tok", user })));
    const store = makeStore();
    await store.dispatch(restoreSession());
    expect(store.getState().auth).toMatchObject({ status: "authenticated", accessToken: "tok" });
  });

  it("leaves the person anonymous when there is no session", async () => {
    server.use(
      http.post(URL, () => HttpResponse.json({ detail: "Please sign in.", code: "no_session" }, { status: 401 })),
    );
    const store = makeStore();
    await store.dispatch(restoreSession());
    expect(store.getState().auth.status).toBe("anonymous");
  });

  it.each([
    ["a server error", () => HttpResponse.json({}, { status: 500 })],
    ["a network failure", () => HttpResponse.error()],
    ["rate limiting", () => HttpResponse.json({}, { status: 429 })],
  ])("treats %s as not signed in, so the page never hangs", async (_name, handler) => {
    server.use(http.post(URL, handler));
    const store = makeStore();
    await store.dispatch(restoreSession());
    expect(store.getState().auth.status).toBe("anonymous");
  });
});

describe("SessionGate", () => {
  it("shows a spinner first and then the app", async () => {
    server.use(http.post(URL, () => HttpResponse.json({ access: "tok", user })));
    const store = makeStore();
    render(
      <Provider store={store}>
        <SessionGate>
          <p>The app</p>
        </SessionGate>
      </Provider>,
    );
    expect(screen.getByRole("status")).toHaveTextContent(/restoring your session/i);
    expect(screen.queryByText("The app")).not.toBeInTheDocument();
    await store.dispatch(restoreSession());
    expect(await screen.findByText("The app")).toBeInTheDocument();
  });
});