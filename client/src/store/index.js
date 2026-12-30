import { configureStore, createListenerMiddleware } from "@reduxjs/toolkit";
import { baseApi } from "../api/baseApi";
import authReducer, { sessionEnded } from "../features/auth/authSlice";

export function makeStore(preloadedState) {
  const listener = createListenerMiddleware();
  // When a signed-in person's session ends, forget everything fetched for them. Finding out on a
  // fresh page load that there is no session is different: nothing was fetched yet, and the page
  // may already have started its own request (for example verifying an email), which must survive.
  listener.startListening({
    predicate: (action, _state, previous) =>
      sessionEnded.match(action) && previous.auth.status === "authenticated",
    effect: (_action, api) => api.dispatch(baseApi.util.resetApiState()),
  });

  return configureStore({
    reducer: { [baseApi.reducerPath]: baseApi.reducer, auth: authReducer },
    middleware: (getDefault) => getDefault().prepend(listener.middleware).concat(baseApi.middleware),
    preloadedState,
  });
}

export const store = makeStore();