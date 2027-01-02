"use client";

import { useMemo, useRef, useState } from "react";
import { parseVoiceCommand } from "@/lib/voice-commands";
import { applyDemoTransfer, formatTzs, validateDemoTransfer, type DemoTransaction } from "@/lib/transactions";

type Language = "en" | "sw";
const copy = {
  en: { tagline: "Your voice. Your control.", demo: "SANDBOX DEMO · NO REAL MONEY", balance: "Available demo balance", speak: "Speak a command", listen: "Start listening", stop: "Stop listening", send: "Simulate transfer", recipient: "Recipient name", amount: "Amount (TZS)", history: "Recent activity", prompt: "Try saying “check my balance” or “show history”.", confirm: "Review this simulated transfer?", done: "Demo transfer recorded locally.", unsupported: "Speech recognition is not available in this browser. Use the typed controls.", nav: "Voice navigation", home: "Overview", activity: "Activity", help: "Accessibility", note: "This prototype stores sample activity only in this browser session." },
  sw: { tagline: "Sauti yako. Uamuzi wako.", demo: "MAJARIBIO TU · SI FEDHA HALISI", balance: "Salio la majaribio", speak: "Toa amri kwa sauti", listen: "Anza kusikiliza", stop: "Acha kusikiliza", send: "Jaribu kutuma", recipient: "Jina la mpokeaji", amount: "Kiasi (TZS)", history: "Shughuli za hivi karibuni", prompt: "Jaribu kusema “angalia salio” au “onyesha historia”.", confirm: "Kagua jaribio hili la kutuma fedha?", done: "Jaribio limehifadhiwa kwenye kifaa hiki.", unsupported: "Utambuzi wa sauti haupatikani kwenye kivinjari hiki. Tumia sehemu za kuandika.", nav: "Urambazaji wa sauti", home: "Muhtasari", activity: "Shughuli", help: "Upatikanaji", note: "Mfumo huu huhifadhi data za mfano kwenye kipindi hiki cha kivinjari pekee." }
};

export default function Home() {
  const [language, setLanguage] = useState<Language>("sw");
  const [balance, setBalance] = useState(250000);
  const [balanceVisible, setBalanceVisible] = useState(true);
  const [activityFilter, setActivityFilter] = useState<"all" | "credit" | "debit">("all");
  const [activityQuery, setActivityQuery] = useState("");
  const [recipient, setRecipient] = useState("");
  const [amount, setAmount] = useState("10000");
  const [message, setMessage] = useState("");
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const [transactions, setTransactions] = useState<DemoTransaction[]>([
    { id: "sample-1", kind: "credit", amount: 50000, description: "Sample deposit", createdAt: "Today" },
    { id: "sample-2", kind: "debit", amount: 12000, description: "Sample payment", createdAt: "Yesterday" }
  ]);
  const t = copy[language];
  const SpeechRecognition = typeof window !== "undefined" ? ((window as Window & { SpeechRecognition?: new () => SpeechRecognitionLike; webkitSpeechRecognition?: new () => SpeechRecognitionLike }).SpeechRecognition ?? (window as Window & { webkitSpeechRecognition?: new () => SpeechRecognitionLike }).webkitSpeechRecognition) : undefined;
  const balanceText = useMemo(() => formatTzs(balance), [balance]);
  const visibleTransactions = useMemo(() => transactions.filter((item) => (activityFilter === "all" || item.kind === activityFilter) && item.description.toLowerCase().includes(activityQuery.trim().toLowerCase())), [transactions, activityFilter, activityQuery]);

  function speak(text: string) {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = language === "sw" ? "sw-TZ" : "en-US";
      window.speechSynthesis.speak(utterance);
    }
  }

  function runCommand(command: string) {
    const intent = parseVoiceCommand(command);
    if (intent.type === "BALANCE_INQUIRY") {
      const answer = language === "sw" ? `Salio lako la majaribio ni ${balanceText}` : `Your demo balance is ${balanceText}`;
      setMessage(answer); speak(answer);
    } else if (intent.type === "TRANSACTION_HISTORY") {
      const answer = language === "sw" ? "Unaweza kuona shughuli za majaribio hapa chini." : "Your sample activity is shown below.";
      setMessage(answer); speak(answer);
      document.getElementById("activity")?.focus();
    } else {
      const answer = language === "sw" ? "Sijaelewa. Jaribu kusema angalia salio." : "I did not understand. Try saying check my balance.";
      setMessage(answer); speak(answer);
    }
  }

  function startListening() {
    if (!SpeechRecognition) { setMessage(t.unsupported); speak(t.unsupported); return; }
    try {
      const recognition = new SpeechRecognition();
      recognitionRef.current = recognition;
      recognition.lang = language === "sw" ? "sw-TZ" : "en-US";
      recognition.interimResults = false;
      recognition.onresult = (event) => runCommand(event.results[0][0].transcript);
      recognition.onerror = () => setMessage(t.unsupported);
      recognition.onend = () => { setListening(false); recognitionRef.current = null; };
      recognition.start();
      setListening(true);
    } catch {
      setListening(false);
      setMessage(t.unsupported);
    }
  }

  function exportActivity() {
    const rows = [["Date", "Type", "Description", "Amount (TZS)"], ...visibleTransactions.map((item) => [item.createdAt, item.kind, item.description, String(item.amount)])];
    const csv = rows.map((row) => row.map((value) => '"' + value.replace(/"/g, '""') + '"').join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "sauti-pay-demo-activity.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  function transfer() {
    const value = Number(amount);
    const error = validateDemoTransfer(recipient, value);
    if (error) { setMessage(error); speak(error); return; }
    if (value > balance) { setMessage(language === "sw" ? "Salio halitoshi." : "Insufficient demo balance."); return; }
    const summary = `${recipient.trim()} — ${formatTzs(value)}`;
    if (!window.confirm(`${t.confirm}\n\n${summary}\n\nSANDBOX ONLY — no real money will move.`)) return;
    setBalance((current) => applyDemoTransfer(current, value));
    setTransactions((items) => [{ id: crypto.randomUUID(), kind: "debit", amount: value, description: `Demo transfer to ${recipient.trim()}`, createdAt: new Date().toLocaleString() }, ...items]);
    setMessage(t.done); speak(t.done); setRecipient("");
  }

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="SAUTI PAY home"><span className="brand-mark" aria-hidden="true">S</span><span>SAUTI <b>PAY</b><small>ACCESSIBLE FINANCE DEMO</small></span></a>
        <a href="/account">Akaunti ya API</a>
        <div className="top-actions"><span className="status"><i /> {language === "sw" ? "Hali ya majaribio" : "Demo environment"}</span><label className="sr-only" htmlFor="language">Language</label><select id="language" value={language} onChange={(e) => setLanguage(e.target.value as Language)}><option value="sw">Kiswahili</option><option value="en">English</option></select></div>
      </header>
      <section className="hero">
        <div><p className="eyebrow">VOICE-FIRST · INCLUSIVE BY DESIGN</p><h1>{t.tagline}</h1><p className="sub">SAUTI PAY <span>•</span> {language === "sw" ? "Huduma za miamala zinazotumia sauti" : "Voice-enabled transaction experience"}</p></div>
        <div className="hero-orb" aria-hidden="true"><span>◖</span><i /><i /><i /></div>
      </section>
      <div className="warning" role="note"><span aria-hidden="true">ⓘ</span><b>{t.demo}</b><span>{language === "sw" ? "Hakuna benki au simu inayounganishwa." : "No bank or mobile-money provider is connected."}</span></div>
      <section className="dashboard">
        <article className="balance card">
          <div className="card-head"><span>{t.balance}</span><span className="chip">TZS</span></div>
          <div className="balance-value"><p className="amount">{balanceVisible ? balanceText : "••••••"}</p><button type="button" className="visibility-toggle" onClick={() => setBalanceVisible((value) => !value)} aria-label={balanceVisible ? "Hide demo balance" : "Show demo balance"}>{balanceVisible ? "Ficha salio" : "Onyesha salio"}</button></div><p className="muted">{language === "sw" ? "Salio la mfano — si akaunti halisi" : "Sample funds — not a real account"}</p>
          <div className="balance-footer"><span>● {language === "sw" ? "Taarifa za mfano" : "Sample data"}</span><span>•••• 2048</span></div>
        </article>
        <article className="voice card">
          <div className="card-head"><span>{t.speak}</span><span className="voice-icon" aria-hidden="true">⌁</span></div>
          <p className="muted">{t.prompt}</p>
          <button className="listen" onClick={() => listening ? recognitionRef.current?.stop() : startListening()} aria-pressed={listening}><span aria-hidden="true">🎙</span>{listening ? t.stop : t.listen}</button>
          <div className="typed-command"><label htmlFor="command">{language === "sw" ? "Au andika amri" : "Or type a command"}</label><form onSubmit={(e) => { e.preventDefault(); const input = new FormData(e.currentTarget).get("command"); if (typeof input === "string") runCommand(input); }}><input id="command" name="command" placeholder={language === "sw" ? "angalia salio" : "check my balance"} /><button aria-label="Run command">↗</button></form></div>
          {message && <p className="message" role="status" aria-live="polite">{message}</p>}
        </article>
      </section>
      <section className="lower">
        <article className="transfer card">
          <div className="card-head"><span>{language === "sw" ? "Tuma fedha (majaribio)" : "Send money (demo)"}</span><span className="chip">DEMO</span></div>
          <p className="muted">{language === "sw" ? "Jaza taarifa, kagua, kisha thibitisha." : "Enter details, review, then confirm."}</p>
          <label htmlFor="recipient">{t.recipient}</label><input id="recipient" value={recipient} onChange={(e) => setRecipient(e.target.value)} placeholder="e.g. Asha M." />
          <label htmlFor="amount">{t.amount}</label><input id="amount" inputMode="numeric" type="number" min="1" max="1000000" value={amount} onChange={(e) => setAmount(e.target.value)} />
          <button className="primary" onClick={transfer}>{t.send}<span aria-hidden="true">→</span></button>
          <p className="fine">{language === "sw" ? "Huu ni uigaji wa ndani pekee. Hakuna fedha halisi zinazotumwa." : "Local simulation only. No real funds are transferred."}</p>
        </article>
        <article className="activity card" id="activity" tabIndex={-1}>
          <div className="card-head"><span>{t.history}</span><span className="muted">↗</span></div>
          <div className="activity-tools">
            <label className="sr-only" htmlFor="activity-search">Search activity</label>
            <input id="activity-search" value={activityQuery} onChange={(event) => setActivityQuery(event.target.value)} placeholder={language === "sw" ? "Tafuta shughuli..." : "Search activity..."} />
            <div className="activity-filters" aria-label="Filter activity">
              {(["all", "credit", "debit"] as const).map((filter) => <button key={filter} type="button" aria-pressed={activityFilter === filter} onClick={() => setActivityFilter(filter)}>{filter === "all" ? (language === "sw" ? "Zote" : "All") : filter === "credit" ? (language === "sw" ? "Zilizoingia" : "Credits") : (language === "sw" ? "Zilizotoka" : "Debits")}</button>)}
            </div>
            <div className="activity-filters">
              <button type="button" onClick={exportActivity} disabled={visibleTransactions.length === 0}>{language === "sw" ? "Pakua CSV" : "Export CSV"}</button>
              <button type="button" onClick={() => { if (window.confirm(language === "sw" ? "Futa historia ya majaribio kwenye kipindi hiki?" : "Clear demo activity in this session?")) setTransactions([]); }}>{language === "sw" ? "Futa historia" : "Clear history"}</button>
            </div>
            <p className="fine" role="status">{visibleTransactions.length} / {transactions.length} {language === "sw" ? "shughuli zinaonekana" : "activities shown"}</p>
          </div>
          {visibleTransactions.length ? <ul>{visibleTransactions.map((item) => <li key={item.id}><span className={item.kind === "credit" ? "transaction-icon credit" : "transaction-icon"}>{item.kind === "credit" ? "↓" : "↑"}</span><span className="transaction-description"><b>{item.description}</b><small>{item.createdAt}</small></span><strong className={item.kind === "credit" ? "positive" : ""}>{item.kind === "credit" ? "+" : "−"}{formatTzs(item.amount)}</strong></li>)}</ul> : <div className="empty-activity">{language === "sw" ? "Hakuna shughuli zinazolingana na utafutaji wako." : "No activity matches your search."}</div>}
          <p className="fine">{t.note}</p>
        </article>
      </section>
      <footer><span>Happy New Year 2027 · © 2027 SAUTI PAY · PROTOTYPE</span><span>{t.nav} · {t.home} · {t.activity} · {t.help}</span></footer>
    </main>
  );
}

type SpeechRecognitionLike = {
  lang: string; interimResults: boolean;
  onresult: ((event: { results: { [index: number]: { [index: number]: { transcript: string } } } }) => void) | null;
  onerror: (() => void) | null; onend: (() => void) | null;
  start(): void;
  stop(): void;
};