import { describe, expect, it } from "vitest";
import { isValidEmail, validateFullName, validateRegister } from "./validators";

const good = {
  full_name: "Jane Doe",
  email: "jane@example.com",
  password: "Sunshine2026",
  password_confirm: "Sunshine2026",
  accept_terms: true,
};
const check = (changes) => validateRegister({ ...good, ...changes });

describe("validateRegister", () => {
  it("accepts a good form", () => {
    expect(check({})).toEqual({});
  });

  it("requires everything", () => {
    const errors = validateRegister({
      full_name: "",
      email: "",
      password: "",
      password_confirm: "",
      accept_terms: false,
    });
    expect(Object.keys(errors).sort()).toEqual(
      ["accept_terms", "email", "full_name", "password", "password_confirm"].sort(),
    );
  });

  it.each([
    ["Jane Doe", true],
    ["José O'Brien-Smith", true],
    ["Ada Lovelace Jr.", true],
    ["Dr. Ada Lovelace", false], 
    ["Wanjiku  Kamau", true], 
    ["J", false],
    ["Neo 123", false],
    ["Jane_Doe", false],
    ["  ", false],
    ["a".repeat(101), false],
  ])("name %j is valid: %s", (full_name, valid) => {
    expect("full_name" in check({ full_name })).toBe(!valid);
  });

  it.each([
    ["jane@example.com", true],
    [" jane@example.com ", true],
    ["jane@example", false],
    ["jane.example.com", false],
    ["jane @example.com", false],
    ["", false],
  ])("email %j is valid: %s", (email, valid) => {
    expect(isValidEmail(email)).toBe(valid);
  });

  it("checks the password rules and the confirmation", () => {
    expect("password" in check({ password: "short1", password_confirm: "short1" })).toBe(true);
    expect(check({ password_confirm: "Different2026" }).password_confirm).toMatch(/do not match/i);
  });

  it("needs the terms accepted", () => {
    expect(check({ accept_terms: false }).accept_terms).toMatch(/accept/i);
  });
});

describe("validateFullName", () => {
  it("accepts ordinary names and says what is wrong with others", () => {
    expect(validateFullName("Jane Doe")).toBeNull();
    expect(validateFullName("  Mary-Ann  O'Neil ")).toBeNull();
    expect(validateFullName("J")).toMatch(/at least 2/);
    expect(validateFullName("a".repeat(101))).toMatch(/at most 100/);
    expect(validateFullName("Jane 3")).toMatch(/only letters/);
  });
});