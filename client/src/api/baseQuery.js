import { fetchBaseQuery } from "@reduxjs/toolkit/query";
import { API_BASE } from "../config";
import { sessionEnded, sessionStarted } from "../features/auth/authSlice";

// An absolute address, so the same code works in the browser and in tests
const baseUrl = new URL(API_BASE, window.location.origin).href.replace(/\/$/, "");

const rawBaseQuery = fetchBaseQuery({
  baseUrl,
  credentials: "include", // sends and stores the refresh cookie
  prepareHeaders: (headers, { getState }) => {
    const token = getState().auth.accessToken;
    if (token) headers.set("Authorization", `Bearer ${token}`);
    return headers;
  },
});

let inFlight = null;

async function requestRefresh(dispatch) {
  let response;
  try {
    response = await fetch(`${baseUrl}/auth/refresh/`, {
      method: "POST",
      credentials: "include",
    });
  } catch {
    return "unreachable";
  }
  if (response.ok) {
    dispatch(sessionStarted(await response.json()));
    return "ok";
  }
  if (response.status === 401) {
    dispatch(sessionEnded()); // the session is over: bad, expired, revoked or deactivated
    return "ended";
  }
  return "failed"; // for example rate limited or a server error: the session may still be fine
}

/**
 * Swaps the refresh cookie for a new access token. The server rotates refresh tokens, so two
 * refreshes at the same moment would kill the session. Callers share one request instead.
 * Resolves to "ok", "ended", "unreachable" or "failed".
 */
export function refreshSession(dispatch) {
  if (!inFlight) {
    // The browser lock makes refreshes in different tabs take turns. The cookie is shared by all
    // tabs and each refresh replaces it, so two at the same moment would reuse a revoked token.
    const run = () => requestRefresh(dispatch);
    const locks = typeof navigator !== "undefined" ? navigator.locks : undefined;
    inFlight = (locks ? locks.request("fnd-refresh-session", run) : run()).finally(() => {
      inFlight = null;
    });
  }
  return inFlight;
}

/** The API client: adds the token, and on a 401 refreshes once and tries again. */
export async function baseQueryWithReauth(args, api, extraOptions) {
  const tokenSent = api.getState().auth.accessToken;
  let result = await rawBaseQuery(args, api, extraOptions);

  if (result.error?.status === 401 && tokenSent) {
    // If another request has already refreshed, the new token is in place: just retry.
    if (api.getState().auth.accessToken === tokenSent) {
      const outcome = await refreshSession(api.dispatch);
      if (outcome !== "ok") return result;
    }
    if (api.getState().auth.accessToken) {
      result = await rawBaseQuery(args, api, extraOptions);
    }
  }
  return result;
}