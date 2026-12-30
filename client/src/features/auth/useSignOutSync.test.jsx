import { act, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderApp, signedInStore } from "../../tests/utils";
import { sessionEnded } from "./authSlice";
import { SIGNED_OUT_KEY } from "./useSignOutSync";

// jsdom does not send the "storage" event to the tab that wrote, so we send it ourselves,
// the way a browser does to the other tabs.
function otherTabSignsOut() {
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", { key: SIGNED_OUT_KEY, newValue: String(Date.now()) }));
  });
}

describe("sign-out in several tabs", () => {
  it("tells the other tabs when this tab ends its session", async () => {
    const store = signedInStore();
    renderApp("/", { store });
    expect(localStorage.getItem(SIGNED_OUT_KEY)).toBeNull();
    await act(async () => store.dispatch(sessionEnded()));
    expect(Number(localStorage.getItem(SIGNED_OUT_KEY))).toBeGreaterThan(0);
  });

  it("signs this tab out when another tab signed out, and says why", async () => {
    const store = signedInStore();
    renderApp("/profile", { store });
    otherTabSignsOut();
    expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("You were signed out in another tab.");
    expect(store.getState().auth.status).toBe("anonymous");
  });

  it("does not echo back what it learned from another tab", async () => {
    const store = signedInStore();
    renderApp("/", { store });
    otherTabSignsOut();
    await screen.findByRole("heading", { level: 1, name: "Sign in" });
    expect(localStorage.getItem(SIGNED_OUT_KEY)).toBeNull();
  });

  it("ignores the news when this tab is already signed out", () => {
    const store = signedInStore();
    store.dispatch(sessionEnded());
    renderApp("/login", { store });
    otherTabSignsOut();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("ignores other storage changes", () => {
    renderApp("/", { store: signedInStore() });
    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: "something-else", newValue: "1" }));
    });
    expect(screen.getByRole("heading", { name: /welcome/i })).toBeInTheDocument();
  });
});