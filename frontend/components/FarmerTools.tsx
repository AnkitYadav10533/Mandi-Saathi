"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { AppFrame, PageHeading } from "@/components/AppFrame";
import { useLang } from "@/components/LangProvider";
import { api } from "@/lib/api";

type Tool = "profit" | "offer" | "storage" | "transport";
const info: Record<Tool, [string, string, string, string]> = {
  profit: ["फसल मुनाफ़ा सिम्युलेटर", "Profit simulator", "आज बेचने और 3, 5 या 7 दिन रुकने के संभावित नतीजे तौलें।", "Compare selling today with supported 3, 5, and 7-day hold scenarios."],
  offer: ["खरीदार का भाव जाँचें", "Buyer offer negotiator", "खरीदार का भाव सबसे अच्छी नज़दीकी मंडी के शुद्ध भाव से मिलाएँ।", "Compare a buyer’s offer with the best nearby mandi net realization."],
  storage: ["भंडारण का हिसाब", "Smart storage optimizer", "किराया और खराबे के बाद रुकना फायदेमंद होगा या नहीं, देखें।", "Check whether waiting makes sense after rent and expected spoilage."],
  transport: ["साझा ढुलाई का अनुमान", "Transport pooling estimate", "वाहन का खर्च मात्रा के अनुपात में बाँटकर संभावित बचत देखें।", "Estimate savings when vehicle cost is shared by crop quantity."],
};
const links: { key: Tool; href: string; icon: string; hi: string; en: string }[] = [
  { key: "profit", href: "/tools/profit-simulator", icon: "₹", hi: "आज बनाम आगे के भाव", en: "Sell now vs later" },
  { key: "offer", href: "/tools/buyer-offer", icon: "⇄", hi: "स्वीकारें, बात करें या मना करें", en: "Accept, negotiate, or reject" },
  { key: "storage", href: "/tools/storage-optimizer", icon: "▤", hi: "किराया, खराबा और बराबरी का भाव", en: "Rent, spoilage, and break-even" },
  { key: "transport", href: "/tools/transport-pooling", icon: "↗", hi: "वाहन खर्च में अपनी हिस्सेदारी", en: "Your share of a vehicle trip" },
];

export function FarmerToolsHome() {
  const { lang } = useLang(); const hi = lang === "hi";
  return <AppFrame><PageHeading eyebrow={hi ? "फसल और बाज़ार के फैसले" : "CROP & MARKET DECISIONS"} title={hi ? "किसान के काम के हिसाब" : "Farmer decision tools"} description={hi ? "हर हिसाब लागत और बताए गए डेटा पर आधारित है।" : "Each estimate shows its costs and the data behind it."} />
    <Link href="/freshness" className="freshness-tool-card surface mb-5 flex flex-wrap items-center justify-between gap-4 p-5 transition-colors hover:border-[#93b99c] sm:p-6"><span className="flex items-center gap-4"><span className="fresh-tool-icon">✿</span><span><b className="block text-lg">{hi?"ताज़गी साथी":"Freshness Saathi"}</b><small className="mt-1 block text-sm text-[#68776b]">{hi?"फ़ोटो से हालत जाँचें और लाइव मंडी विकल्प देखें":"Check crop condition from a photo and compare live mandi options"}</small></span></span><span className="font-bold text-[#17733e]">{hi?"फ़ोटो जाँचें":"Scan photo"} →</span></Link>
    <div className="grid gap-4 md:grid-cols-2">{links.map(item => <Link key={item.key} href={item.href} className="surface group min-h-[185px] p-5 transition-colors hover:border-[#93b99c] sm:p-6"><div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#e7f1e5] text-2xl font-bold text-[#17663a]">{item.icon}</div><h2 className="mt-5 text-xl font-extrabold">{hi ? info[item.key][0] : info[item.key][1]}</h2><p className="mt-2 text-sm leading-6 text-[#68776b]">{hi ? item.hi : item.en}</p></Link>)}</div>
    <Link href="/consultation" className="btn btn-primary mt-6">{hi ? "पूरी फसल सलाह लें" : "Get a full crop recommendation"}</Link>
  </AppFrame>;
}

export function FarmerToolPage({ tool }: { tool: Tool }) {
  const { lang } = useLang(); const hi = lang === "hi";
  const [crop, setCrop] = useState("potato"), [location, setLocation] = useState("Barabanki"), [quantity, setQuantity] = useState("20");
  const [offer, setOffer] = useState(""), [days, setDays] = useState("5"), [rent, setRent] = useState("1"), [spoilage, setSpoilage] = useState("1");
  const [mandi, setMandi] = useState("Lucknow"), [travelDate, setTravelDate] = useState(""), [vehicleCost, setVehicleCost] = useState("6000");
  const [result, setResult] = useState<any>(null), [error, setError] = useState(""), [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  useEffect(() => { setLocation(localStorage.getItem("ms_village") || "Barabanki"); const now = new Date(); setTravelDate([now.getFullYear(), String(now.getMonth()+1).padStart(2,"0"), String(now.getDate()).padStart(2,"0")].join("-")); }, []);

  function participantKey() {
    let key = localStorage.getItem("ms_transport_participant_key");
    if (!key) { key = crypto.randomUUID(); localStorage.setItem("ms_transport_participant_key", key); }
    return key;
  }
  function poolFields() {
    return { crop, mandi, travel_date: travelDate, participant_key: participantKey(), vehicle_cost: Number(vehicleCost) };
  }
  async function refreshPool() {
    setLoading(true); setError("");
    try { setResult(await api.transportPoolSummary(poolFields())); }
    catch { setError(hi ? "साझा समूह की जानकारी नहीं मिली।" : "Could not refresh this pool."); }
    finally { setLoading(false); }
  }
  async function leavePool() {
    setLoading(true); setError("");
    try { await api.leaveTransportPool({ crop, mandi, travel_date: travelDate, participant_key: participantKey() }); setResult(null); setNotice(hi ? "आप साझा ढुलाई समूह से हट गए।" : "You left this transport pool."); }
    catch { setError(hi ? "समूह से हटना संभव नहीं हुआ।" : "Could not leave this pool."); }
    finally { setLoading(false); }
  }

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setLoading(true); setError(""); setResult(null);
    try {
      const base = { crop, location, quantity_q: Number(quantity) };
      const data = tool === "profit" ? await api.profitSimulator(base)
        : tool === "offer" ? await api.buyerOffer({ ...base, offer_per_q: Number(offer) })
        : tool === "storage" ? await api.storageOptimizer({ ...base, days: Number(days), rent_per_q_per_day: Number(rent), spoilage_percent: Number(spoilage) })
        : await api.joinTransportPool({ ...poolFields(), quantity_q: Number(quantity) });
      setResult(data);
      setNotice("");
    } catch { setError(hi ? "हिसाब नहीं खुला। बैकएंड कनेक्शन जाँचें और फिर कोशिश करें।" : "The estimate is unavailable. Check the backend connection and try again."); }
    finally { setLoading(false); }
  }

  return <AppFrame><Link href="/tools" className="mb-4 inline-flex text-sm font-bold text-[#17733e]">← {hi ? "सभी किसान टूल" : "All decision tools"}</Link>
    <PageHeading eyebrow={hi ? "फसल निर्णय टूल" : "FARMER DECISION TOOL"} title={hi ? info[tool][0] : info[tool][1]} description={hi ? info[tool][2] : info[tool][3]} />
    <div className="grid items-start gap-5 xl:grid-cols-[.78fr_1.22fr]">
      <form onSubmit={submit} className="surface space-y-4 p-5 sm:p-6" aria-busy={loading}>
        <Field label={hi ? "फसल" : "Crop"} value={crop} onChange={setCrop} placeholder="potato / आलू" required />
        {tool !== "transport" && <Field label={hi ? "गाँव या ज़िला" : "Village or district"} value={location} onChange={setLocation} placeholder="Barabanki" />}
        <Field label={hi ? "आपकी मात्रा (क्विंटल)" : "Your quantity (quintals)"} value={quantity} onChange={setQuantity} type="number" min="0.1" step="0.1" required />
        {tool === "offer" && <Field label={hi ? "खरीदार का भाव (₹/क्विंटल)" : "Buyer offer (₹/quintal)"} value={offer} onChange={setOffer} type="number" min="0" step="1" required />}
        {tool === "storage" && <>
          <label className="block text-sm font-bold">{hi ? "कितने दिन रखना है" : "Days in storage"}<select className="field mt-2" value={days} onChange={e => setDays(e.target.value)}>{[3,4,5,6,7].map(d => <option key={d} value={d}>{d} {hi ? "दिन" : "days"}</option>)}</select></label>
          <Field label={hi ? "किराया (₹/क्विंटल/दिन)" : "Storage rent (₹/quintal/day)"} value={rent} onChange={setRent} type="number" min="0" step="0.1" required />
          <Field label={hi ? "अनुमानित खराबा (%)" : "Expected spoilage (%)"} value={spoilage} onChange={setSpoilage} type="number" min="0" max="100" step="0.1" required />
        </>}
        {tool === "transport" && <>
          <Field label={hi ? "जाने वाली मंडी" : "Destination mandi"} value={mandi} onChange={setMandi} placeholder="Lucknow" required />
          <Field label={hi ? "यात्रा की तारीख" : "Travel date"} value={travelDate} onChange={setTravelDate} type="date" required />
          <Field label={hi ? "पूरे वाहन का किराया (₹)" : "Total vehicle charge (₹)"} value={vehicleCost} onChange={setVehicleCost} type="number" min="1" step="1" required />
          <p className="rounded-xl bg-[#f6f8f3] p-3 text-xs leading-5 text-[#68776b]">{hi ? "जुड़ने पर फसल, मात्रा, मंडी और तारीख साझा समूह में जोड़े जाएँगे। नाम और फ़ोन नंबर नहीं माँगे जाएँगे।" : "Joining adds your crop, quantity, mandi and date to an anonymous pool. No name or phone number is collected."}</p>
        </>}
        <button type="submit" className="btn btn-primary w-full" disabled={loading}>{loading ? (hi ? "हिसाब लगा रहे हैं…" : "Calculating…") : (tool === "transport" ? (hi ? "साझा यात्रा में जुड़ें" : "Join or update this trip") : (hi ? "हिसाब करें" : "Calculate"))}</button>
      </form>
      <section className="space-y-4" aria-live="polite">
        {error && <div role="alert" className="surface border-[#e6c7b8] p-5 text-sm text-[#9d4a36]">{error}</div>}
        {notice && <div role="status" className="surface p-4 text-sm text-[#17663a]">{notice}</div>}
        {!result && !error && <div className="surface flex min-h-[230px] flex-col justify-center p-6"><div className="text-3xl text-[#17733e]">{tool === "profit" ? "₹" : tool === "offer" ? "⇄" : tool === "storage" ? "▤" : "↗"}</div><h2 className="mt-4 text-lg font-extrabold">{hi ? "अपनी जानकारी भरें" : "Enter your details"}</h2><p className="mt-2 max-w-lg text-sm leading-6 text-[#68776b]">{hi ? "हिसाब करने पर मंडी डेटा और तय लागत नियमों से परिणाम आएगा।" : "Calculate to use mandi data and configured cost rules."}</p></div>}
        {result && <Result tool={tool} data={result} hi={hi} onRefresh={refreshPool} onLeave={leavePool} />}
      </section>
    </div>
  </AppFrame>;
}

function Field({ label, value, onChange, type = "text", min, max, step, placeholder, required = false }: { label: string; value: string; onChange: (value: string) => void; type?: string; min?: string; max?: string; step?: string; placeholder?: string; required?: boolean }) {
  return <label className="block text-sm font-bold">{label}<input className="field mt-2" type={type} min={min} max={max} step={step} placeholder={placeholder} value={value} onChange={e => onChange(e.target.value)} required={required} /></label>;
}

function Result({ tool, data, hi, onRefresh, onLeave }: { tool: Tool; data: any; hi: boolean; onRefresh: () => void; onLeave: () => void }) {
  if (data.status === "unknown_crop" || data.status === "no_market_data") return <div className="surface p-6"><h2 className="font-extrabold">{hi ? "मंडी रिकॉर्ड नहीं मिला" : "No mandi record found"}</h2><p className="mt-2 text-sm text-[#68776b]">{hi ? "फसल का नाम जाँचें या दूसरी फसल/ज़िला चुनें।" : "Check the crop name or try another crop or district."}</p><Link href="/mandi-bhav" className="mt-4 inline-flex font-bold text-[#17733e]">{hi ? "मंडी भाव खोजें ↗" : "Search mandi prices ↗"}</Link></div>;
  if (tool === "transport") return <TransportResult data={data} hi={hi} onRefresh={onRefresh} onLeave={onLeave} />;
  const source = data.data_source === "agmarknet-live" ? (hi ? "Agmarknet सरकारी डेटा" : "Agmarknet government data") : (hi ? "डेमो डेटा · असली भाव नहीं" : "Demo data · not live prices");
  if (tool === "profit") return <><section className="surface p-5 sm:p-6"><ResultHead title={hi ? "आज बेचने पर" : "Sell today"} source={source} date={data.as_of} /><div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4"><Metric label={hi ? "मंडी" : "Mandi"} value={data.today.mandi} /><Metric label={hi ? "सकल आमदनी" : "Gross revenue"} value={money(data.today.gross_revenue)} /><Metric label={hi ? "कुल खर्च" : "Costs"} value={money(data.today.freight + data.today.mandi_charges)} /><Metric label={hi ? "शुद्ध हाथ में" : "Net realization"} value={money(data.today.net_realization)} strong /></div></section>
    {data.scenarios.map((s: any) => <article key={s.days} className="surface p-5 sm:p-6"><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-lg font-extrabold">{s.days} {hi ? "दिन का विकल्प" : "day option"}</h2><span className="tag">{verdictLabel(s.recommendation.verdict, hi)}</span></div>{s.supported ? <><p className="mt-2 text-sm text-[#68776b]">{hi ? "ऐतिहासिक भाव का अनुमान" : "Historical price estimate"}: {hi ? "कम" : "Lower"} {money(s.forecast.p10)} · {hi ? "बीच" : "Median"} {money(s.forecast.p50)} · {hi ? "ज़्यादा" : "Upper"} {money(s.forecast.p90)}</p><div className="mt-4 grid gap-2 sm:grid-cols-2"><Metric label={hi ? "रोकने पर अनुमानित शुद्ध" : "Expected hold net"} value={money(s.expected_hold_net_total)} strong /><Metric label={hi ? "बेचें/रोकें का अनुमान" : "Estimated split net"} value={money(s.split_expected_net_total)} /></div><CostBreakdown costs={s.holding_costs} hi={hi} /></> : <p className="mt-3 rounded-xl bg-[#fff7e4] p-4 text-sm text-[#765f2d]">{hi ? "इतिहास पर्याप्त नहीं है; आगे के भाव का अनुमान नहीं दिखाया जा रहा।" : "Price history is insufficient; no future price estimate is shown."}</p>}</article>)}<DataNote hi={hi} source={source} date={data.as_of} forecast /></>;
  if (tool === "offer") return <><section className="surface p-5 sm:p-6"><ResultHead title={hi ? "खरीदार का प्रस्ताव" : "Buyer offer"} source={source} date={data.as_of} /><div className="mt-5 flex flex-wrap items-end justify-between gap-4"><div><div className="text-sm text-[#68776b]">{hi ? "फैसला" : "Decision"}</div><div className="mt-1 text-3xl font-extrabold text-[#17663a]">{decisionLabel(data.decision, hi)}</div></div><div className="text-right"><div className="text-sm text-[#68776b]">{hi ? "अंतर / क्विंटल" : "Gap per quintal"}</div><div className="mt-1 text-2xl font-extrabold">{money(data.gap_per_q)}</div></div></div><div className="mt-5 grid gap-3 sm:grid-cols-2"><Metric label={hi ? "खरीदार के पूरे माल का भाव" : "Total buyer offer"} value={money(data.offer_per_q * data.quantity_q)} /><Metric label={hi ? "मंडी में कुल शुद्ध" : "Total best mandi net"} value={money(data.benchmark_net_total)} /><Metric label={hi ? "कम से कम मंडी-जितना भाव" : "Minimum mandi-equivalent offer"} value={money(data.minimum_profitable_per_q) + "/q"} /><Metric label={hi ? "मंडी" : "Mandi"} value={data.benchmark_mandi} /></div><p className="mt-4 rounded-xl bg-[#f6f8f3] p-4 text-sm leading-6 text-[#68776b]">{hi ? "तुलना का न्यूनतम भाव सबसे अच्छी मंडी का खर्च काटकर शुद्ध भाव है। यह माना गया है कि खरीदार खेत से माल ले जाएगा।" : data.assumption}</p></section><DataNote hi={hi} source={source} date={data.as_of} /></>;
  return <><section className="surface p-5 sm:p-6"><ResultHead title={hi ? "बेचें बनाम रखें" : "Sell now vs store"} source={source} date={data.as_of} /><div className="mt-5 grid gap-3 sm:grid-cols-2"><Metric label={hi ? "आज का शुद्ध" : "Net if sold today"} value={money(data.today_net_total)} /><Metric label={hi ? "रोकने पर अनुमानित शुद्ध" : "Expected net after storage"} value={data.expected_hold_net_total == null ? (hi ? "अनुमान उपलब्ध नहीं" : "Not available") : money(data.expected_hold_net_total)} strong /><Metric label={hi ? "बराबरी के लिए आगे का मंडी भाव" : "Break-even future mandi price"} value={data.break_even_mandi_price_per_q == null ? "—" : money(data.break_even_mandi_price_per_q) + "/q"} /><Metric label={hi ? "फैसला इंजन" : "Decision engine"} value={verdictLabel(data.recommendation.verdict, hi)} /></div>{data.holding_costs && <CostBreakdown costs={data.holding_costs} hi={hi} />}{data.expected_hold_net_total == null && <p className="mt-4 rounded-xl bg-[#fff7e4] p-4 text-sm text-[#765f2d]">{hi ? "भाव का इतिहास कम है। इसलिए रुकने का अनुमान नहीं दिया गया है।" : "Price history is insufficient, so no hold estimate is available."}</p>}</section><DataNote hi={hi} source={source} date={data.as_of} forecast /></>;
}

function CostBreakdown({ costs, hi }: { costs: any; hi: boolean }) {
  const rows = [[hi ? "किराया" : "Rent", costs.storage_rent], [hi ? "खराबा" : "Spoilage", costs.spoilage_loss], [hi ? "भाड़ा" : "Freight", costs.freight], [hi ? "मंडी शुल्क" : "Mandi charges", costs.mandi_charges]];
  return <div className="mt-4 rounded-xl bg-[#f6f8f3] p-4"><h3 className="font-bold">{hi ? "रखने का खर्च" : "Storage cost breakdown"}</h3><div className="mt-3 grid grid-cols-2 gap-2 text-sm">{rows.map(([label, value]) => <div key={String(label)} className="contents"><span>{label}</span><b className="text-right">{money(Number(value))}</b></div>)}</div></div>;
}
function TransportResult({ data, hi, onRefresh, onLeave }: { data: any; hi: boolean; onRefresh: () => void; onLeave: () => void }) {
  if (data.status === "not_joined") return <section className="surface p-5 text-sm text-[#68776b]">{hi ? "इस तारीख और मंडी का समूह उपलब्ध नहीं है।" : "You are not in this pool."}</section>;
  const waiting = data.status === "waiting_for_farmers";
  return <section className="surface p-5 sm:p-6"><div className="flex flex-wrap items-center justify-between gap-3"><div><div className="eyebrow">{hi ? "एक ही मंडी और तारीख का समूह" : "MATCHED BY MANDI & DATE"}</div><h2 className="mt-1 text-lg font-extrabold">{data.mandi} · {data.travel_date}</h2></div><span className="tag">{waiting ? (hi ? "और किसानों की प्रतीक्षा" : "Waiting for others") : (hi ? "किसान समूह मिल गया" : "Pool matched")}</span></div><div className="mt-5 grid gap-3 sm:grid-cols-2"><Metric label={hi ? "समूह में किसान" : "Farmers in pool"} value={data.participants} /><Metric label={hi ? "कुल मात्रा" : "Combined quantity"} value={data.total_quantity_q + (hi ? " क्विंटल" : " quintals")} /><Metric label={hi ? "पूरे वाहन का किराया" : "Total vehicle charge"} value={money(data.vehicle_cost)} /><Metric label={hi ? "आपकी अकेले की लागत" : "Solo trip cost"} value={money(data.solo_cost)} /><Metric label={hi ? "आपकी बाँटी लागत" : "Your pooled share"} value={money(data.our_pooled_cost)} strong /><Metric label={hi ? "आपकी अनुमानित बचत" : "Estimated savings"} value={money(data.our_savings)} strong /></div><p className="mt-4 rounded-xl bg-[#fff7e4] p-4 text-sm leading-6 text-[#765f2d]">{hi ? "यह समूह फसल, मंडी और तारीख से मेल खाता है। केवल कुल मात्रा और किसान संख्या दिखाई जाती है; नाम और संपर्क जानकारी नहीं। यात्रा आपस में तय करें।" : data.privacy + " Coordinate the trip directly; contact details are not shared by the app."}</p><div className="mt-4 flex flex-wrap gap-2"><button onClick={onRefresh} className="btn btn-secondary btn-small">{hi ? "समूह ताज़ा करें" : "Refresh pool"}</button><button onClick={onLeave} className="btn btn-secondary btn-small">{hi ? "समूह छोड़ें" : "Leave pool"}</button></div></section>;
}
function ResultHead({ title, source, date }: { title: string; source: string; date: string }) { const demo = source.includes("Demo") || source.includes("डेमो"); return <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-lg font-extrabold">{title}</h2><p className="mt-1 text-xs text-[#68776b]">{date}</p></div><span className={"tag " + (demo ? "tag-demo" : "tag-live")}>{source}</span></div>; }
function DataNote({ hi, source, date, forecast = false }: { hi: boolean; source: string; date: string; forecast?: boolean }) { return <p className="rounded-xl border border-[#dce5d9] bg-white p-4 text-xs leading-5 text-[#68776b]">{hi ? "भाव की तारीख: " + date + "। स्रोत: " + source + (forecast ? "। आगे का अनुमान bundled ऐतिहासिक नमूना भावों पर आधारित है, इसकी गारंटी नहीं।" : "।") : "Price date: " + date + ". Source: " + source + (forecast ? ". Forecast uses bundled sample history and is not guaranteed." : ".")}</p>; }
function Metric({ label, value, strong = false }: { label: string; value: string | number; strong?: boolean }) { return <div className="rounded-xl bg-[#f6f8f3] p-3"><div className="text-xs leading-5 text-[#728074]">{label}</div><div className={"mt-1 break-words " + (strong ? "text-lg font-extrabold text-[#17663a]" : "font-bold")}>{value}</div></div>; }
function money(v: number | null | undefined) { return v == null || Number.isNaN(Number(v)) ? "—" : "₹" + Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 }); }
function verdictLabel(value: string, hi: boolean) { if (!hi) return value; return ({ SELL: "आज बेचें", HOLD: "रोकें", SPLIT: "कुछ बेचें, कुछ रोकें", INSUFFICIENT_DATA: "डेटा कम है" } as Record<string, string>)[value] || value; }
function decisionLabel(value: string, hi: boolean) { if (!hi) return value; return ({ ACCEPT: "स्वीकारें", NEGOTIATE: "बात करें", REJECT: "मना करें" } as Record<string, string>)[value] || value; }
