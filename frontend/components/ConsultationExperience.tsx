"use client";
import { useEffect, useRef, useState } from "react";
import { api, MessageResponse } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import { t, langToBcp47 } from "@/lib/i18n";
import { VoiceButton } from "@/components/VoiceButton";
import { AdvisoryCard } from "@/components/AdvisoryCard";
import { speak } from "@/lib/speech";
import { AppFrame, PageHeading } from "@/components/AppFrame";
import Link from "next/link";

interface Msg { role: "user" | "saathi"; text: string }

export function ConsultationExperience({ initialSessionId }: { initialSessionId?: string } = {}) {
  const { lang } = useLang();
  const s = t(lang);

  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(initialSessionId ?? null);
  const [resp, setResp] = useState<MessageResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const speakReply = async (text: string) => {
    const language = langToBcp47(lang);
    try {
      const audio = await api.tts(text, language);
      speak(text, language, audio.audio_base64);
    } catch {
      speak(text, language);
    }
  };

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, loading]);

  useEffect(() => {
    if (!initialSessionId) return;
    const raw = localStorage.getItem(`ms_consult_${initialSessionId}`);
    if (!raw) return;
    try {
      const savedState = JSON.parse(raw);
      setMsgs(savedState.msgs ?? []);
      setResp(savedState.resp ?? null);
      setSessionId(initialSessionId);
      setSaved(Boolean(savedState.saved));
    } catch { /* stale local data can be ignored */ }
  }, [initialSessionId]);

  useEffect(() => {
    if (initialSessionId) return;
    const params = new URLSearchParams(window.location.search);
    const crop = params.get("crop"); const village = params.get("village");
    if (crop || village) {
      setInput(lang === "hi"
        ? `मेरे पास ${crop || "फसल"} है${village ? `, ${village} में` : ""}।`
        : `I have ${crop || "a crop"}${village ? ` in ${village}` : ""}.`);
    }
  }, [initialSessionId, lang]);

  const send = async (text: string) => {
    const q = text.trim();
    if (!q) return;
    setError(null);
    setMsgs((m) => [...m, { role: "user", text: q }]);
    setInput("");
    setLoading(true);
    try {
      const r = await api.message(q, sessionId, langToBcp47(lang));
      setSessionId(r.session_id);
      setResp(r);
      const nextMsgs = [...msgs, { role: "user" as const, text: q }, { role: "saathi" as const, text: r.reply }];
      setMsgs(nextMsgs);
      localStorage.setItem(`ms_consult_${r.session_id}`, JSON.stringify({ msgs: nextMsgs, resp: r, saved: false }));
      // Prefer backend Sarvam audio; browser speech remains the no-key fallback.
      void speakReply(r.reply);
    } catch (e) {
      setError(
        lang === "hi"
          ? "सर्वर से जुड़ नहीं पाए। क्या बैकएंड चल रहा है? (http://127.0.0.1:8000)"
          : `Could not reach the server. Check the backend at ${api.base}.`,
      );
    } finally {
      setLoading(false);
    }
  };

  const sendAudio = async (audio: Blob) => {
    setError(null); setLoading(true);
    try {
      const r = await api.voiceAsk(audio, sessionId, langToBcp47(lang));
      if (!r.transcript) {
        setError(lang === "hi" ? "आवाज़ समझ नहीं आई। कृपया फिर बोलें या लिखें।" : "No transcript was returned. Try again or type your message.");
        return;
      }
      const transcript = String(r.transcript);
      setSessionId(r.session_id); setResp(r);
      const nextMsgs = [...msgs, { role: "user" as const, text: transcript }, { role: "saathi" as const, text: r.reply }];
      setMsgs(nextMsgs);
      localStorage.setItem(`ms_consult_${r.session_id}`, JSON.stringify({ msgs: nextMsgs, resp: r, saved: false }));
      if (r.audio_base64) speak(r.reply, langToBcp47(lang), r.audio_base64);
      else void speakReply(r.reply);
    } catch {
      setError(lang === "hi" ? "आवाज़ भेज नहीं पाए। लिखकर पूछें या फिर कोशिश करें।" : "Voice upload failed. Type your question or try again.");
    } finally { setLoading(false); }
  };

  const newConsult = async () => {
    if (sessionId) await api.reset(sessionId).catch(() => {});
    setMsgs([]);
    setResp(null);
    setSessionId(null);
    setSaved(false);
  };

  const saveAdvice = async () => {
    if (!sessionId) return;
    if (saved) return;
    try {
      await api.saveAdvice(sessionId, null, false);
      setSaved(true);
      const raw = localStorage.getItem(`ms_consult_${sessionId}`);
      if (raw) localStorage.setItem(`ms_consult_${sessionId}`, JSON.stringify({ ...JSON.parse(raw), saved: true }));
    } catch {
      setError(lang === "hi" ? "सलाह सहेज नहीं पाए। बैकएंड कनेक्शन जाँचें।" : "Advice could not be saved. Check the backend connection.");
    }
  };

  return (
    <AppFrame>
    <div className="space-y-4 py-4">
      <PageHeading eyebrow={lang === "hi" ? "किसान सलाह" : "FARMER CONSULTATION"} title={s.askCrop} description={lang === "hi" ? "फसल, मात्रा, जगह और भंडारण के बारे में बताएं। आवाज़ या लिखकर पूछें।" : "Tell us your crop, quantity, location and storage. Speak or type."} />

      {/* Conversation */}
      <div className="space-y-3">
        {msgs.length === 0 && (
          <div className="card text-sm text-brand-900/70">
            {lang === "hi"
              ? "बोलकर या लिखकर पूछें — जैसे: “बाराबंकी में 120 क्विंटल आलू, कोल्ड स्टोर में है, आज बेचूँ या रुकूँ?”"
              : "Ask by voice or text — e.g. “120 quintal potato in Barabanki in cold store, sell today or wait?”"}
          </div>
        )}
        {msgs.map((m, i) => (
          <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className="max-w-[85%]">
              <div className={`rounded-2xl px-4 py-2 text-sm ${m.role === "user" ? "bg-brand-600 text-white" : "border border-brand-100 bg-white text-brand-900"}`}>{m.text}</div>
              {m.role === "user" && <button onClick={() => setInput(m.text)} className="mt-1 px-2 text-[11px] font-bold text-[#17733e]">{lang === "hi" ? "यह जानकारी बदलें" : "Edit these details"}</button>}
            </div>
          </div>
        ))}
        {loading && (
          <div role="status" className="card text-sm text-[#68776b]">{lang === "hi" ? "आपकी जानकारी और उपलब्ध मंडी डेटा से सलाह तैयार कर रहे हैं…" : "Preparing advice from your details and available market data…"}</div>
        )}
        <div ref={endRef} />
      </div>

      {/* Advisory card */}
      {resp?.status === "ok" && resp.card && (
        <AdvisoryCard
          card={resp.card}
          onListen={() => { void speakReply(resp.reply); }}
          onSave={saveAdvice}
          onNew={newConsult}
        />
      )}
      {resp?.status === "ok" && resp.card && sessionId && <div className="flex flex-wrap gap-2"><Link className="btn btn-secondary btn-small" href={`/consultation/${sessionId}/analysis`}>{lang === "hi" ? "विश्लेषण देखें" : "View analysis"} ↗</Link><Link className="btn btn-secondary btn-small" href={`/advice/${sessionId}/chat`}>{lang === "hi" ? "आगे सवाल पूछें" : "Ask a follow-up"} ↗</Link><span role="status" className="self-center text-xs text-[#17733e]">{saved ? (lang === "hi" ? "सलाह सहेजी गई" : "Advice saved") : ""}</span></div>}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Input bar */}
      <div className="sticky bottom-16 z-20 md:bottom-4">
        <div className="card flex items-center gap-3">
          <VoiceButton onText={(txt) => send(txt)} onAudio={sendAudio} />
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send(input)}
            placeholder={s.typeHere}
            className="flex-1 rounded-xl border border-brand-200 px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-brand-200"
          />
          <button onClick={() => send(input)} disabled={loading} className="btn-primary">
            {s.send}
          </button>
        </div>
      </div>
    </div>
    </AppFrame>
  );
}

