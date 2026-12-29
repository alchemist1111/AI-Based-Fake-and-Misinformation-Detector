import { isPasswordValid } from "./passwordRules";

/**
 * Checks a new password and its confirmation before anything is sent.
 * Returns { password, confirm } with a message for each field that has a problem.
 */
export function validateNewPassword(password, confirm) {
  const problems = {};
  if (!password) problems.password = "Choose a new password.";
  else if (!isPasswordValid(password)) {
    problems.password = "Your password does not meet all the requirements below.";
  }
  if (!confirm) problems.confirm = "Type your new password again.";
  else if (confirm !== password) problems.confirm = "The two passwords do not match.";
  return problems;
}

/** Joins the server's messages for each field: { field: "message one message two" }. */
export function joinFieldErrors(parsed) {
  const fields = {};
  for (const [field, messages] of Object.entries(parsed.fieldErrors)) fields[field] = messages.join(" ");
  return fields;
}