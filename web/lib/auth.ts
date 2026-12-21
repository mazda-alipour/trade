import { getToken, setToken } from "@/lib/api";

export type AuthUser = {
  id: number;
  phone: string | null;
  email: string | null;
  name: string | null;
  avatar: string | null;
  provider: string;
  role: "consumer" | "analyst" | "admin";
};

export type AuthConfig = {
  phone_enabled: boolean;
  google_enabled: boolean;
  public_app_url: string;
  roles: string[];
  all_sections: string[];
  sections: string[];
  user: AuthUser | null;
  payment_sandbox?: boolean;
  x_oauth?: boolean;
};

export const ROLE_LABELS: Record<string, string> = {
  consumer: "مصرف‌کننده",
  analyst: "تحلیلگر",
  admin: "ادمین اصلی",
};

export function isManager(user: AuthUser | null | undefined): boolean {
  return user?.role === "analyst" || user?.role === "admin";
}

const USER_KEY = "tf-auth-user";

export function getUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function saveSession(token: string, user: AuthUser) {
  setToken(token);
  if (typeof window !== "undefined") window.localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  setToken("");
  if (typeof window !== "undefined") window.localStorage.removeItem(USER_KEY);
}

export function safeNext(raw: string | null | undefined): string {
  const value = (raw || "").trim();
  if (!value.startsWith("/") || value.startsWith("//")) return "/overview";
  return value;
}

async function authFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`/api${path}`, { ...init, headers, cache: "no-store" });
  const data = (await res.json().catch(() => null)) as (T & { detail?: string }) | null;
  if (!res.ok) throw new Error(data?.detail || `خطای سرور (${res.status})`);
  return data as T;
}

export const authApi = {
  config: () => authFetch<AuthConfig>("/auth/config"),
  requestOtp: (phone: string) =>
    authFetch<{ ok: boolean; expires_in: number; resend_in: number }>("/auth/otp/request", {
      method: "POST",
      body: JSON.stringify({ phone }),
    }),
  verifyOtp: (phone: string, code: string) =>
    authFetch<{ access_token: string; user: AuthUser }>("/auth/otp/verify", {
      method: "POST",
      body: JSON.stringify({ phone, code }),
    }),
  googleUrl: (next: string) =>
    authFetch<{ url: string }>(`/auth/google/url?next=${encodeURIComponent(next)}`, {
      headers: { Authorization: "" },
    }),
  googleExchange: (code: string, state: string) =>
    authFetch<{ access_token: string; user: AuthUser; next: string }>("/auth/google/exchange", {
      method: "POST",
      headers: { Authorization: "" },
      body: JSON.stringify({ code, state }),
    }),
  logout: async () => {
    try {
      await authFetch("/auth/logout", { method: "POST" });
    } catch {
      /* local session is still cleared */
    }
    clearSession();
  },
};
