import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";
import { sessionStarted } from "../features/auth/authSlice";
import { server } from "../tests/server";
import { makeStore } from "../store";
import { baseApi } from "./baseApi";

const api = baseApi.injectEndpoints({
  endpoints: (build) => ({ ping: build.query({ query: (n = 0) => `/ping/${n}/` }) }),
  overrideExisting: true,
});

const URL = "http://localhost:3000/api";
const user = { id: "1", email: "jane@example.com", role: "user" };

function signedInStore(access = "old-token") {
  const store = makeStore();
  store.dispatch(sessionStarted({ access, user }));
  return store;
}

// A fake server that accepts only the token "new-token" and counts refreshes
let refreshCalls;
let seenTokens;
beforeEach(() => {
  refreshCalls = 0;
  seenTokens = [];
  server.use(
    http.get(`${URL}/ping/:n/`, ({ request }) => {
      const auth = request.headers.get("authorization");
      seenTokens.push(auth);
      if (auth !== "Bearer new-token") {
        return HttpResponse.json(
          { detail: "Token is invalid or expired", code: "token_not_valid" },
          { status: 401 },
        );
      }
      return HttpResponse.json({ ok: true });
    }),
    http.post(`${URL}/auth/refresh/`, async () => {
      refreshCalls += 1;
      await new Promise((resolve) => setTimeout(resolve, 20)); // so parallel calls overlap
      return HttpResponse.json({ access: "new-token", user });
    }),
  );
});

const ping = (store, n = 0) => store.dispatch(api.endpoints.ping.initiate(n, { forceRefetch: true }));

describe("baseQueryWithReauth", () => {
  it("sends the access token", async () => {
    const store = signedInStore("new-token");
    const result = await ping(store);
    expect(result.data).toEqual({ ok: true });
    expect(seenTokens).toEqual(["Bearer new-token"]);
    expect(refreshCalls).toBe(0);
  });

  it("refreshes after a 401 and retries with the new token", async () => {
    const store = signedInStore();
    const result = await ping(store);
    expect(result.data).toEqual({ ok: true });
    expect(refreshCalls).toBe(1);
    expect(seenTokens).toEqual(["Bearer old-token", "Bearer new-token"]);
    expect(store.getState().auth.accessToken).toBe("new-token");
  });

  it("makes one refresh call when several requests fail together", async () => {
    const store = signedInStore();
    const results = await Promise.all([ping(store, 1), ping(store, 2), ping(store, 3)]);
    expect(results.every((r) => r.data?.ok)).toBe(true);
    expect(refreshCalls).toBe(1);
  });

  it("does not refresh again for a slow request that was sent with the old token", async () => {
    server.use(
      http.get(`${URL}/ping/7/`, async ({ request }) => {
        const sentWith = request.headers.get("authorization");
        await new Promise((resolve) => setTimeout(resolve, 80)); // slower than the refresh
        return sentWith === "Bearer new-token"
          ? HttpResponse.json({ ok: true })
          : HttpResponse.json({ detail: "expired", code: "token_not_valid" }, { status: 401 });
      }),
    );
    const store = signedInStore();
    const [slow, quick] = await Promise.all([ping(store, 7), ping(store, 1)]);
    expect(quick.data).toEqual({ ok: true });
    expect(slow.data).toEqual({ ok: true }); // retried with the token the other request got
    expect(refreshCalls).toBe(1);
  });

  it("ends the session when the refresh is refused", async () => {
    server.use(
      http.post(`${URL}/auth/refresh/`, () =>
        HttpResponse.json({ detail: "Please sign in again.", code: "session_ended" }, { status: 401 }),
      ),
    );
    const store = signedInStore();
    const result = await ping(store);
    expect(result.data).toBeUndefined();
    expect(store.getState().auth.status).toBe("anonymous");
    expect(store.getState().auth.accessToken).toBeNull();
  });

  it("clears cached data when the session ends", async () => {
    const store = signedInStore("new-token");
    await ping(store, 5);
    expect(Object.keys(store.getState().api.queries)).not.toHaveLength(0);
    store.dispatch({ type: "auth/sessionEnded" });
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(Object.keys(store.getState().api.queries)).toHaveLength(0);
  });

  it("keeps the session when the refresh fails for another reason", async () => {
    server.use(http.post(`${URL}/auth/refresh/`, () => HttpResponse.json({}, { status: 503 })));
    const store = signedInStore();
    const result = await ping(store);
    expect(result.error.status).toBe(401);
    expect(store.getState().auth.status).toBe("authenticated");
  });

  it("keeps the session when the server cannot be reached", async () => {
    server.use(http.post(`${URL}/auth/refresh/`, () => HttpResponse.error()));
    const store = signedInStore();
    await ping(store);
    expect(store.getState().auth.status).toBe("authenticated");
  });

  it("gives up after one retry", async () => {
    server.use(
      http.post(`${URL}/auth/refresh/`, () => HttpResponse.json({ access: "still-bad", user })),
    );
    const store = signedInStore();
    const result = await ping(store);
    expect(result.error.status).toBe(401);
    expect(seenTokens).toHaveLength(2);
  });

  it("does not try to refresh when nobody is signed in", async () => {
    const store = makeStore();
    const result = await ping(store);
    expect(result.error.status).toBe(401);
    expect(refreshCalls).toBe(0);
    expect(seenTokens).toEqual([null]);
  });
});

describe("refreshing with several tabs open", () => {
  afterEach(() => {
    delete navigator.locks;
  });

  it("takes the browser lock, so tabs refresh one at a time", async () => {
    const request = vi.fn((_name, callback) => callback());
    Object.defineProperty(navigator, "locks", { value: { request }, configurable: true });
    const store = signedInStore();
    const result = await store.dispatch(api.endpoints.ping.initiate(1));
    expect(result.data).toBeDefined();
    expect(request).toHaveBeenCalledTimes(1);
    expect(request.mock.calls[0][0]).toBe("fnd-refresh-session");
    expect(refreshCalls).toBe(1);
  });

  it("still refreshes in a browser without locks", async () => {
    const store = signedInStore();
    const result = await store.dispatch(api.endpoints.ping.initiate(1));
    expect(result.data).toBeDefined();
    expect(refreshCalls).toBe(1);
  });
});