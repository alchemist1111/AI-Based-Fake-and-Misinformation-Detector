import { isPasswordValid } from "./passwordRules";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
// Letters (any language), spaces, apostrophes, hyphens and full stops: the same as the server
const NAME = /^[\p{L}\p{M}]+(?:[ '.-][\p{L}\p{M}]+)*\.?$/u;

export const isValidEmail = (value) => EMAIL.test(value.trim()) && value.trim().length <= 254;

/** The message for a full name that cannot be used, or null when it is fine. */
export function validateFullName(value) {
  const name = value.trim().replace(/\s+/g, " ");
  if (name.length < 2) return "Enter your full name (at least 2 characters).";
  if (name.length > 100) return "Your name must be at most 100 characters.";
  if (!NAME.test(name)) return "Use only letters, spaces, apostrophes, hyphens and full stops.";
  return null;
}

/**
 * Checks the sign-up form before anything is sent. Returns { field: message } for each problem.
 * The server checks everything again, and also knows if the email is taken or the password is common.
 */
export function validateRegister(values) {
  const errors = {};
    const nameProblem = validateFullName(values.full_name);
  if (nameProblem) errors.full_name = nameProblem;

  if (!values.email.trim()) errors.email = "Enter your email address.";
  else if (!isValidEmail(values.email)) errors.email = "Enter a valid email address.";

  if (!values.password) errors.password = "Choose a password.";
  else if (!isPasswordValid(values.password)) {
    errors.password = "Your password does not meet all the requirements below.";
  }

  if (!values.password_confirm) errors.password_confirm = "Type your password again.";
  else if (values.password_confirm !== values.password) {
    errors.password_confirm = "The two passwords do not match.";
  }

  if (!values.accept_terms) {
    errors.accept_terms = "You must accept the terms of use and the privacy notice.";
  }
  return errors;
}