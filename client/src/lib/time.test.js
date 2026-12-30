import { describe, expect, it } from "vitest";
import { formatDate, formatWait } from "./time";

describe("formatWait", () => {
  it.each([
    [1, "1 second"],
    [45, "45 seconds"],
    [60, "1 minute"],
    [61, "2 minutes"],
    [3000, "50 minutes"],
    [3540, "59 minutes"],
    [3600, "1 hour"],
    [3601, "2 hours"],
    [0, "0 seconds"],
    [-5, "0 seconds"],
  ])("%s seconds -> %s", (seconds, text) => {
    expect(formatWait(seconds)).toBe(text);
  });
});

describe("formatDate", () => {
  it("writes a day, a short month and a year", () => {
    expect(formatDate("2026-03-05T12:00:00Z")).toBe("5 Mar 2026");
  });

  it("gives the fallback when there is no date", () => {
    expect(formatDate(null)).toBe("Never");
    expect(formatDate("", "Unknown")).toBe("Unknown");
  });
});