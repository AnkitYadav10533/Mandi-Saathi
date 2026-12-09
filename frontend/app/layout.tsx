import type { Metadata } from "next";
import { Mukta, Baloo_2 } from "next/font/google";
import "./globals.css";
import { LangProvider } from "@/components/LangProvider";
import { Nav } from "@/components/Nav";

// Body: Mukta — clean humanist Devanagari + Latin.
const body = Mukta({
  subsets: ["devanagari", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-hindi",
});

// Display: Baloo 2 — rounded, friendly, strong Devanagari headings.
const display = Baloo_2({
  subsets: ["devanagari", "latin"],
  weight: ["500", "600", "700", "800"],
  variable: "--font-display",
});

export const metadata: Metadata = {
  title: "कृषिसेतु मंडी साथी | KrishiSetu Mandi Saathi",
  description: "आज बेचें या रुकें — मंडी भाव, भाड़ा और योजना मिलाकर एक साफ़ सलाह।",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="hi">
      <body className={`${body.variable} ${display.variable}`}>
        <LangProvider>
          <Nav />
          <main className="min-h-[calc(100vh-70px)]">{children}</main>
        </LangProvider>
      </body>
    </html>
  );
}
