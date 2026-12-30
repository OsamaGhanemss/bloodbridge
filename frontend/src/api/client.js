/**
 * Thin API client — zero business rules live in the UI (PMP 5.1, PMP 15.2).
 * Every error message returned by the backend rule engine is surfaced clearly.
 */

let authToken = null;
let onSessionEnded = null;

/** Called when the server no longer accepts a token that this client sent. */
export function setSessionEndedHandler(handler) {
  onSessionEnded = handler;
}

export function setApiToken(token) {
  authToken = token;
}

export async function apiRequest(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }

  const response = await fetch(path, {
    ...options,
    headers,
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    if (response.status === 401 && headers.Authorization && onSessionEnded) {
      onSessionEnded();
    }
    const message =
      (data && typeof data === "object" && (data.error || data.detail)) ||
      `Request failed (${response.status})`;
    const err = new Error(message);
    err.status = response.status;
    err.payload = data;
    throw err;
  }

  return data;
}
