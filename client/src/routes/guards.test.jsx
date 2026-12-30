import { http, HttpResponse } from "msw";
import { render, screen } from "@testing-library/react";
import { Provider } from "react-redux";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { sessionStarted } from "../features/auth/authSlice";
import { makeStore } from "../store";
import { renderApp, API } from "../tests/utils";
import { RoleRoute } from "./guards";
import { server } from "../tests/server";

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

describe("admin pages", () => {
    const list = () =>
      server.use(
        http.get(`${API}/auth/users/`, () =>
          HttpResponse.json({ count: 0, next: null, previous: null, results: [] }),
        ),
      );

    it("shows the Users link to an admin", () => {
      renderApp("/", { store: storeFor(account("admin")) });
      expect(screen.getByRole("link", { name: "Users" })).toHaveAttribute("href", "/admin/users");
    });

    it("shows the Users page to an admin", async () => {
      list();
      renderApp("/admin/users", { store: storeFor(account("admin")) });
      expect(await screen.findByRole("heading", { name: "Users" })).toBeInTheDocument();
    });

    it("hides the Users link from an ordinary user", () => {
      renderApp("/", { store: storeFor(account("user")) });
      expect(screen.queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
    });

    it("refuses the Users page to an ordinary user", () => {
      renderApp("/admin/users", { store: storeFor(account("user")) });
      expect(screen.getByRole("heading", { name: /do not have access/i })).toBeInTheDocument();
    });

    it("keeps the invite page for the super admin", () => {
      renderApp("/admin/invite", { store: storeFor(account("admin")) });
      expect(screen.getByRole("heading", { name: /do not have access/i })).toBeInTheDocument();
    });

    it("lets the super admin open the invite page", () => {
      renderApp("/admin/invite", { store: storeFor(account("super_admin")) });
      expect(screen.getByRole("heading", { name: "Invite an admin" })).toBeInTheDocument();
    });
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