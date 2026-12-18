export function csrfHeaders(): Record<string, string> { return { "X-CSRF-Token": sessionStorage.getItem("csrf_token") ?? "" }; }
export async function secureFetch(url: string, options?: RequestInit): Promise<Response> {
  const response = await fetch(url, { ...options, credentials: "same-origin", headers: { ...options?.headers, ...csrfHeaders() } });
  if (response.status === 401 && !url.endsWith("/auth/login")) window.dispatchEvent(new Event("session-expired"));
  return response;
}
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await secureFetch(`/api/v1${path}`, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(`HTTP ${response.status}: ${typeof data.detail === "string" ? data.detail : "Revise los datos o reintente la operación."}`);
  }
  return response.json() as Promise<T>;
}
export interface Page<T> { items: T[]; total: number; offset: number; limit: number }
