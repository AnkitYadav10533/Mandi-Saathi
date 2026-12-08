// Minimal Hindi-first / English string table. Hindi is the default.
export type Lang = "hi" | "en";

export const STRINGS = {
  hi: {
    appName: "कृषिसेतु मंडी साथी",
    tagline: "आज बेचें या रुकें — एक कॉल, एक साफ़ जवाब",
    askCrop: "अपनी फसल के बारे में पूछें",
    startVoice: "बोलकर पूछें",
    startText: "लिखकर पूछें",
    whatItDoes: "मंडी भाव, भाड़ा-ख़र्च और सरकारी योजना — सब मिलाकर एक सलाह, आपकी भाषा में।",
    nav: {
      home: "होम", consult: "सलाह लें", mandi: "मंडी भाव",
      schemes: "योजना साथी", advice: "मेरी सलाह", help: "मदद", about: "हमारे बारे में",
    },
    verdict: {
      SELL: "बेच दें", HOLD: "रुकें", SPLIT: "कुछ बेचें, कुछ रोकें",
      INSUFFICIENT_DATA: "पक्का कहना मुश्किल",
    },
    typeHere: "यहाँ लिखें… (जैसे: बाराबंकी में 120 क्विंटल आलू, आज बेचूँ या रुकूँ?)",
    send: "भेजें",
    listening: "सुन रहे हैं…",
    demoBadge: "डेमो डेटा — असली भाव नहीं",
    liveBadge: "लाइव डेटा",
    netInHand: "हाथ में शुद्ध",
    perQuintal: "प्रति क्विंटल",
    bestMandi: "सबसे अच्छी मंडी",
    sellNow: "अभी बेचें",
    hold: "रोकें",
    listen: "सुनें",
    newConsult: "नई सलाह",
    save: "सहेजें",
    source: "स्रोत",
    confidence: "भरोसा",
  },
  en: {
    appName: "KrishiSetu Mandi Saathi",
    tagline: "Sell today or wait — one call, one clear answer",
    askCrop: "Ask about your crop",
    startVoice: "Ask by voice",
    startText: "Ask by typing",
    whatItDoes: "Mandi price, freight cost and government schemes — fused into one piece of advice, in your language.",
    nav: {
      home: "Home", consult: "Get advice", mandi: "Mandi prices",
      schemes: "Scheme Saathi", advice: "My advice", help: "Help", about: "About",
    },
    verdict: {
      SELL: "Sell", HOLD: "Wait", SPLIT: "Sell some, hold some",
      INSUFFICIENT_DATA: "Not enough data",
    },
    typeHere: "Type here… (e.g. 120 quintal potato in Barabanki, sell today or wait?)",
    send: "Send",
    listening: "Listening…",
    demoBadge: "Demo data — not live prices",
    liveBadge: "Live data",
    netInHand: "Net in hand",
    perQuintal: "per quintal",
    bestMandi: "Best mandi",
    sellNow: "Sell now",
    hold: "Hold",
    listen: "Listen",
    newConsult: "New consultation",
    save: "Save",
    source: "Source",
    confidence: "Confidence",
  },
} as const;

export function t(lang: Lang) {
  return STRINGS[lang];
}

export const langToBcp47 = (lang: Lang) => (lang === "hi" ? "hi-IN" : "en-IN");
