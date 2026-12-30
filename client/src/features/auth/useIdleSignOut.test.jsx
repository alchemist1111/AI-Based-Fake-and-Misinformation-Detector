import { act, fireEvent, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { makeStore } from "../../store";
import { server } from "../../tests/server";
import { API, renderApp } from "../../tests/utils";
import { idleMinutesFor } from "./idle";
import { sessionStarted } from "./authSlice";
import { ACTIVITY_KEY } from "./useIdleSignOut";

const MINUTE = 60_000;

function open(role) {
  const store = makeStore();
  store.dispatch(
    sessionStarted({
      access: "tok",
      user: { id: "1", email: "a@b.com", full_name: "Jane Doe", role, is_email_verified: true, profile: {} },
    }),
  );
  server.use(http.post(`${API}/auth/logout/`, () => new HttpResponse(null, { status: 204 })));
  return { store, ...renderApp("/", { store }) };
}

const wait = (minutes) => act(() => vi.advanceTimersByTimeAsync(minutes * MINUTE));

describe("idle sign-out", () => {
  beforeEach(() => vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "Date"] }));
  afterEach(() => vi.useRealTimers());

  it("allows 30 minutes for a user and 15 for administrators", () => {
    expect(idleMinutesFor("user")).toBe(30);
    expect(idleMinutesFor("admin")).toBe(15);
    expect(idleMinutesFor("super_admin")).toBe(15);
  });

  it("signs a user out after 30 quiet minutes and says why", async () => {
    const { store } = open("user");
    await wait(29);
    expect(store.getState().auth.status).toBe("authenticated");
    await wait(2);
    vi.useRealTimers();
    expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/signed out because you were inactive/i);
    expect(store.getState().auth.status).toBe("anonymous");
  });

  it("signs an administrator out after 15 quiet minutes", async () => {
    const { store } = open("admin");
    await wait(14);
    expect(store.getState().auth.status).toBe("authenticated");
    await wait(2);
    expect(store.getState().auth.status).toBe("anonymous");
  });

  it("starts counting again whenever the person is active", async () => {
    const { store } = open("admin");
    await wait(10);
    fireEvent.keyDown(window, { key: "a" });
    await wait(10);
    fireEvent.pointerDown(window);
    await wait(10);
    expect(store.getState().auth.status).toBe("authenticated");
    await wait(6);
    expect(store.getState().auth.status).toBe("anonymous");
  });
    it("counts activity in another tab, so a tab left alone cannot end a session in use", async () => {
    const { store } = open("user");
    await wait(20);
    localStorage.setItem(ACTIVITY_KEY, String(Date.now())); // another tab was used just now
    await wait(20);
    expect(store.getState().auth.status).toBe("authenticated"); // 40 minutes in, but only 20 quiet
    await wait(12);
    expect(store.getState().auth.status).toBe("anonymous");
  });
    it("still works when the browser will not let the tabs share anything", async () => {
      const blocked = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
        throw new Error("blocked");
      });
      const { store } = open("admin");
      await wait(16);
      expect(store.getState().auth.status).toBe("anonymous");
      blocked.mockRestore();
  });
});