"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { useLang } from "./LangProvider";

const items = [
  ["/", "Home", "होम"], ["/how-it-works", "How it works", "कैसे काम करता है"],
  ["/mandi-bhav", "Mandi prices", "मंडी भाव"], ["/mandi-board", "Sell or wait", "बेचें या रुकें"], ["/schemes", "Schemes", "योजनाएँ"],
  ["/about", "About", "परिचय"],
];

export function Nav() {
  const path = usePathname();
  const { lang } = useLang();
  const [open, setOpen] = useState(false);
  const appRoute = ["/dashboard", "/consultation", "/consult", "/advice", "/my-advice", "/profile", "/settings", "/voice-assistant", "/tools", "/freshness"].some((x) => path.startsWith(x));
  return (
    <header className="public-nav">
      <div className="page-wrap flex min-h-[70px] items-center justify-between gap-4">
        <Link href="/" className="flex shrink-0 items-center gap-2.5" aria-label="KrishiSetu Mandi Saathi home">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#e6f0df] text-[25px]">🌾</span>
          <span className="leading-tight"><strong className="block text-[15px] font-extrabold text-[#17472b]">KrishiSetu</strong><span className="text-[11px] font-semibold text-[#65766a]">Mandi Saathi</span></span>
        </Link>
        <nav className="desktop-links flex items-center gap-0.5" aria-label="Main navigation">
          {items.map(([href, en, hi]) => <Link key={href} href={href} className={`nav-link ${path === href ? "nav-link-active" : ""}`}>{lang === "hi" ? hi : en}</Link>)}
        </nav>
        <div className="flex items-center gap-2">
          <Link href="/language" className="hidden rounded-full px-3 py-2 text-xs font-bold text-[#526657] sm:inline-flex">{lang === "hi" ? "हिंदी⌄" : "EN⌄"}</Link>
          {appRoute ? <Link href="/dashboard" className="btn btn-secondary btn-small">{lang === "hi" ? "मेरा काम" : "My workspace"}</Link> : <Link href="/login" className="btn btn-primary btn-small">{lang === "hi" ? "लॉग इन" : "Log in"}</Link>}
          <button className="mobile-menu hidden rounded-xl border border-[#dce5d9] bg-white px-3 py-2 text-lg" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Toggle navigation">☰</button>
        </div>
      </div>
      {open && <nav className="mobile-only border-t border-[#dce5d9] bg-white px-4 py-3">{[...items, ["/help", "Help", "मदद"]].map(([href,en,hi]) => <Link onClick={() => setOpen(false)} key={href} href={href} className="block rounded-xl px-3 py-3 text-sm font-semibold hover:bg-[#f1f5ef]">{lang === "hi" ? hi : en}</Link>)}<Link onClick={() => setOpen(false)} href="/dashboard" className="mt-2 block rounded-xl bg-[#e6f0df] px-3 py-3 text-sm font-bold text-[#17472b]">{lang === "hi" ? "किसान डैशबोर्ड" : "Farmer dashboard"}</Link></nav>}
    </header>
  );
}
