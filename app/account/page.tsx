"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { getTransfers, getWallet, getWalletStatement, login, logout, register, sendSandboxTransfer, type Transfer, type Wallet } from "@/lib/api";
import { parseVoiceCommand } from "@/lib/voice-commands";

type Session = { token: string; username: string };
type SpeechResultEvent = { results: ArrayLike<ArrayLike<{ transcript: string }>> };
type SpeechRecognitionLike = {
  lang: string;
  interimResults: boolean;
  onresult: ((event: SpeechResultEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
};
type SpeechWindow = Window & {
  SpeechRecognition?: new () => SpeechRecognitionLike;
  webkitSpeechRecognition?: new () => SpeechRecognitionLike;
};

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
  const [voiceCommand, setVoiceCommand] = useState("");
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  useEffect(() => () => {
    recognitionRef.current?.stop();
    recognitionRef.current = null;
  }, []);

  async function refresh(token: string) {
    const [nextWallet, nextHistory] = await Promise.all([getWallet(token), getTransfers(token)]);
    setWallet(nextWallet);
    setHistory(nextHistory);
  }

  function speak(text: string) {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "sw-TZ";
    window.speechSynthesis.speak(utterance);
  }

  async function runVoiceCommand(command: string) {
    if (!session) return;
    const intent = parseVoiceCommand(command);
    if (intent.type === "UNKNOWN") {
      const answer = "Sijaelewa amri. Sema angalia salio au onyesha historia.";
      setNotice(answer);
      speak(answer);
      return;
    }

    setBusy(true);
    try {
      if (intent.type === "BALANCE_INQUIRY") {
        const nextWallet = await getWallet(session.token);
        setWallet(nextWallet);
        const answer = `Salio lako la majaribio ni TZS ${Number(nextWallet.balance).toLocaleString("en-TZ", { minimumFractionDigits: 2 })}.`;
        setNotice(answer);
        speak(answer);
      } else {
        const nextHistory = await getTransfers(session.token);
        setHistory(nextHistory);
        const answer = nextHistory.length
          ? `Una miamala ${nextHistory.length} kwenye historia yako.`
          : "Bado huna miamala kwenye historia yako.";
        setNotice(answer);
        speak(answer);
        document.getElementById("api-transfer-history")?.focus();
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Imeshindikana kupata taarifa za akaunti.";
      setNotice(message);
      speak(message);
    } finally {
      setBusy(false);
    }
  }

  function startListening() {
    const speechWindow = window as SpeechWindow;
    const Recognition = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
    if (!Recognition) {
      const message = "Utambuzi wa sauti haupatikani kwenye kivinjari hiki. Andika amri badala yake.";
      setNotice(message);
      speak(message);
      return;
    }

    try {
      const recognition = new Recognition();
      recognitionRef.current = recognition;
      recognition.lang = "sw-TZ";
      recognition.interimResults = false;
      recognition.onresult = event => {
        const transcript = event.results[0]?.[0]?.transcript ?? "";
        setVoiceCommand(transcript);
        void runVoiceCommand(transcript);
      };
      recognition.onerror = () => {
        setListening(false);
        setNotice("Imeshindikana kusikia sauti. Ruhusu matumizi ya kipaza sauti kisha jaribu tena.");
      };
      recognition.onend = () => {
        setListening(false);
        recognitionRef.current = null;
      };
      recognition.start();
      setListening(true);
    } catch {
      setListening(false);
      setNotice("Imeshindikana kuanzisha utambuzi wa sauti.");
    }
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

  async function downloadStatement() {
    if (!session) return;
    setBusy(true);
    setNotice("");
    try {
      const blob = await getWalletStatement(session.token);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "sauti-pay-wallet-statement.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setNotice("Taarifa ya akaunti imepakuliwa.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Imeshindikana kupakua taarifa ya akaunti.");
    } finally {
      setBusy(false);
    }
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
        <div className="card-head"><h2>Amri za sauti</h2><span className="chip">KISWAHILI</span></div>
        <p className="muted">Sema “angalia salio” au “onyesha historia”. Amri hizi husoma taarifa mpya kutoka API.</p>
        <button type="button" onClick={() => listening ? recognitionRef.current?.stop() : startListening()} disabled={busy} aria-pressed={listening}>
          {listening ? "Acha kusikiliza" : "Sikiliza amri"}
        </button>
        <form className="account-form" onSubmit={event => { event.preventDefault(); void runVoiceCommand(voiceCommand); }}>
          <label htmlFor="api-voice-command">Au andika amri</label>
          <input id="api-voice-command" value={voiceCommand} onChange={event => setVoiceCommand(event.target.value)} placeholder="angalia salio" />
          <button type="submit" disabled={busy || !voiceCommand.trim()}>Tekeleza amri</button>
        </form>
      </section>
      <section className="card" style={{ padding: 24 }}>
        <h2>Tuma fedha za majaribio</h2><form onSubmit={transfer} className="account-form">
          <label htmlFor="recipient-account">Namba ya akaunti ya mpokeaji</label><input id="recipient-account" required value={recipient} onChange={e => setRecipient(e.target.value)} />
          <label htmlFor="transfer-amount">Kiasi (TZS)</label><input id="transfer-amount" type="number" min="0.01" step="0.01" required value={amount} onChange={e => setAmount(e.target.value)} />
          <label htmlFor="transfer-narration">Maelezo (hiari)</label><input id="transfer-narration" maxLength={140} value={narration} onChange={e => setNarration(e.target.value)} />
          <button className="primary" disabled={busy}>{busy ? "Inachakata..." : "Kagua na tuma"}</button>
        </form>
      </section>
      <section className="card" id="api-transfer-history" tabIndex={-1} style={{ padding: 24 }}>
        <div className="card-head"><h2>Historia ya miamala</h2><div className="top-actions"><button type="button" disabled={busy} onClick={() => refresh(session.token).catch(e => setNotice(e.message))}>Sasisha</button><button type="button" disabled={busy} onClick={downloadStatement}>Pakua CSV</button></div></div>
        {history.length ? <ul>{history.map(item => <li key={item.id}><span className="transaction-description"><b>{item.reference}</b><small>{item.sender_account} → {item.recipient_account} · {new Date(item.created_at).toLocaleString()}</small></span><strong>TZS {Number(item.amount).toLocaleString("en-US", { minimumFractionDigits: 2 })}</strong></li>)}</ul> : <p className="muted">Hakuna miamala iliyorekodiwa kwenye akaunti hii.</p>}
      </section>
    </div>}
    <footer><span>SAUTI PAY · SANDBOX</span><span>Usalama na uthibitisho wa mtumiaji</span></footer>
  </main>;
}

