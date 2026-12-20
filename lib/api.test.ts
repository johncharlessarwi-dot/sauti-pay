import { afterEach, describe, expect, it, vi } from "vitest";
import { getWallet, getWalletStatement, login, logout, register, sendSandboxTransfer } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("SAUTI PAY API client", () => {
  it("rejects clearly when API base URL is missing", async () => {
    vi.stubEnv("NEXT_PUBLIC_SAUTI_PAY_API_URL", "");
    await expect(login({ username: "asha", password: "long-password" })).rejects.toThrow("NEXT_PUBLIC_SAUTI_PAY_API_URL");
  });

  it("sends registration as JSON", async () => {
    vi.stubEnv("NEXT_PUBLIC_SAUTI_PAY_API_URL", "https://api.example.test");
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
      token: "demo-token",
      user: { id: 1, username: "asha", email: "asha@example.test" },
      wallet: { account_number: "SP123", balance: "0.00", currency: "TZS", mode: "sandbox" },
    }), { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);
    await register({ username: "asha", email: "asha@example.test", password: "long-password" });
    expect(fetchMock).toHaveBeenCalledWith("https://api.example.test/api/v1/auth/register/", expect.objectContaining({ method: "POST", cache: "no-store" }));
    expect(new Headers(fetchMock.mock.calls[0][1].headers).get("Content-Type")).toBe("application/json");
  });

  it("attaches token and idempotency key to a sandbox transfer", async () => {
    vi.stubEnv("NEXT_PUBLIC_SAUTI_PAY_API_URL", "https://api.example.test");
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ transfer: {}, created: true, mode: "sandbox" }), { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);
    await sendSandboxTransfer("secret-token", { recipient_account: "SP123", amount: "1000.00" }, "operation-123");
    const headers = new Headers(fetchMock.mock.calls[0][1].headers);
    expect(headers.get("Authorization")).toBe("Token secret-token");
    expect(headers.get("Idempotency-Key")).toBe("operation-123");
  });

  it("sends authenticated logout requests", async () => {
    vi.stubEnv("NEXT_PUBLIC_SAUTI_PAY_API_URL", "https://api.example.test");
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    await logout("session-token");
    expect(fetchMock).toHaveBeenCalledWith("https://api.example.test/api/v1/auth/logout/", expect.objectContaining({ method: "POST" }));
    expect(new Headers(fetchMock.mock.calls[0][1].headers).get("Authorization")).toBe("Token session-token");
  });

  it("rejects malformed JSON from successful API responses", async () => {
    vi.stubEnv("NEXT_PUBLIC_SAUTI_PAY_API_URL", "https://api.example.test");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>proxy error</html>", {
      status: 200,
      headers: { "Content-Type": "text/html" },
    })));
    await expect(getWallet("token")).rejects.toThrow("invalid JSON response");
  });

  it("surfaces API validation errors", async () => {
    vi.stubEnv("NEXT_PUBLIC_SAUTI_PAY_API_URL", "https://api.example.test");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Insufficient funds." }), { status: 400 })));
    await expect(getWallet("token")).rejects.toThrow("Insufficient funds.");
  });
});


describe("wallet statement export", () => {
  it("requests a private CSV with the current API token", async () => {
    vi.stubEnv("NEXT_PUBLIC_SAUTI_PAY_API_URL", "https://api.example.test/");
    const fetchMock = vi.fn().mockResolvedValue(new Response("reference,amount\\nREF-1,100.00", {
      status: 200,
      headers: { "Content-Type": "text/csv; charset=utf-8" },
    }));
    vi.stubGlobal("fetch", fetchMock);

    const statement = await getWalletStatement("wallet-token");

    expect(statement).toBeInstanceOf(Blob);
    expect(await statement.text()).toContain("REF-1");
    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.example.test/api/v1/transfers/export/",
      expect.objectContaining({ cache: "no-store" }),
    );
    const headers = new Headers(fetchMock.mock.calls[0][1].headers);
    expect(headers.get("Accept")).toBe("text/csv");
    expect(headers.get("Authorization")).toBe("Token wallet-token");
  });

  it("surfaces authentication failures for statement downloads", async () => {
    vi.stubEnv("NEXT_PUBLIC_SAUTI_PAY_API_URL", "https://api.example.test");
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Invalid token." }), { status: 401 })));
    await expect(getWalletStatement("expired-token")).rejects.toThrow("Invalid token.");
  });
});
