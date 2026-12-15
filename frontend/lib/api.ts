// Talks to the Django REST API. Every request carries the JWT access token
// that /api/token/ returned at login.

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

const TOKEN_KEY = "ledgerlite.access";

// ---------------------------------------------------------------------
// Types: these match the Django serializers in backend/banking/serializers.py
// ---------------------------------------------------------------------
export type Role = "admin" | "teller" | "customer" | "none";

export type Me = { username: string; role: Role; full_name: string };

export type Account = {
  acct_id: string;
  customer_name: string;
  balance: string; // Django sends decimals as strings, e.g. "15000.00"
  opened_at: string;
};

export type TxnStatus = "PENDING" | "POSTED" | "REJECTED";

export type Transaction = {
  id: number;
  account: string;
  type: "D" | "W";
  type_display: string;
  amount: string;
  status: TxnStatus;
  reason: string;
  created_at: string;
  created_by: string | null;
  batch_run: number | null;
};

export type BatchRun = {
  id: number;
  status: "RUNNING" | "SUCCESS" | "FAILED";
  started_at: string;
  finished_at: string | null;
  started_by: string | null;
  transactions_read: number;
  transactions_posted: number;
  transactions_rejected: number;
  report: string;
  log: string;
  error: string;
};

// ---------------------------------------------------------------------
// Token storage (browser only)
// ---------------------------------------------------------------------
export function getToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string) {
  try {
    window.localStorage.setItem(TOKEN_KEY, token);
  } catch {
    // Storage can be blocked (private mode); the user just has to log in again.
  }
}

export function clearToken() {
  try {
    window.localStorage.removeItem(TOKEN_KEY);
  } catch {}
}

// ---------------------------------------------------------------------
// Requests
// ---------------------------------------------------------------------
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new ApiError(
      `Can't reach the Django API at ${API_URL}. Is "python manage.py runserver" running?`,
      0,
    );
  }

  if (res.status === 401) {
    clearToken();
    throw new ApiError("Your session expired. Log in again.", 401);
  }

  const data = await res.json().catch(() => null);
  // A failed batch comes back as HTTP 500 with the run's details, so pass
  // those through to the page instead of throwing them away.
  if (!res.ok && !(path === "/api/batch/run/" && data?.id)) {
    throw new ApiError(errorMessage(data) ?? `Request failed (HTTP ${res.status})`, res.status);
  }
  return data as T;
}

// Django REST framework errors look like {"detail": "..."} or
// {"amount": ["Ensure this value is greater than..."]}.
function errorMessage(data: unknown): string | null {
  if (!data || typeof data !== "object") return null;
  const obj = data as Record<string, unknown>;
  if (typeof obj.detail === "string") return obj.detail;
  const parts = Object.entries(obj).map(([field, msgs]) =>
    field === "non_field_errors" ? String(msgs) : `${field}: ${Array.isArray(msgs) ? msgs.join(" ") : msgs}`,
  );
  return parts.length ? parts.join(" · ") : null;
}

export async function login(username: string, password: string): Promise<Me> {
  const res = await api<{ access: string }>("/api/token/", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  }).catch((err: ApiError) => {
    throw err.status === 401 ? new ApiError("Wrong username or password.", 401) : err;
  });
  setToken(res.access);
  return api<Me>("/api/me/");
}

export function homeFor(role: Role): string {
  return role === "admin" ? "/batch" : role === "teller" ? "/teller" : "/dashboard";
}
