export type Me = { user_id: string; csrf_token: string; scopes: string[] };
export type Resource = {
  id: string;
  data: { name: string; feature_count?: number; [key: string]: unknown };
};
export type Job = {
  id: string;
  status: string;
  error_code?: string;
  data?: Record<string, unknown>;
};
export type Key = {
  id: string;
  name: string;
  expires_at: string;
  revoked_at?: string;
};
export const SCOPES = [
  "projects:read",
  "datasets:read",
  "analysis:preview",
  "analysis:run",
  "results:read",
];
export async function request<T>(
  path: string,
  method = "GET",
  body?: unknown,
  csrf?: string,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (csrf) headers["X-CSRF-Token"] = csrf;
  if (body && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const response = await fetch("/api/v1" + path, {
    method,
    credentials: "same-origin",
    headers,
    body:
      body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const messages: Record<number, string> = {
      401: "Your session has expired. Sign in again.",
      403: "You do not have permission for this action.",
      409: "This record changed. Reload before trying again.",
      413: "This file exceeds the upload limit.",
      429: "Quota or capacity reached. Try again later.",
    };
    throw new Error(
      messages[response.status] ||
        "Request failed. Check your input and access.",
    );
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
