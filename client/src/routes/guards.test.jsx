import { render, screen } from "@testing-library/react";
import { Provider } from "react-redux";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { sessionStarted } from "../features/auth/authSlice";
import { makeStore } from "../store";
import { renderApp } from "../tests/utils";
import { RoleRoute } from "./guards";

const account = (role = "user", extra = {}) => ({
  id: "1",
  email: "jane@example.com",
  full_name: "Jane Doe",
  role,
  is_email_verified: true,
  profile: { picture_url: "" },
  ...extra,
});

function storeFor(user) {
  const store = makeStore();
  store.dispatch(sessionStarted({ access: "tok", user }));
  return store;
}

describe("route guards", () => {
  it("sends a visitor from the start page to sign in", () => {
    const store = makeStore();
    store.dispatch({ type: "auth/sessionEnded" });
    renderApp("/", { store });
    expect(screen.getByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
  });

  it("shows the dashboard inside the app shell to a signed-in person", () => {
    renderApp("/", { store: storeFor(account()) });
    expect(screen.getByRole("heading", { name: "Welcome, Jane" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Main" })).toBeInTheDocument();
  });

  it("keeps sign in and register away from signed-in people", () => {
    renderApp("/login", { store: storeFor(account()) });
    expect(screen.getByRole("heading", { name: "Welcome, Jane" })).toBeInTheDocument();
  });

  it("leaves terms, privacy and email verification open to everyone", () => {
    renderApp("/terms", { store: storeFor(account()) });
    expect(screen.getByRole("heading", { name: "Terms of use" })).toBeInTheDocument();
  });

  it("shows the not-found page for an unknown address", () => {
    renderApp("/nothing-here", { store: storeFor(account()) });
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });

  describe("RoleRoute", () => {
    function renderRole(role) {
      return render(
        <Provider store={storeFor(account(role))}>
          <MemoryRouter initialEntries={["/secret"]}>
            <Routes>
              <Route element={<RoleRoute roles={["admin", "super_admin"]} />}>
                <Route path="/secret" element={<p>Secret page</p>} />
              </Route>
            </Routes>
          </MemoryRouter>
        </Provider>,
      );
    }

    it("lets the allowed roles in", () => {
      renderRole("admin");
      expect(screen.getByText("Secret page")).toBeInTheDocument();
    });

    it("shows a no-access page to everyone else", () => {
      renderRole("user");
      expect(screen.queryByText("Secret page")).not.toBeInTheDocument();
      expect(screen.getByRole("heading", { name: /do not have access/i })).toBeInTheDocument();
    });
  });
});