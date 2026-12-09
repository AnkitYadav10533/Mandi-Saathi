"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useLang } from "./LangProvider";

const nav = [
  ["/dashboard", "⌂", "Dashboard", "डैशबोर्ड"], ["/consultation", "✳", "New consultation", "नई सलाह"],
  ["/tools", "₹", "Decision tools", "फसल निर्णय टूल"],
  ["/freshness", "✿", "Freshness check", "ताज़गी जाँच"],
  ["/mandi-bhav", "↗", "Mandi prices", "मंडी भाव"], ["/my-advice", "▤", "My advice", "मेरी सलाह"],
  ["/schemes", "♧", "Schemes", "योजनाएँ"], ["/voice-assistant", "◖", "Voice assistant", "वॉइस साथी"],
  ["/profile", "◉", "Profile & settings", "प्रोफ़ाइल"],
];

export function AppFrame({ children, title = "Farmer workspace" }: { children: React.ReactNode; title?: string }) {
  const path = usePathname(); const { lang } = useLang();
  const label = (e: string, h: string) => lang === "hi" ? h : e;
  return <div className="page-wrap app-shell flex gap-6 py-7">
    <aside className="app-sidebar">
      <div className="surface sticky top-[94px] p-3">
        <div className="px-3 pb-3 pt-2"><div className="eyebrow">{label("YOUR FARM DESK", "आपका किसान डेस्क")}</div><div className="mt-1 text-xs text-[#708073]">{title}</div></div>
        <nav className="space-y-1" aria-label="Farmer workspace">
          {nav.map(([href, icon, en, hi]) => { const active = path === href || (href !== "/dashboard" && path.startsWith(href)); return <Link href={href} key={href} className={`flex min-h-11 items-center gap-3 rounded-xl px-3 text-[13px] font-semibold ${active ? "bg-[#e7f1e5] text-[#165c34]" : "text-[#5f6e62] hover:bg-[#f5f7f3]"}`}><span className="text-lg">{icon}</span>{label(en,hi)}</Link>; })}
        </nav>
        <div className="mt-4 rounded-xl bg-[#f6f7f1] p-3"><div className="text-xs font-bold">{label("Need a hand?", "मदद चाहिए?")}</div><Link href="/help" className="mt-1 inline-block text-xs font-semibold text-[#17733e]">{label("Visit help centre", "मदद केंद्र देखें")} ↗</Link></div>
      </div>
    </aside>
    <main className="app-main min-w-0">{children}</main>
    <nav className="mobile-dock" aria-label="Quick navigation">{nav.slice(0,5).map(([href,icon,en,hi]) => <Link key={href} href={href} className={path.startsWith(href) ? "active" : ""}><span className="text-[19px] leading-none">{icon}</span><span>{label(en,hi).split(" ")[0]}</span></Link>)}</nav>
  </div>;
}

export function PageHeading({ eyebrow, title, description, action }: { eyebrow?: string; title: string; description?: string; action?: React.ReactNode }) {
  return <div className="mb-6 flex flex-wrap items-end justify-between gap-4"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1 className="mt-1 text-[28px] font-extrabold leading-tight tracking-[-.025em] text-[#183b2b] sm:text-[34px]">{title}</h1>{description && <p className="mt-2 max-w-2xl text-sm leading-6 text-[#68776b]">{description}</p>}</div>{action}</div>;
}
