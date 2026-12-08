"use client";
import { useEffect, useState } from "react";
import { api, Scheme } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import { t } from "@/lib/i18n";
import { AppFrame, PageHeading } from "@/components/AppFrame";
import Link from "next/link";

export default function SchemesPage() {
  const { lang } = useLang();
  const s = t(lang);
  const [crops, setCrops] = useState<{ key: string; hi: string; en: string }[]>([]);
  const [crop, setCrop] = useState("potato");
  const [data, setData] = useState<{ schemes: Scheme[]; kisan_call_centre: string; note: string | null } | null>(null);

  useEffect(() => { api.crops().then((d) => setCrops(d.crops)).catch(() => {}); }, []);
  const load = async (c: string) => setData(await api.schemes(c));
  useEffect(() => { load(crop); /* eslint-disable-next-line */ }, [crop]);

  return (
    <AppFrame>
    <div className="space-y-4 py-4">
      <PageHeading eyebrow="SCHEME SAATHI" title={s.nav.schemes} description={lang === "hi" ? "अपनी फसल से जुड़ी योजनाओं की पात्रता और आधिकारिक जानकारी देखें। आवेदन से पहले स्रोत पर पुष्टि करें।" : "Browse schemes related to your crop. Confirm eligibility and details with the official source before applying."} />

      <div className="card flex flex-wrap items-end gap-3">
        <label className="text-sm">
          <div className="mb-1 text-brand-900/60">फसल</div>
          <select value={crop} onChange={(e) => setCrop(e.target.value)}
            className="rounded-xl border border-brand-200 px-3 py-2">
            {crops.map((c) => <option key={c.key} value={c.key}>{c.hi} ({c.en})</option>)}
          </select>
        </label>
      </div>

      {data?.note && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
          {data.note}
        </div>
      )}

      <div className="space-y-3">
        {data?.schemes?.map((sc) => (
          <div key={sc.id} className="surface space-y-3 p-5">
            <div className="flex items-start justify-between gap-2">
              <h2 className="font-bold text-brand-700">{sc.name}</h2>
              <span className="chip bg-amber-100 text-amber-800 text-xs">
                {sc.verification_status === "needs_confirmation" ? "पुष्टि आवश्यक" : sc.verification_status}
              </span>
            </div>
            <p className="text-sm text-[#68776b]">{sc.description}</p>
            <dl className="grid gap-x-4 gap-y-3 text-sm sm:grid-cols-2">
              <Row k="लाभ" v={sc.benefit} />
              <Row k="पात्रता" v={sc.eligibility} />
              <Row k="ज़रूरी दस्तावेज़" v={sc.documents.join(", ")} />
              <Row k="प्रक्रिया" v={sc.process} />
              {sc.procurement_window && <Row k="समय-सीमा" v={sc.procurement_window} />}
              {sc.deadline && <Row k="अंतिम तिथि" v={sc.deadline} />}
            </dl>
            <div className="flex flex-wrap items-center gap-2 text-xs text-brand-900/50">
              <a href={sc.official_source} target="_blank" rel="noopener noreferrer"
                className="text-brand-600 underline">आधिकारिक स्रोत</a>
              <span>· अंतिम सत्यापन: {sc.last_verified}</span>
              <span>· {sc.source_note}</span>
            </div>
            <Link href={`/schemes/${sc.id}`} className="inline-flex text-sm font-bold text-[#17733e]">पूरी योजना देखें ↗</Link>
          </div>
        ))}
      </div>

      <p className="text-center text-xs text-brand-900/50">
        पुष्टि न होने पर किसान कॉल सेंटर {data?.kisan_call_centre ?? "1800-180-1551"} से जाँचें।
      </p>
    </div>
    </AppFrame>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div>
      <dt className="text-brand-900/50">{k}</dt>
      <dd className="text-brand-900/90">{v}</dd>
    </div>
  );
}
