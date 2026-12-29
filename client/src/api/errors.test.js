import { describe, expect, it } from "vitest";
import { fieldError, parseApiError } from "./errors";

describe("parseApiError", () => {
  it("uses the server's message and code", () => {
    const parsed = parseApiError({
      status: 401,
      data: { detail: "The email or password is incorrect.", code: "invalid_credentials" },
    });
    expect(parsed).toMatchObject({
      message: "The email or password is incorrect.",
      code: "invalid_credentials",
      status: 401,
    });
  });

  it("keeps the server's own message for a locked account (429 with a code)", () => {
    const parsed = parseApiError({
      status: 429,
      data: { detail: "Too many failed attempts. Please try again in 15 minutes.", code: "account_locked" },
    });
    expect(parsed.code).toBe("account_locked");
    expect(parsed.message).toContain("15 minutes");
  });

  it("explains a rate limit that has no code", () => {
    const parsed = parseApiError({
      status: 429,
      data: { detail: "Request was throttled. Expected available in 45 seconds." },
    });
    expect(parsed.code).toBe("throttled");
    expect(parsed.message).toMatch(/too many attempts/i);
    expect(parsed.retryAfterSeconds).toBe(45);
  });

  it("collects form field errors", () => {
    const parsed = parseApiError({
      status: 400,
      data: {
        email: ["An account with this email already exists."],
        password: ["Too short.", "Needs a number."],
      },
    });
    expect(parsed.code).toBe("validation");
    expect(parsed.fieldErrors.password).toEqual(["Too short.", "Needs a number."]);
    expect(fieldError(parsed, "email")).toBe("An account with this email already exists.");
    expect(fieldError(parsed, "name")).toBeUndefined();
    expect(parsed.message).toBe("An account with this email already exists.");
  });

  it("puts non-field errors in the message", () => {
    const parsed = parseApiError({ status: 400, data: { non_field_errors: ["Something general."] } });
    expect(parsed.message).toBe("Something general.");
    expect(parsed.fieldErrors).toEqual({});
  });

  it("handles a network failure", () => {
    const parsed = parseApiError({ status: "FETCH_ERROR", error: "TypeError" });
    expect(parsed.code).toBe("network");
    expect(parsed.message).toMatch(/cannot reach the server/i);
  });

  it("does not show server internals for a 5xx", () => {
    const parsed = parseApiError({ status: 500, data: { detail: "Traceback (most recent call last)" } });
    expect(parsed.code).toBe("server");
    expect(parsed.message).not.toMatch(/traceback/i);
  });

  it("handles an HTML error page", () => {
    const parsed = parseApiError({ status: "PARSING_ERROR", originalStatus: 502, data: "<html>" });
    expect(parsed.code).toBe("server");
    expect(parsed.status).toBe(502);
  });

  it("copes with nothing at all", () => {
    expect(parseApiError(undefined).message).toMatch(/something went wrong/i);
    expect(parseApiError({ status: 400 }).message).toMatch(/something went wrong/i);
  });
});