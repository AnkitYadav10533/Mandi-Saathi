// Thin client for the Mandi Saathi backend.
const BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

export type Verdict = "SELL" | "HOLD" | "SPLIT" | "INSUFFICIENT_DATA";

export interface MandiRow {
  mandi: string;
  district: string;
  modal_price: number;
  min_price?: number;
  max_price?: number;
  price_date: string;
  distance_km: number | null;
  net_per_q?: number;
  freight_per_q?: number;
  mandi_charge_per_q?: number;
}

export interface AdvisoryCard {
  crop: string;
  crop_label: string;
  quantity_quintal: number;
  village: string | null;
  verdict: Verdict;
  confidence: string;
  best_mandi: string | null;
  best_district: string | null;
  modal_price: number | null;
  net_per_quintal: number | null;
  net_total: number | null;
  sell_quantity_quintal: number;
  hold_quantity_quintal: number;
  forecast: {
    horizon_days: number; p10: number; p50: number; p90: number;
    method: string; history_days_available: number; history_window: number;
  } | null;
  mandi_comparison: MandiRow[];
  reasons: string[];
  assumptions: string[];
  limitations: string[];
  recheck_in_days: number | null;
  as_of: string | null;
  data_source: string;
  schemes: { schemes: Scheme[]; kisan_call_centre: string; note: string | null };
}

export interface Scheme {
  id: string; name: string; name_en: string; crops: string[];
  description: string; eligibility: string; benefit: string;
  documents: string[]; process: string; procurement_window?: string | null;
  deadline: string | null; official_source: string; source_note: string;
  verification_status: string; last_verified: string;
}

export interface MessageResponse {
  session_id: string;
  status: "ok" | "need_more";
  reply: string;
  ask_field?: string | null;
  card?: AdvisoryCard | null;
  spoken_provider?: string;
  data_source?: string;
  is_demo_data?: boolean;
  intent?: Record<string, unknown>;
  progress: string[];
}

async function jpost<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`${path} -> ${r.status}`);
  return r.json();
}

async function jget<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) throw new Error(`${path} -> ${r.status}`);
  return r.json();
}

export const api = {
  base: BASE,
  health: () => jget<any>("/api/health"),
  message: (text: string, session_id?: string | null, language_code = "hi-IN") =>
    jpost<MessageResponse>("/api/conversation/message", {
      text, session_id, language_code,
    }),
  reset: (session_id: string) =>
    jpost<any>("/api/conversation/reset", { session_id }),
  prices: (crop: string, village = "", limit = 10, quantity_quintal = 1) =>
    jget<any>(`/api/mandi/prices?crop=${encodeURIComponent(crop)}&village=${encodeURIComponent(village)}&limit=${limit}&quantity_quintal=${quantity_quintal}`),
  crops: () => jget<any>("/api/mandi/crops"),
  markets: () => jget<{ markets: { name: string; district: string }[] }>("/api/mandi/markets"),
  mandiBoard: (mandi: string, village = "", month = 0, quantity_quintal = 1) =>
    jget<any>(`/api/mandi/board?mandi=${encodeURIComponent(mandi)}&village=${encodeURIComponent(village)}&month=${month}&quantity_quintal=${quantity_quintal}`),
  schemes: (crop: string, district?: string) =>
    jget<any>(`/api/schemes?crop=${encodeURIComponent(crop)}${district ? `&district=${encodeURIComponent(district)}` : ""}`),
  saveAdvice: (session_id: string, phone: string | null, consent: boolean) =>
    jpost<any>("/api/advice/save", { session_id, phone, consent }),
  listAdvice: (session_id?: string) =>
    jget<any>(`/api/advice${session_id ? `?session_id=${session_id}` : ""}`),
  profitSimulator: (body: { crop: string; location: string; quantity_q: number }) =>
    jpost<any>("/api/tools/profit-simulator", body),
  buyerOffer: (body: { crop: string; location: string; quantity_q: number; offer_per_q: number }) =>
    jpost<any>("/api/tools/buyer-offer", body),
  storageOptimizer: (body: { crop: string; location: string; quantity_q: number; days: number; rent_per_q_per_day: number; spoilage_percent: number }) =>
    jpost<any>("/api/tools/storage-optimizer", body),
  joinTransportPool: (body: { crop: string; mandi: string; travel_date: string; participant_key: string; quantity_q: number; vehicle_cost: number }) =>
    jpost<any>("/api/tools/transport-pooling/join", body),
  transportPoolSummary: (body: { crop: string; mandi: string; travel_date: string; participant_key: string; vehicle_cost: number }) =>
    jpost<any>("/api/tools/transport-pooling/summary", body),
  leaveTransportPool: (body: { crop: string; mandi: string; travel_date: string; participant_key: string }) =>
    jpost<any>("/api/tools/transport-pooling/leave", body),
  // Sarvam TTS (live mode only); demo mode returns audio_base64 = null.
  tts: (text: string, language_code = "hi-IN") =>
    jpost<any>("/api/voice/tts", { text, language_code }),
  voiceStatus: () => jget<{ sarvam: "live" | "demo" }>("/api/voice/status"),
  voiceAsk: async (audio: Blob, session_id?: string | null, language_code = "hi-IN") => {
    const form = new FormData();
    form.append("file", audio, "farmer-voice.webm");
    if (session_id) form.append("session_id", session_id);
    form.append("language_code", language_code);
    const r = await fetch(`${BASE}/api/voice/ask`, { method: "POST", body: form });
    if (!r.ok) throw new Error(`/api/voice/ask -> ${r.status}`);
    return r.json() as Promise<any>;
  },
  freshnessAnalyze: async (form: FormData) => {
    const r = await fetch(`${BASE}/api/freshness/analyze`, { method: "POST", body: form });
    if (!r.ok) throw new Error(`/api/freshness/analyze -> ${r.status}`);
    return r.json() as Promise<any>;
  },
};
