"use client";
import { AdvisoryCard as Card } from "@/lib/api";
import { useLang } from "./LangProvider";
import { t } from "@/lib/i18n";
import { DemoBadge } from "./DemoBadge";

const VERDICT_STYLE: Record<string, string> = {
  SELL: "bg-brand-600 text-white",
  HOLD: "bg-wheat text-brand-900",
  SPLIT: "bg-amber-500 text-white",
  INSUFFICIENT_DATA: "bg-slate-400 text-white",
};

function Money({ v }: { v: number | null | undefined }) {
  if (v === null || v === undefined) return <span>—</span>;
  return <span>₹{v.toLocaleString("en-IN")}</span>;
}

export function AdvisoryCard({
  card,
  onListen,
  onSave,
  onNew,
}: {
  card: Card;
  onListen?: () => void;
  onSave?: () => void;
  onNew?: () => void;
}) {
  const { lang } = useLang();
  const s = t(lang);
  const vlabel = (s.verdict as Record<string, string>)[card.verdict] ?? card.verdict;
  const fc = card.forecast;

  return (
    <div className="card overflow-hidden p-0">
      {/* Verdict banner */}
      <div className={`flex items-center justify-between px-5 py-4 ${VERDICT_STYLE[card.verdict]}`}>
        <div>
          <div className="text-xs uppercase opacity-80">
            {card.crop_label} · {card.quantity_quintal} क्विंटल · {card.village ?? ""}
          </div>
          <div className="text-2xl font-extrabold">{vlabel}</div>
        </div>
        <div className="text-right text-xs opacity-90">
          {s.confidence}: {card.confidence}
        </div>
      </div>

      <div className="space-y-4 p-5">
        <div className="flex flex-wrap items-center gap-2">
          <DemoBadge source={card.data_source} />
          {card.as_of && (
            <span className="chip bg-brand-50 text-brand-700">{s.source}: {card.as_of}</span>
          )}
        </div>

        {/* Net in hand + best mandi */}
        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-xl bg-brand-50 p-3">
            <div className="text-xs text-brand-900/60">{s.bestMandi}</div>
            <div className="text-lg font-bold text-brand-700">{card.best_mandi ?? "—"}</div>
            <div className="text-xs text-brand-900/60">
              {s.netInHand}: <Money v={card.net_per_quintal} />/{s.perQuintal}
            </div>
          </div>
          <div className="rounded-xl bg-brand-50 p-3">
            <div className="text-xs text-brand-900/60">{s.netInHand} ({card.quantity_quintal} q)</div>
            <div className="text-lg font-bold text-brand-700"><Money v={card.net_total} /></div>
            <div className="text-xs text-brand-900/60">modal ₹{card.modal_price ?? "—"}/q</div>
          </div>
        </div>

        {/* Sell / Hold split */}
        {(card.sell_quantity_quintal > 0 || card.hold_quantity_quintal > 0) && (
          <div>
            <div className="mb-1 flex justify-between text-xs text-brand-900/60">
              <span>{s.sellNow}: {card.sell_quantity_quintal} q</span>
              <span>{s.hold}: {card.hold_quantity_quintal} q</span>
            </div>
            <div className="flex h-4 overflow-hidden rounded-full bg-brand-100">
              <div
                className="bg-brand-600"
                style={{ width: `${(card.sell_quantity_quintal / card.quantity_quintal) * 100}%` }}
              />
              <div
                className="bg-wheat"
                style={{ width: `${(card.hold_quantity_quintal / card.quantity_quintal) * 100}%` }}
              />
            </div>
          </div>
        )}

        {/* Forecast band (only when present) */}
        {fc && (
          <div className="rounded-xl border border-brand-100 p-3">
            <div className="mb-2 text-xs font-medium text-brand-900/70">
              7-दिन भाव अनुमान (P10 / P50 / P90) · {fc.method}
            </div>
            <ForecastBar p10={fc.p10} p50={fc.p50} p90={fc.p90} />
            <div className="mt-1 flex justify-between text-[11px] text-brand-900/60">
              <span>₹{fc.p10}</span>
              <span className="font-semibold">₹{fc.p50}</span>
              <span>₹{fc.p90}</span>
            </div>
            <div className="mt-1 text-[11px] text-brand-900/50">
              पिछले {fc.history_window} में {fc.history_days_available} दिन का भाव उपलब्ध
            </div>
          </div>
        )}

        {/* Reasons */}
        {card.reasons.length > 0 && (
          <ul className="list-disc space-y-1 pl-5 text-sm text-brand-900/80">
            {card.reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        )}

        {/* Mandi comparison */}
        {card.mandi_comparison.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-brand-900/50">
                  <th className="py-1">मंडी</th>
                  <th>भाव</th>
                  <th>दूरी</th>
                  <th>भाड़ा</th>
                  <th>शुद्ध/q</th>
                </tr>
              </thead>
              <tbody>
                {card.mandi_comparison.map((m, i) => (
                  <tr key={i} className="border-t border-brand-50">
                    <td className="py-1 font-medium">{m.mandi}</td>
                    <td>₹{m.modal_price}</td>
                    <td>{m.distance_km != null ? `${m.distance_km} km` : "—"}</td>
                    <td>₹{m.freight_per_q ?? "—"}</td>
                    <td className="font-semibold text-brand-700">₹{m.net_per_q ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Scheme */}
        {card.schemes?.schemes?.length > 0 && (
          <div className="rounded-xl bg-brand-50 p-3 text-sm">
            <div className="font-semibold text-brand-700">🪪 {card.schemes.schemes[0].name}</div>
            <div className="text-brand-900/80">{card.schemes.schemes[0].benefit}</div>
            <a
              href={card.schemes.schemes[0].official_source}
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-brand-600 underline"
            >
              {card.schemes.schemes[0].official_source}
            </a>
            <div className="text-[11px] text-brand-900/50">
              अंतिम सत्यापन: {card.schemes.schemes[0].last_verified} · पुष्टि: किसान कॉल सेंटर {card.schemes.kisan_call_centre}
            </div>
          </div>
        )}

        {/* Limitations (honest-by-design) */}
        {card.limitations.length > 0 && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            <div className="mb-1 font-semibold">⚠ सीमाएँ</div>
            <ul className="list-disc space-y-0.5 pl-4">
              {card.limitations.map((l, i) => (
                <li key={i}>{l}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Actions */}
        <div className="flex flex-wrap gap-2 pt-1">
          {onListen && <button onClick={onListen} className="btn-ghost">🔊 {s.listen}</button>}
          {onSave && <button onClick={onSave} className="btn-ghost">💾 {s.save}</button>}
          {onNew && <button onClick={onNew} className="btn-primary">↺ {s.newConsult}</button>}
        </div>

        <p className="text-[11px] text-brand-900/40">
          अनुमानित मान — उपलब्ध डेटा पर आधारित। भविष्य के दाम या मुनाफ़े की गारंटी नहीं।
        </p>
      </div>
    </div>
  );
}

function ForecastBar({ p10, p50, p90 }: { p10: number; p50: number; p90: number }) {
  const span = Math.max(p90 - p10, 1);
  const mid = ((p50 - p10) / span) * 100;
  return (
    <div className="relative h-3 rounded-full bg-gradient-to-r from-red-200 via-brand-200 to-brand-400">
      <div
        className="absolute top-[-3px] h-4 w-1 rounded bg-brand-700"
        style={{ left: `calc(${mid}% - 2px)` }}
        title={`P50 ₹${p50}`}
      />
    </div>
  );
}
