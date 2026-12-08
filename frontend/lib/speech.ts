// Free browser speech: Web Speech API (SpeechRecognition + speechSynthesis).
// No API key, no cost. Works in Chrome/Edge. Falls back gracefully elsewhere.

export function speechSupported(): boolean {
  if (typeof window === "undefined") return false;
  return !!(
    (window as any).SpeechRecognition ||
    (window as any).webkitSpeechRecognition
  );
}

export function ttsSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export interface Recognizer {
  start: () => void;
  stop: () => void;
}

export function createRecognizer(
  lang: string,
  onResult: (text: string) => void,
  onEnd: () => void,
  onError?: (err: string) => void,
): Recognizer | null {
  if (typeof window === "undefined") return null;
  const SR =
    (window as any).SpeechRecognition ||
    (window as any).webkitSpeechRecognition;
  if (!SR) return null;
  const rec = new SR();
  rec.lang = lang;
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  rec.continuous = false;
  rec.onresult = (e: any) => {
    const text = e.results[0][0].transcript as string;
    onResult(text);
  };
  rec.onerror = (e: any) => onError?.(e.error || "speech-error");
  rec.onend = () => onEnd();
  return { start: () => rec.start(), stop: () => rec.stop() };
}

// Speak text. Prefers Sarvam audio (base64 wav) when provided, else browser TTS.
export function speak(text: string, lang: string, sarvamAudioBase64?: string | null) {
  if (typeof window !== "undefined" && window.localStorage.getItem("ms_voice") === "off") return;
  if (sarvamAudioBase64) {
    try {
      const audio = new Audio("data:audio/wav;base64," + sarvamAudioBase64);
      audio.play();
      return;
    } catch {
      /* fall through to browser TTS */
    }
  }
  if (!ttsSupported()) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = lang;
  const configuredRate = typeof window === "undefined" ? null : window.localStorage.getItem("ms_rate");
  u.rate = configuredRate ? Number(configuredRate) : 0.95;
  const voices = window.speechSynthesis.getVoices();
  const match = voices.find((v) => v.lang === lang || v.lang.startsWith(lang.split("-")[0]));
  if (match) u.voice = match;
  window.speechSynthesis.speak(u);
}
