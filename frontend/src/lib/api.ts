export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/v1${path}`, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(`HTTP ${response.status}: ${typeof data.detail === "string" ? data.detail : "Revise los datos o reintente la operación."}`);
  }
  return response.json() as Promise<T>;
}
export interface Page<T> { items: T[]; total: number; offset: number; limit: number }
