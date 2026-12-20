export type ApiError = { detail?: string | string[]; [key: string]: unknown };
export type Wallet = { account_number: string; balance: string; currency: string; status?: string; mode: "sandbox" };
export type ApiUser = { id: number; username: string; email: string };
export type AuthSession = { token: string; user: ApiUser; wallet: Wallet };
export type Transfer = { id: string; reference: string; sender_account: string; recipient_account: string; amount: string; currency: string; narration: string; status: string; created_at: string };

function getApiBase() {
  return (process.env.NEXT_PUBLIC_SAUTI_PAY_API_URL ?? "").replace(/\/+$/, "");
}

async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const apiBase = getApiBase();
  if (!apiBase) throw new Error("API URL haijawekwa. Weka NEXT_PUBLIC_SAUTI_PAY_API_URL.");
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  if (options.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Token ${token}`);
  const response = await fetch(`${apiBase}${path}`, { ...options, headers, cache: "no-store" });
  const responseText = await response.text();
  let payload: unknown = {};
  if (responseText) {
    try {
      payload = JSON.parse(responseText);
    } catch {
      if (response.ok) throw new Error("Server returned an invalid JSON response.");
    }
  }
  if (!response.ok) {
    const data = payload as ApiError;
    const detail = Array.isArray(data.detail) ? data.detail.join(" ") : data.detail;
    throw new Error(typeof detail === "string" ? detail : `Ombi limekataa (HTTP ${response.status}).`);
  }
  return payload as T;
}

export function register(input: { username: string; email: string; password: string }) {
  return request<AuthSession>("/api/v1/auth/register/", { method: "POST", body: JSON.stringify(input) });
}
export function login(input: { username: string; password: string }) {
  return request<{ token: string }>("/api/v1/auth/token/", { method: "POST", body: JSON.stringify(input) });
}
export function logout(token: string) {
  return request<void>("/api/v1/auth/logout/", { method: "POST" }, token);
}
export function getWallet(token: string) { return request<Wallet>("/api/v1/wallet/", {}, token); }
export function getTransfers(token: string) { return request<Transfer[]>("/api/v1/transfers/", {}, token); }
export function sendSandboxTransfer(token: string, input: { recipient_account: string; amount: string; narration?: string }, idempotencyKey: string) {
  return request<{ transfer: Transfer; created: boolean; mode: "sandbox" }>("/api/v1/transfers/", { method: "POST", headers: { "Idempotency-Key": idempotencyKey }, body: JSON.stringify(input) }, token);
}


export async function getWalletStatement(token: string): Promise<Blob> {
  const apiBase = getApiBase();
  if (!apiBase) throw new Error("API URL haijawekwa. Weka NEXT_PUBLIC_SAUTI_PAY_API_URL.");
  const response = await fetch(`${apiBase}/api/v1/transfers/export/`, {
    headers: {
      Accept: "text/csv",
      Authorization: `Token ${token}`,
    },
    cache: "no-store",
  });
  if (!response.ok) {
    let detail = `Imeshindikana kupakua taarifa (HTTP ${response.status}).`;
    try {
      const payload = await response.json() as ApiError;
      const message = Array.isArray(payload.detail) ? payload.detail.join(" ") : payload.detail;
      if (typeof message === "string") detail = message;
    } catch {
      // Keep the safe status-based message when the API error is not JSON.
    }
    throw new Error(detail);
  }
  return response.blob();
}
