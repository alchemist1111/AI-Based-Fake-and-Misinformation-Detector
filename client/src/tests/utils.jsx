import { render } from "@testing-library/react";
import { Provider } from "react-redux";
import { MemoryRouter } from "react-router-dom";
import AppRoutes from "../routes/AppRoutes";
import { makeStore } from "../store";
import { sessionStarted } from "../features/auth/authSlice";

export const API = "http://localhost:3000/api";

/**
 * Renders the whole app at a given address, with a fresh store.
 * `entry` can be "/register" or { pathname: "/check-email", state: { email: "a@b.com" } }.
 */
export function renderApp(entry = "/", { store = makeStore(), wrapper: Wrapper } = {}) {
  const tree = (
    <Provider store={store}>
      <MemoryRouter initialEntries={[entry]}>
        <AppRoutes />
      </MemoryRouter>
    </Provider>
  );
  return { store, ...render(Wrapper ? <Wrapper>{tree}</Wrapper> : tree) };
}

/** A store where this person is already signed in. Missing details get sensible defaults. */
export function signedInStore(user = {}) {
  const store = makeStore();
  store.dispatch(
    sessionStarted({
      access: "tok",
      user: {
        id: "me",
        email: "me@example.com",
        full_name: "Me Myself",
        role: "user",
        is_email_verified: true,
        has_password: true,
        profile: { picture_url: "" },
        ...user,
      },
    }),
  );
  return store;
}