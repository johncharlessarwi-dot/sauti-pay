"use client";

import Link from "next/link";
import { useState } from "react";
import type { FormEvent } from "react";
import { getTransfers, getWallet, login, logout, register, sendSandboxTransfer, type Transfer, type Wallet } from "@/lib/api";

type Session = { token: string; username: string };

export default function AccountPage() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [session, setSession] = useState<Session | null>(null);
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [history, setHistory] = useState<Transfer[]>([]);
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [recipient, setRecipient] = useState("");
  const [amount, setAmount] = useState("");
  const [narration, setNarration] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  async function refresh(token: string) {
    const [nextWallet, nextHistory] = await Promise.all([getWallet(token), getTransfers(token)]);
    setWallet(nextWallet);
    setHistory(nextHistory);
  }

  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setNotice("");
    try {
      if (mode === "register") {
        const created = await register({ username, email, password });
        setSession({ token: created.token, username: created.user.username });
        setWallet(created.wallet); setHistory([]);
      } else {
        const result = await login({ username, password });
        await refresh(result.token);
        setSession({ token: result.token, username });
      }
      setPassword("");
      setNotice("Umeingia kwenye akaunti ya majaribio. Hakuna fedha halisi.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Imeshindikana kuwasiliana na API.");
    } finally { setBusy(false); }
  }

  async function transfer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session) return;
    const value = Number(amount);
    if (!recipient.trim() || !Number.isFinite(value) || value <= 0) {
      setNotice("Weka namba ya akaunti na kiasi sahihi."); return;
    }
    const approved = window.confirm(`THIBITISHA UHAMISHO WA MAJARIBIO\n\nKwenda: ${recipient}\nKiasi: TZS ${value.toLocaleString("en-US")}\nMaelezo: ${narration || "-"}\n\nHakuna fedha halisi zitakazotumwa.`);
    if (!approved) return;
    setBusy(true); setNotice("");
    try {
      await sendSandboxTransfer(session.token, { recipient_account: recipient.trim(), amount: value.toFixed(2), narration }, crypto.randomUUID());
      await refresh(session.token);
      setRecipient(""); setAmount(""); setNarration("");
      setNotice("Uhamisho wa majaribio umekamilika.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Uhamisho umeshindikana.");
    } finally { setBusy(false); }
  }

  async function signOut() {
    if (!session) return;
    setBusy(true);
    let revoked = false;
    try {
      await logout(session.token);
      revoked = true;
    } catch {
      // Clear the in-memory session even if the API cannot be reached.
    } finally {
      setSession(null); setWallet(null); setHistory([]);
      setBusy(false);
      setNotice(revoked
        ? "Umetoka kwenye akaunti na token imefutwa kwenye seva."
        : "Umetoka kwenye ukurasa huu, lakini seva haikuthibitisha kufutwa kwa token.");
    }
  }

  return <main className="shell" style={{ maxWidth: 920 }}>
    <header className="topbar"><Link className="brand" href="/"><span className="brand-mark">S</span><span>SAUTI <b>PAY</b><small>ACCOUNT SANDBOX</small></span></Link><Link href="/">Rudi mwanzo</Link></header>
    <section className="hero"><div><p className="eyebrow">LIVE API · SANDBOX ONLY</p><h1>Akaunti yako</h1><p className="sub">Usajili, salio na historia kutoka Django API</p></div></section>
    <div className="warning" role="note"><b>MAJARIBIO TU — SI FEDHA HALISI</b><span>Hakuna benki au huduma ya mobile money iliyounganishwa.</span></div>
    {notice && <p className="message" role="status" aria-live="polite">{notice}</p>}
    {!session ? <section className="card" style={{ padding: 28 }}>
      <div className="card-head"><span>{mode === "login" ? "Ingia" : "Fungua akaunti"}</span><span className="chip">API</span></div>
      <div className="top-actions"><button type="button" onClick={() => setMode("login")} aria-pressed={mode === "login"}>Ingia</button><button type="button" onClick={() => setMode("register")} aria-pressed={mode === "register"}>Jisajili</button></div>
      <form onSubmit={authenticate} className="account-form">
        <label htmlFor="account-username">Jina la mtumiaji</label><input id="account-username" autoComplete="username" required value={username} onChange={e => setUsername(e.target.value)} />
        {mode === "register" && <><label htmlFor="account-email">Barua pepe</label><input id="account-email" type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} /></>}
        <label htmlFor="account-password">Nenosiri</label><input id="account-password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} minLength={10} required value={password} onChange={e => setPassword(e.target.value)} />
        <button className="primary" disabled={busy}>{busy ? "Subiri..." : mode === "login" ? "Ingia" : "Jisajili"}</button>
      </form>
      <p className="fine">Token huhifadhiwa kwenye kumbukumbu ya ukurasa huu pekee na hupotea ukifunga au kurefresh ukurasa. Usitumie taarifa halisi.</p>
    </section> : <div className="lower">
      <section className="card" style={{ padding: 24 }}>
        <div className="card-head"><span>Habari, {session.username}</span><button type="button" onClick={signOut} disabled={busy}>{busy ? "Subiri..." : "Toka"}</button></div>
        {wallet ? <><p className="muted">Akaunti: {wallet.account_number}</p><p className="amount">{wallet.currency} {Number(wallet.balance).toLocaleString("en-US", { minimumFractionDigits: 2 })}</p><p className="fine">Hali: {wallet.status ?? "active"} · {wallet.mode}</p></> : <p>Inapakia salio...</p>}
      </section>
      <section className="card" style={{ padding: 24 }}>
        <h2>Tuma fedha za majaribio</h2><form onSubmit={transfer} className="account-form">
          <label htmlFor="recipient-account">Namba ya akaunti ya mpokeaji</label><input id="recipient-account" required value={recipient} onChange={e => setRecipient(e.target.value)} />
          <label htmlFor="transfer-amount">Kiasi (TZS)</label><input id="transfer-amount" type="number" min="0.01" step="0.01" required value={amount} onChange={e => setAmount(e.target.value)} />
          <label htmlFor="transfer-narration">Maelezo (hiari)</label><input id="transfer-narration" maxLength={140} value={narration} onChange={e => setNarration(e.target.value)} />
          <button className="primary" disabled={busy}>{busy ? "Inachakata..." : "Kagua na tuma"}</button>
        </form>
      </section>
      <section className="card" style={{ padding: 24 }}>
        <div className="card-head"><h2>Historia ya miamala</h2><button type="button" disabled={busy} onClick={() => refresh(session.token).catch(e => setNotice(e.message))}>Sasisha</button></div>
        {history.length ? <ul>{history.map(item => <li key={item.id}><span className="transaction-description"><b>{item.reference}</b><small>{item.sender_account} → {item.recipient_account} · {new Date(item.created_at).toLocaleString()}</small></span><strong>TZS {Number(item.amount).toLocaleString("en-US", { minimumFractionDigits: 2 })}</strong></li>)}</ul> : <p className="muted">Hakuna miamala iliyorekodiwa kwenye akaunti hii.</p>}
      </section>
    </div>}
    <footer><span>SAUTI PAY · SANDBOX</span><span>Usalama na uthibitisho wa mtumiaji</span></footer>
  </main>;
}
