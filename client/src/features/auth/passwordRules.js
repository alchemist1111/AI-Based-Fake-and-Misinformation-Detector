export const PASSWORD_RULES = [
  { id: "length", label: "At least 8 characters", test: (p) => p.length >= 8 }, // At least 8 characters
  { id: "letter", label: "Contains a letter", test: (p) => /\p{L}/u.test(p) }, // Must contain letters
  { id: "number", label: "Contains a number", test: (p) => /\p{Nd}/u.test(p) }, // Must contain numbers
];

export const checkPassword = (password = "") =>
  PASSWORD_RULES.map(({ id, label, test }) => ({ id, label, met: test(password) }));

export const isPasswordValid = (password = "") => checkPassword(password).every((r) => r.met);

// 