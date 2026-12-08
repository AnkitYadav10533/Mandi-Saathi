import type { Metadata } from "next";
import { Noto_Sans_Devanagari } from "next/font/google";
import "./globals.css";
import { LangProvider } from "@/components/LangProvider";
import { Nav } from "@/components/Nav";

const hindi = Noto_Sans_Devanagari({
  subsets: ["devanagari", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-hindi",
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
      <body className={hindi.variable}>
        <LangProvider>
          <Nav />
          <main className="min-h-[calc(100vh-70px)]">{children}</main>
        </LangProvider>
      </body>
    </html>
  );
}
