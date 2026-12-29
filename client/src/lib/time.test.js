import { describe, expect, it } from "vitest";
import { formatWait } from "./time";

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