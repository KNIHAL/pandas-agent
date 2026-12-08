/** The desktop_runtime sidecar always binds to this fixed local port (see desktop_runtime/main.py). */
export const RUNTIME_URL = "http://127.0.0.1:8765";

/**
 * Access token for the runtime. The desktop shell generates one per launch and hands it over
 * with setRuntimeToken(); plain web development leaves it unset (the runtime then accepts
 * requests without one), or sets NEXT_PUBLIC_RUNTIME_TOKEN to match CAUSLY_RUNTIME_TOKEN.
 */
let token: string | null = process.env.NEXT_PUBLIC_RUNTIME_TOKEN || null;

export function setRuntimeToken(value: string | null): void {
  token = value;
}

export function runtimeHeaders(headers?: HeadersInit): Headers {
  const merged = new Headers(headers);
  if (token) merged.set("Authorization", `Bearer ${token}`);
  return merged;
}

/** fetch() against the runtime, with the access token attached when there is one. */
export function runtimeFetch(path: string, init: RequestInit = {}): Promise<Response> {
  return fetch(`${RUNTIME_URL}${path}`, { ...init, headers: runtimeHeaders(init.headers) });
}

/**
 * A runtime URL for things that cannot send headers (iframes, download links), so the
 * token travels in the query string. Never show this URL to the user.
 */
export function runtimeUrl(path: string): string {
  const url = `${RUNTIME_URL}${path}`;
  if (!token) return url;
  return `${url}${url.includes("?") ? "&" : "?"}token=${encodeURIComponent(token)}`;
}
