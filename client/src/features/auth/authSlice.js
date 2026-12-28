import { createSlice } from "@reduxjs/toolkit";

// status: "loading" until the first refresh has finished, then "authenticated" or "anonymous".
// The access token lives here, in memory only. It is never written to localStorage.
const initialState = { status: "loading", accessToken: null, user: null };

const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    sessionStarted(state, { payload }) {
      state.status = "authenticated";
      state.accessToken = payload.access;
      state.user = payload.user;
    },
    sessionEnded(state) {
      state.status = "anonymous";
      state.accessToken = null;
      state.user = null;
    },
    userUpdated(state, { payload }) {
      state.user = payload;
    },
  },
});

export const { sessionStarted, sessionEnded, userUpdated } = authSlice.actions;
export default authSlice.reducer;

export const selectAuthStatus = (state) => state.auth.status;
export const selectAccessToken = (state) => state.auth.accessToken;
export const selectCurrentUser = (state) => state.auth.user;
export const selectIsAuthenticated = (state) => state.auth.status === "authenticated";
export const selectRole = (state) => state.auth.user?.role ?? null;