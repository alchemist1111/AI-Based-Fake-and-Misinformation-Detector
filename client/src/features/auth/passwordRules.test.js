import { describe, expect, it } from "vitest";
import { checkPassword, isPasswordValid } from "./passwordRules";

const met = (password) =>
  Object.fromEntries(checkPassword(password).map((rule) => [rule.id, rule.met]));

describe("password rules", () => {
  it("meets none for an empty password", () => {
    expect(met("")).toEqual({ length: false, letter: false, number: false });
    expect(met()).toEqual({ length: false, letter: false, number: false });
  });

  it.each([
    ["Sunshine2026", true],
    ["abcdefgh", false], // no number
    ["12345678", false], // no letter
    ["Ab1", false], // too short
    ["Abcdefg1", true], // exactly 8
    ["Abcdef1", false], // 7
    ["pässwörd9", true], // letters in any language
    ["!!!!!!!!!!", false],
  ])("%s -> valid: %s", (password, valid) => {
    expect(isPasswordValid(password)).toBe(valid);
  });

  it("reports each rule on its own", () => {
    expect(met("abcdefgh")).toEqual({ length: true, letter: true, number: false });
    expect(met("1234")).toEqual({ length: false, letter: false, number: true });
  });
});