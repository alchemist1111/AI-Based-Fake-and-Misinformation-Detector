const NETWORK = "Cannot reach the server. Check your connection and try again.";
const SERVER = "Something went wrong on our side. Please try again in a moment.";
const THROTTLED = "Too many attempts. Please wait a moment and try again.";
const GENERIC = "Something went wrong. Please try again.";

function asList(value) {
  if (Array.isArray(value)) return value.flatMap(asList);
  if (value && typeof value === "object") return Object.values(value).flatMap(asList);
  return value == null ? [] : [String(value)];
}

/**
 * Turns an RTK Query error into one shape that forms and alerts can use:
 * { message, code, status, fieldErrors, retryAfterSeconds }
 *
 * The server sends { detail, code } for most errors and { field: [messages] } for forms.
 */
export function parseApiError(error) {
  const result = {
    message: GENERIC,
    code: null,
    status: null,
    fieldErrors: {},
    retryAfterSeconds: null,
  };
  if (!error) return result;

  if (error.status === "FETCH_ERROR" || error.status === "TIMEOUT_ERROR") {
    return { ...result, code: "network", message: NETWORK };
  }
  if (error.status === "PARSING_ERROR") {
    return { ...result, status: error.originalStatus ?? null, code: "server", message: SERVER };
  }

  const status = typeof error.status === "number" ? error.status : null;
  result.status = status;
  const data = error.data && typeof error.data === "object" ? error.data : {};

  if (typeof data.detail === "string") {
    result.message = data.detail;
    result.code = typeof data.code === "string" ? data.code : null;
    const wait = /(\d+)\s*second/i.exec(data.detail);
    if (wait) result.retryAfterSeconds = Number(wait[1]);
  }

  if (status === 429 && !result.code) {
    result.code = "throttled";
    result.message = THROTTLED;
    return result;
  }
  if (status && status >= 500) {
    return { ...result, code: "server", message: SERVER };
  }

  // Form errors: { field: ["message", ...], non_field_errors: [...] }
  if (typeof data.detail !== "string") {
    const general = asList(data.non_field_errors);
    for (const [field, value] of Object.entries(data)) {
      if (field === "non_field_errors" || field === "code") continue;
      const messages = asList(value);
      if (messages.length) result.fieldErrors[field] = messages;
    }
    if (general.length) result.message = general[0];
    else {
      const first = Object.values(result.fieldErrors)[0];
      result.message = first ? first[0] : GENERIC;
    }
    if (general.length === 0 && Object.keys(result.fieldErrors).length) {
      result.code = "validation";
    }
  }
  return result;
}

/** The first message for one form field, or undefined. */
export function fieldError(parsed, field) {
  return parsed?.fieldErrors?.[field]?.[0];
}