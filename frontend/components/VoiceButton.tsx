"use client";
import { useEffect, useRef, useState } from "react";
import { createRecognizer, speechSupported } from "@/lib/speech";
import { useLang } from "./LangProvider";
import { t, langToBcp47 } from "@/lib/i18n";
import { api } from "@/lib/api";

export function VoiceButton({ onText, onAudio }: { onText: (text: string) => void; onAudio?: (audio: Blob) => void }) {
  const { lang } = useLang();
  const s = t(lang);
  const [listening, setListening] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const recRef = useRef<ReturnType<typeof createRecognizer>>(null);

  // Compute support only after mount so server and first client render match
  // (avoids a hydration mismatch — window is absent during SSR).
  const [supported, setSupported] = useState(true);
  const [sarvamLive, setSarvamLive] = useState(false);
  const [recording, setRecording] = useState(false);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => setSupported(speechSupported()), []);
  useEffect(() => { api.voiceStatus().then((v) => setSarvamLive(v.sarvam === "live")).catch(() => {}); }, []);

  useEffect(() => () => {
    if (timerRef.current) clearTimeout(timerRef.current);
    recorderRef.current?.stop();
    streamRef.current?.getTracks().forEach((track) => track.stop());
  }, []);

  const toggleSarvam = async () => {
    if (recording) {
      if (timerRef.current) clearTimeout(timerRef.current);
      recorderRef.current?.stop(); setRecording(false); return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder; chunksRef.current = [];
      recorder.ondataavailable = (event) => { if (event.data.size) chunksRef.current.push(event.data); };
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        stream.getTracks().forEach((track) => track.stop());
        if (blob.size) onAudio?.(blob);
      };
      recorder.start(); setRecording(true); setErr(null);
      timerRef.current = setTimeout(() => {
        if (recorder.state === "recording") { recorder.stop(); setRecording(false); setErr(lang === "hi" ? "रिकॉर्डिंग भेजी जा रही है।" : "Sending recording."); }
      }, 25000);
    } catch {
      setErr(lang === "hi" ? "माइक की अनुमति दें और फिर कोशिश करें।" : "Allow microphone access and try again.");
    }
  };

  const toggle = () => {
    if (sarvamLive && typeof MediaRecorder !== "undefined") {
      void toggleSarvam(); return;
    }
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
          (listening || recording) ? "animate-pulse bg-red-500 text-white" : "bg-brand-600 text-white hover:bg-brand-700"
        }`}
        aria-label={listening || recording ? s.listening : s.startVoice}
        title={supported ? s.startVoice : "Voice not supported"}
      >
        {listening || recording ? "⏹" : "🎤"}
      </button>
      <span className="text-xs text-brand-900/60">
        {listening || recording ? s.listening : s.startVoice}
      </span>
      {sarvamLive && <span className="text-[10px] text-[#17733e]">Sarvam · 25s</span>}
      {err && <span className="text-xs text-red-600">{err}</span>}
      {!supported && (
        <span className="text-[11px] text-brand-900/50">Chrome/Edge needed for voice</span>
      )}
    </div>
  );
}
