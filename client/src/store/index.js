import { configureStore, createListenerMiddleware } from "@reduxjs/toolkit";
import { baseApi } from "../api/baseApi";
import authReducer, { sessionEnded } from "../features/auth/authSlice";

export function makeStore(preloadedState) {
  const listener = createListenerMiddleware();
  // When a session ends, forget everything fetched for that person
  listener.startListening({
    actionCreator: sessionEnded,
    effect: (_action, api) => api.dispatch(baseApi.util.resetApiState()),
  });

  return configureStore({
    reducer: { [baseApi.reducerPath]: baseApi.reducer, auth: authReducer },
    middleware: (getDefault) => getDefault().prepend(listener.middleware).concat(baseApi.middleware),
    preloadedState,
  });
}

export const store = makeStore();