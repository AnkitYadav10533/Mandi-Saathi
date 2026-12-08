"use client";
import { useLang } from "./LangProvider";
import { t } from "@/lib/i18n";

export function DemoBadge({ source }: { source?: string }) {
  const { lang } = useLang();
  const s = t(lang);
  const isDemo = !source || source === "sample-demo";
  return (
    <span
      className={`chip ${
        isDemo
          ? "bg-amber-100 text-amber-800 border border-amber-200"
          : "bg-brand-100 text-brand-700 border border-brand-200"
      }`}
      title={source}
    >
      {isDemo ? "⚠ " + s.demoBadge : "● " + s.liveBadge}
    </span>
  );
}
