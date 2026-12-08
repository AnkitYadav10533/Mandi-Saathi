"use client";
import { useEffect, useRef, useState } from "react";
import { createRecognizer, speechSupported } from "@/lib/speech";
import { useLang } from "./LangProvider";
import { t, langToBcp47 } from "@/lib/i18n";

export function VoiceButton({ onText }: { onText: (text: string) => void }) {
  const { lang } = useLang();
  const s = t(lang);
  const [listening, setListening] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const recRef = useRef<ReturnType<typeof createRecognizer>>(null);

  // Compute support only after mount so server and first client render match
  // (avoids a hydration mismatch — window is absent during SSR).
  const [supported, setSupported] = useState(true);
  useEffect(() => setSupported(speechSupported()), []);

  const toggle = () => {
    if (!supported) {
      setErr("इस ब्राउज़र में आवाज़ समर्थित नहीं — कृपया लिखकर पूछें।");
      return;
    }
    if (listening) {
      recRef.current?.stop();
      setListening(false);
      return;
    }
    setErr(null);
    const rec = createRecognizer(
      langToBcp47(lang),
      (text) => onText(text),
      () => setListening(false),
      (e) => {
        setErr(e === "not-allowed" ? "माइक की अनुमति दें।" : "आवाज़ पकड़ नहीं पाए, फिर कोशिश करें।");
        setListening(false);
      },
    );
    recRef.current = rec;
    rec?.start();
    setListening(true);
  };

  return (
    <div className="flex flex-col items-center gap-1">
      <button
        onClick={toggle}
        className={`flex h-16 w-16 items-center justify-center rounded-full text-2xl shadow-md transition ${
          listening ? "animate-pulse bg-red-500 text-white" : "bg-brand-600 text-white hover:bg-brand-700"
        }`}
        aria-label={listening ? s.listening : s.startVoice}
        title={supported ? s.startVoice : "Voice not supported"}
      >
        {listening ? "⏹" : "🎤"}
      </button>
      <span className="text-xs text-brand-900/60">
        {listening ? s.listening : s.startVoice}
      </span>
      {err && <span className="text-xs text-red-600">{err}</span>}
      {!supported && (
        <span className="text-[11px] text-brand-900/50">Chrome/Edge needed for voice</span>
      )}
    </div>
  );
}
