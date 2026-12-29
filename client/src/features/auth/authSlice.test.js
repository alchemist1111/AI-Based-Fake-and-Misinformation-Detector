import { describe, expect, it } from "vitest";
import reducer, {
  selectAccessToken,
  selectAuthStatus,
  selectIsAuthenticated,
  selectRole,
  sessionEnded,
  sessionStarted,
  userUpdated,
} from "./authSlice";

const user = { id: "1", email: "jane@example.com", role: "admin" };

describe("authSlice", () => {
  it("starts in the loading state with nobody signed in", () => {
    const state = { auth: reducer(undefined, { type: "@@init" }) };
    expect(selectAuthStatus(state)).toBe("loading");
    expect(selectAccessToken(state)).toBeNull();
    expect(selectIsAuthenticated(state)).toBe(false);
  });

  it("stores the token and user when a session starts", () => {
    const state = { auth: reducer(undefined, sessionStarted({ access: "tok", user })) };
    expect(selectIsAuthenticated(state)).toBe(true);
    expect(selectAccessToken(state)).toBe("tok");
    expect(selectRole(state)).toBe("admin");
  });

  it("clears everything when the session ends", () => {
    let auth = reducer(undefined, sessionStarted({ access: "tok", user }));
    auth = reducer(auth, sessionEnded());
    expect(auth).toEqual({ status: "anonymous", accessToken: null, user: null });
  });

  it("updates the user without touching the token", () => {
    let auth = reducer(undefined, sessionStarted({ access: "tok", user }));
    auth = reducer(auth, userUpdated({ ...user, full_name: "New Name" }));
    expect(auth.accessToken).toBe("tok");
    expect(auth.user.full_name).toBe("New Name");
  });
});