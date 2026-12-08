import Link from "next/link";
import { MandiPreview } from "@/components/WorkspacePages";

const features = [
  ["↗", "भाव के पीछे का हिसाब", "पास की मंडियों का भाव, दूरी और अनुमानित ढुलाई एक साथ देखें।"],
  ["✳", "आपकी फसल, आपका फैसला", "SELL, HOLD या SPLIT की सलाह उपलब्ध जानकारी और साफ़ कारणों के साथ।"],
  ["◖", "अपनी भाषा में पूछें", "हिंदी में लिखें या बोलें। चाहें तो बातचीत के बीच अपनी जानकारी सुधारें।"],
  ["♧", "योजना तक सीधा रास्ता", "फसल से जुड़ी योजनाएँ, पात्रता और आधिकारिक स्रोत एक जगह।"],
];

export default function Home() {
  return <>
    <section className="page-wrap pt-5 sm:pt-7">
      <div className="hero-art surface overflow-hidden rounded-[28px]">
        <div className="hero-copy flex min-h-[520px] flex-col justify-center sm:min-h-[560px]">
          <div className="mb-5 inline-flex w-fit items-center gap-2 rounded-full border border-white/35 bg-white/10 px-3 py-1.5 text-xs font-semibold backdrop-blur"><span className="h-2 w-2 rounded-full bg-[#f0c24e]"/>किसान का डिजिटल मंडी साथी</div>
          <h1 className="max-w-[620px] text-[40px] font-extrabold leading-[1.12] tracking-[-.04em] sm:text-[60px]">फसल का सही भाव।<br/>फैसला आपके हाथ।</h1>
          <p className="mt-5 max-w-[490px] text-[16px] leading-7 text-white/90 sm:text-[18px]">मंडी भाव, ढुलाई और आपकी ज़रूरतें जोड़कर समझें — आज बेचें, थोड़ा रोकें या और जानकारी लें।</p>
          <div className="mt-8 flex flex-wrap gap-3"><Link href="/consultation" className="btn bg-[#f4c750] text-[#183b2b] hover:bg-[#ffda70]">सलाह शुरू करें <span aria-hidden>↗</span></Link><Link href="/mandi-bhav" className="btn border border-white/55 bg-white/10 text-white backdrop-blur hover:bg-white/20">आज के मंडी भाव देखें</Link></div>
          <p className="mt-5 text-xs text-white/75">बिना लॉग इन आज़माएँ · आपके दिए आँकड़ों पर आधारित सलाह</p>
        </div>
        <div className="absolute bottom-6 right-6 z-10 hidden w-[300px] rotate-[1deg] p-5 lg:block xl:right-12"><div className="mock-window p-5 text-[#183b2b]"><div className="text-xs text-[#738074]">किसान सलाह में शामिल है</div><div className="mt-1 text-lg font-extrabold">आपकी फसल और हालात</div><div className="my-4 space-y-2">{[["फसल · मात्रा", "आपके बताए अनुसार"],["मंडी · भाव", "स्रोत और तारीख सहित"],["खर्च · अनुमान", "ढुलाई और भंडारण"],["सलाह · कारण", "निर्णय इंजन से"]].map(([a,b])=><div className="mock-row text-sm" key={a}><span className="font-bold">{a}</span><span className="text-right text-xs text-[#637468]">{b}</span></div>)}</div><div className="text-[11px] text-[#748175]">लाइव डेटा न हो तो डेमो साफ़ बताया जाता है</div></div></div>
      </div>
    </section>

    <section className="page-wrap -mt-1"><div className="grid grid-cols-2 gap-3 rounded-2xl border border-[#dce5d9] bg-white p-4 shadow-sm sm:grid-cols-4 sm:p-5">{[["01", "भाव और मंडी"],["02", "ढुलाई का खर्च"],["03", "बेचें या रोकें"],["04", "सरकारी योजनाएँ"]].map(([n,t])=><div key={n} className="flex items-center gap-3 border-[#edf1eb] px-1 sm:border-r sm:px-4 last:border-0"><span className="text-xs font-extrabold text-[#d1a333]">{n}</span><span className="text-xs font-bold text-[#3b5040] sm:text-sm">{t}</span></div>)}</div></section>

    <section className="page-wrap section-space grid items-center gap-9 lg:grid-cols-[.9fr_1.1fr]">
      <div><div className="eyebrow">फैसला सिर्फ़ भाव देखकर नहीं</div><h2 className="mt-3 max-w-lg text-3xl font-extrabold leading-tight tracking-[-.03em] sm:text-[42px]">मंडी का भाव बताता है बाज़ार।<br/><span className="text-[#17733e]">हम बताते हैं हाथ में क्या बचेगा।</span></h2><p className="mt-5 max-w-lg text-[15px] leading-7 text-[#68776b]">किसान को अलग-अलग मंडियों में भाव पूछने पड़ते हैं, ढुलाई और भंडारण का खर्च जोड़ना पड़ता है, फिर समझना पड़ता है कि कब बेचना सही होगा। Mandi Saathi यह जानकारी एक साथ रखने में मदद करता है।</p><Link href="/how-it-works" className="mt-6 inline-flex font-bold text-[#17733e]">सलाह कैसे बनती है <span className="ml-2">↗</span></Link></div>
      <MandiPreview/>
    </section>

    <section className="bg-[#edf3e9] py-16 sm:py-20"><div className="page-wrap"><div className="max-w-xl"><div className="eyebrow">काम की बातें, एक जगह</div><h2 className="mt-2 text-3xl font-extrabold tracking-[-.03em] sm:text-4xl">खेत से मंडी तक साथ</h2><p className="mt-3 leading-7 text-[#68776b]">जितनी जानकारी है उससे शुरू करें। ज़रूरत पड़ने पर हम अगला सवाल पूछेंगे।</p></div><div className="mt-9 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{features.map(([icon,title,copy])=><article className="rounded-2xl border border-[#dce5d9] bg-white p-5" key={title}><div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#e6f0df] text-2xl text-[#17663a]">{icon}</div><h3 className="mt-4 font-extrabold">{title}</h3><p className="mt-2 text-sm leading-6 text-[#68776b]">{copy}</p></article>)}</div></div></section>

    <section className="page-wrap section-space grid gap-5 lg:grid-cols-2">
      <article className="surface overflow-hidden"><div className="grid min-h-[250px] grid-cols-[1fr_.75fr]"><div className="p-6 sm:p-8"><div className="eyebrow">किसान सलाह</div><h2 className="mt-3 text-2xl font-extrabold">आवाज़ या संदेश से पूछें</h2><p className="mt-3 text-sm leading-6 text-[#68776b]">अपनी फसल और हालात बताएं। सलाह के पीछे का हिसाब और डेटा की तारीख भी देखें।</p><Link className="mt-5 inline-flex font-bold text-[#17733e]" href="/consultation">सलाह लें ↗</Link></div><div className="flex items-center justify-center bg-[#e9f1df] text-7xl">🌱</div></div></article>
      <article className="surface overflow-hidden"><div className="grid min-h-[250px] grid-cols-[.75fr_1fr]"><div className="flex items-center justify-center bg-[#f7edcf] text-7xl">◖</div><div className="p-6 sm:p-8"><div className="eyebrow">आवाज़ आपकी, भाषा आपकी</div><h2 className="mt-3 text-2xl font-extrabold">बोलकर बात करना आसान</h2><p className="mt-3 text-sm leading-6 text-[#68776b]">ब्राउज़र में आवाज़ से सलाह लें। फोन कॉल सेवा तभी दिखेगी जब टेलीफ़ोनी व्यवस्था तैयार हो।</p><Link className="mt-5 inline-flex font-bold text-[#17733e]" href="/voice-assistant">वॉइस साथी खोलें ↗</Link></div></div></article>
    </section>

    <section className="page-wrap pb-20"><div className="rounded-[24px] bg-[#17472b] px-6 py-9 text-white sm:px-10 sm:py-12"><div className="grid items-center gap-7 md:grid-cols-[1fr_auto]"><div><div className="text-sm font-bold text-[#f2c959]">योजना साथी</div><h2 className="mt-2 text-3xl font-extrabold">आपकी फसल के लिए कौन-सी योजना?</h2><p className="mt-3 max-w-2xl text-sm leading-6 text-white/75">पात्रता, ज़रूरी दस्तावेज़, आवेदन प्रक्रिया और सरकारी स्रोत पढ़ें। जहाँ पुष्टि ज़रूरी हो, वह साफ़ लिखा है।</p></div><Link className="btn bg-white text-[#17472b]" href="/schemes">योजनाएँ देखें ↗</Link></div></div></section>

    <section className="border-y border-[#dce5d9] bg-white py-16"><div className="page-wrap grid gap-8 lg:grid-cols-[.7fr_1.3fr]"><div><div className="eyebrow">भरोसे की बुनियाद</div><h2 className="mt-2 text-3xl font-extrabold">स्रोत और सीमा, दोनों साफ़</h2><p className="mt-3 text-sm leading-6 text-[#68776b]">मंडी भाव कहाँ से आया, कब का है और लाइव है या डेमो — सलाह के साथ जानें।</p></div><div className="grid gap-3 sm:grid-cols-3">{[["कीमत", "Agmarknet से, जब कनेक्शन चालू हो"],["गणना", "तय नियमों से बनता है फैसला"],["AI", "जवाब सरल करता है, भाव नहीं गढ़ता"]].map(([a,b])=><div key={a} className="rounded-2xl bg-[#f7f8f2] p-5"><div className="font-extrabold">{a}</div><p className="mt-2 text-sm leading-6 text-[#68776b]">{b}</p></div>)}</div></div></section>

    <section className="page-wrap section-space"><div className="grid gap-8 lg:grid-cols-[.7fr_1.3fr]"><div><div className="eyebrow">अक्सर पूछे जाने वाले सवाल</div><h2 className="mt-2 text-3xl font-extrabold">पहले से जान लें</h2><Link href="/help" className="mt-4 inline-flex font-bold text-[#17733e]">सभी मदद और सवाल ↗</Link></div><div className="space-y-3">{[["क्या बिना खाता बनाए सलाह ले सकता हूँ?", "हाँ। सलाह लेने के लिए रजिस्ट्रेशन की ज़रूरत नहीं है।"],["क्या मंडी भाव लाइव हैं?", "अगर सरकारी डेटा कनेक्शन उपलब्ध है तो स्रोत दिखेगा। नमूना डेटा हमेशा डेमो के रूप में चिन्हित रहता है।"],["क्या फोन पर कॉल कर सकते हैं?", "अभी वेब पर बोलकर सलाह ले सकते हैं। फोन कॉल सेवा शुरू होने तक उपलब्ध नहीं दिखाई जाती।"]].map(([q,a])=><details key={q} className="surface group p-5"><summary className="cursor-pointer list-none font-bold">{q}<span className="float-right text-[#17733e] group-open:rotate-45">＋</span></summary><p className="mt-3 text-sm leading-6 text-[#68776b]">{a}</p></details>)}</div></div></section>

    <footer className="border-t border-[#dce5d9] bg-[#eef2e9] py-10"><div className="page-wrap"><div className="flex flex-col justify-between gap-7 sm:flex-row"><div><div className="font-extrabold text-[#17472b]">🌾 KrishiSetu Mandi Saathi</div><p className="mt-2 max-w-sm text-xs leading-5 text-[#68776b]">फसल, मंडी और किसान के फैसले को जोड़ने वाला साथी। जानकारी से निर्णय लें; ज़रूरत पर आधिकारिक स्रोत से पुष्टि करें।</p></div><div className="grid grid-cols-2 gap-x-10 gap-y-2 text-xs font-semibold text-[#536657]"><Link href="/about">हमारे बारे में</Link><Link href="/help">मदद और FAQ</Link><Link href="/privacy">गोपनीयता</Link><Link href="/terms">शर्तें और अस्वीकरण</Link><Link href="/how-it-works">कैसे काम करता है</Link><Link href="/language">भाषा बदलें</Link></div></div><div className="mt-8 border-t border-[#dce5d9] pt-4 text-[11px] text-[#7a887b]">© KrishiSetu Mandi Saathi · किसान कॉल सेंटर 1800-180-1551</div></div></footer>
  </>;
}
