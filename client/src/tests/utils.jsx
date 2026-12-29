import { render } from "@testing-library/react";
import { Provider } from "react-redux";
import { MemoryRouter } from "react-router-dom";
import AppRoutes from "../routes/AppRoutes";
import { makeStore } from "../store";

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