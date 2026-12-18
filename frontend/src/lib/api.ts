export class ApiError extends Error {
  status: number;
  code?: string;
  detail: unknown;

  constructor(message: string, status: number, detail: unknown, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.code = code;
  }
}

let currentCsrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  currentCsrfToken = token;
}

export interface ApiFetchOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
}

export async function apiFetch<T>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers);

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && currentCsrfToken) {
    headers.set("X-CSRF-Token", currentCsrfToken);
  }

  let bodyPayload: BodyInit | undefined;
  if (options.body instanceof FormData) {
    bodyPayload = options.body;
  } else if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
    bodyPayload = JSON.stringify(options.body);
  }

  const response = await fetch(path, {
    ...options,
    method,
    headers,
    body: bodyPayload,
    credentials: "include",
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : await response.text().catch(() => null);

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code: string | undefined;

    if (data && typeof data === "object" && "detail" in data) {
      const detail = (data as { detail: unknown }).detail;
      if (typeof detail === "string") {
        message = detail;
      } else if (detail && typeof detail === "object") {
        const obj = detail as Record<string, unknown>;
        if (typeof obj.message === "string") {
          message = obj.message;
        }
        if (typeof obj.code === "string") {
          code = obj.code;
        }
      }
    }
    throw new ApiError(message, response.status, data, code);
  }

  return data as T;
}
