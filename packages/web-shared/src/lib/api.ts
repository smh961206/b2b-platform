const API_BASE = "/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;
  readonly requestId?: string;

  constructor(
    status: number,
    code: string,
    message: string,
    details: unknown = null,
    requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

type RequestOptions = Omit<RequestInit, "body"> & {
  body?: unknown;
  idempotencyKey?: string;
  membershipId?: string | null;
  extraHeaders?: Record<string, string>;
};

async function request<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  if (options.idempotencyKey) {
    headers.set("Idempotency-Key", options.idempotencyKey);
  }
  if (options.membershipId) {
    headers.set("X-Membership-Id", options.membershipId);
  }
  for (const [key, value] of Object.entries(options.extraHeaders ?? {})) {
    headers.set(key, value);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });

  const requestId = response.headers.get("X-Request-ID") ?? undefined;
  const contentType = response.headers.get("content-type") ?? "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : null;

  if (!response.ok) {
    const error = data?.error;
    throw new ApiError(
      response.status,
      error?.code ?? "REQUEST_FAILED",
      error?.message ?? `请求失败（${response.status}）`,
      error?.details,
      data?.request_id ?? requestId,
    );
  }
  if (
    data &&
    typeof data === "object" &&
    "request_id" in data &&
    "data" in data
  ) {
    return data.data as T;
  }
  return data as T;
}

export const api = {
  get: <T>(path: string, options: { membershipId?: string | null } = {}) =>
    request<T>(path, options),
  post: <T>(
    path: string,
    body?: unknown,
    idempotencyKey?: string,
    membershipId?: string | null,
  ) =>
    request<T>(path, {
      method: "POST",
      body,
      idempotencyKey,
      membershipId,
    }),
  patch: <T>(
    path: string,
    body?: unknown,
    idempotencyKey?: string,
    membershipId?: string | null,
  ) =>
    request<T>(path, {
      method: "PATCH",
      body,
      idempotencyKey,
      membershipId,
    }),
  postWithHeaders: <T>(
    path: string,
    body: unknown,
    extraHeaders: Record<string, string>,
    idempotencyKeyValue?: string,
    membershipId?: string | null,
  ) =>
    request<T>(path, {
      method: "POST",
      body,
      idempotencyKey: idempotencyKeyValue,
      membershipId,
      extraHeaders,
    }),
};

export function idempotencyKey(prefix: string): string {
  return `${prefix}-${crypto.randomUUID()}`;
}
