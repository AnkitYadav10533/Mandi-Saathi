"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { supabase } from "@/lib/supabase";
import { useLang } from "@/components/LangProvider";

function AuthShell({ children }: { children: React.ReactNode }) {
  const { lang } = useLang();
  const hi = lang === "hi";
  return <div className="page-wrap auth-layout">
    <section className="auth-story">
      <Link href="/" className="auth-brand"><span className="auth-mark">🌾</span><span>KrishiSetu<br/><b>Mandi Saathi</b></span></Link>
      <div className="auth-story-copy"><span className="auth-kicker">{hi ? "किसान का डिजिटल साथी" : "A clearer way to farm"}</span>
        <h1>{hi ? "आपकी खेती, आपका फैसला" : "Your farm. Your decisions."}</h1>
        <p>{hi ? "मंडी भाव, खेती की सलाह और सरकारी योजनाएँ — एक ही जगह, आसान भाषा में।" : "Mandi prices, practical crop advice and government schemes, in one simple place."}</p>
        <div className="auth-points"><span>✓ {hi ? "सरल हिंदी और आवाज़" : "Simple language and voice"}</span><span>✓ {hi ? "बिना वेबसाइट खाते Telegram पर बात करें" : "Use Telegram without a website account"}</span></div>
      </div>
      <div className="auth-field-art" aria-hidden="true"><span>🌱</span><span>🌾</span><span>☀️</span></div>
      <div className="auth-story-foot">{hi ? "फसल की बात, साफ़ सलाह के साथ।" : "Better information for every harvest."}</div>
    </section>
    <section className="auth-panel">{children}<p className="auth-privacy">🔒 {hi ? "आपकी जानकारी सुरक्षित रहती है। कभी भी मदद लें।" : "Your account is protected. You can get help anytime."} <Link href="/help">{hi ? "मदद" : "Help"}</Link></p></section>
  </div>;
}

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { lang } = useLang();
  const hi = lang === "hi";
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { if (!supabase) setError(hi ? "लॉग इन सेवा सेट नहीं है। कृपया मदद से संपर्क करें।" : "Sign-in is not configured. Please contact support."); }, [hi]);

  async function submit(e: FormEvent) {
    e.preventDefault(); setError(""); setNotice("");
    if (!supabase) return;
    setBusy(true);
    try {
      if (mode === "register") {
        const { data, error: authError } = await supabase.auth.signUp({
          email: email.trim(), password,
          options: { data: { full_name: name.trim() }, emailRedirectTo: `${window.location.origin}/auth/continue` },
        });
        if (authError) throw authError;
        if (data.session) router.push("/auth/continue");
        else setNotice(hi ? "ईमेल पर आया पुष्टि लिंक खोलें। पुष्टि के बाद आप वेबसाइट या Telegram चुन सकेंगे।" : "Open the confirmation link in your email. After confirming, choose the website or Telegram.");
      } else {
        const { error: authError } = await supabase.auth.signInWithPassword({ email: email.trim(), password });
        if (authError) throw authError;
        router.push("/auth/continue");
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : "";
      setError(message || (hi ? "अभी लॉग इन नहीं हो पाया। जानकारी जाँचें और फिर कोशिश करें।" : "We couldn't sign you in. Check your details and try again."));
    } finally { setBusy(false); }
  }

  return <AuthShell><div className="auth-card">
    <span className="auth-kicker">{mode === "login" ? (hi ? "वापसी पर स्वागत है" : "WELCOME BACK") : (hi ? "शुरू करें" : "GET STARTED")}</span>
    <h2>{mode === "login" ? (hi ? "लॉग इन करें" : "Sign in to your account") : (hi ? "अपना खाता बनाएँ" : "Create your account")}</h2>
    <p className="auth-intro">{mode === "login" ? (hi ? "अपनी सहेजी सलाह और खेती की जानकारी खोलें।" : "Pick up where you left off and see your saved advice.") : (hi ? "बस ईमेल और पासवर्ड से शुरू करें।" : "Start with your email and a password. It only takes a moment.")}</p>
    <div className="auth-tabs"><Link className={mode === "login" ? "selected" : ""} href="/login">{hi ? "लॉग इन" : "Sign in"}</Link><Link className={mode === "register" ? "selected" : ""} href="/register">{hi ? "नया खाता" : "Create account"}</Link></div>
    <form onSubmit={submit}>
      {mode === "register" && <label className="auth-label">{hi ? "नाम (वैकल्पिक)" : "Name (optional)"}<input className="field" autoComplete="name" value={name} onChange={e=>setName(e.target.value)} placeholder={hi ? "आपको किस नाम से बुलाएँ?" : "What should we call you?"}/></label>}
      <label className="auth-label">{hi ? "ईमेल" : "Email address"}<input required className="field" type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com"/></label>
      <label className="auth-label">{hi ? "पासवर्ड" : "Password"}<input required minLength={6} className="field" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} value={password} onChange={e=>setPassword(e.target.value)} placeholder={hi ? "कम से कम 6 अक्षर" : "At least 6 characters"}/></label>
      {error && <p role="alert" className="auth-error">{error}</p>}{notice && <p role="status" className="auth-notice">{notice}</p>}
      <button className="btn btn-primary auth-submit" disabled={busy || !supabase}>{busy ? (hi ? "कृपया प्रतीक्षा करें…" : "Please wait…") : mode === "login" ? (hi ? "लॉग इन करें" : "Sign in") : (hi ? "खाता बनाएँ" : "Create account")} <span aria-hidden="true">→</span></button>
    </form>
    <div className="auth-divider"><span>{hi ? "या सीधे शुरू करें" : "or start right away"}</span></div>
    <Link className="btn btn-secondary auth-telegram" href="https://t.me/Mandi_saathi_bot?start=start"> <span>✈</span>{hi ? "Telegram पर किसान सहायक खोलें" : "Continue with Telegram"}</Link>
    <p className="auth-no-account">{hi ? "Telegram इस्तेमाल करने के लिए वेबसाइट खाता ज़रूरी नहीं है।" : "No website account is needed to use the Telegram bot."}</p>
  </div></AuthShell>;
}

export function WorkspaceChoice() {
  const { lang } = useLang(); const hi = lang === "hi"; const router = useRouter();
  const [consent, setConsent] = useState(false); const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  useEffect(() => { if (supabase) supabase.auth.getSession().then(({data}) => { if (!data.session) router.replace("/login"); }); else router.replace("/login"); }, [router]);
  async function openTelegram() {
    if (!supabase || !consent) return;
    setBusy(true); setError("");
    try {
      const { data: { session } } = await supabase.auth.getSession();
      if (!session) { router.replace("/login"); return; }
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8010"}/api/telegram/start-link`, {
        method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${session.access_token}` }, body: JSON.stringify({consent: true}),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || "Telegram linking is unavailable.");
      window.location.assign(body.url);
    } catch (err) { setError(err instanceof Error ? err.message : (hi ? "Telegram अभी नहीं खुल पाया।" : "Telegram couldn't be opened right now.")); setBusy(false); }
  }
  return <AuthShell><div className="auth-card choice-card">
    <span className="auth-kicker">{hi ? "आप तैयार हैं" : "YOU’RE SIGNED IN"}</span><h2>{hi ? "अब कैसे आगे बढ़ें?" : "How would you like to continue?"}</h2>
    <p className="auth-intro">{hi ? "अपनी खेती की सलाह यहाँ लें या Telegram में बात शुरू करें।" : "Use your farmer workspace here, or continue the conversation in Telegram."}</p>
    <Link className="choice-option" href="/dashboard"><span className="choice-icon">⌂</span><span><b>{hi ? "वेबसाइट पर जाएँ" : "Open my website"}<small>{hi ? "डैशबोर्ड, मंडी भाव और सहेजी सलाह" : "Dashboard, mandi prices and saved advice"}</small></b><span>→</span></span></Link>
    <div className="choice-option telegram-option"><span className="choice-icon">✈</span><span><b>{hi ? "Telegram पर जारी रखें" : "Continue in Telegram"}<small>{hi ? "आपकी बातचीत Telegram में खुलेगी" : "Your conversation will open in the Telegram bot"}</small></b><span>→</span></span>
      <label className="link-consent"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>{hi ? "मैं सहमत हूँ कि मेरी Telegram प्रोफ़ाइल इस वेबसाइट खाते से जोड़ी जाए।" : "I consent to linking my Telegram profile with this website account."}</label>
      <button onClick={openTelegram} disabled={!consent || busy} className="btn btn-primary auth-submit">{busy ? (hi ? "Telegram खोल रहे हैं…" : "Opening Telegram…") : (hi ? "एक बार जोड़कर Telegram खोलें" : "Link account & open Telegram")} →</button>
    </div>
    {error && <p className="auth-error" role="alert">{error}</p>}
    <p className="auth-no-account">{hi ? "जोड़ने के लिए सुरक्षित, एक बार उपयोग होने वाला लिंक बनाया जाएगा। नाम या फ़ोन से अपने आप मेल नहीं किया जाएगा।" : "A secure, one-time link will connect the accounts. We never match by name or phone."}</p>
  </div></AuthShell>;
}
