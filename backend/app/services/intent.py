"""Rule-based extraction of farmer intent from Hindi/Awadhi/English text.

Used in demo mode and as the always-available fallback when Sarvam chat is off
or fails. Extracts crop, quantity (normalised to quintals), village/district,
storage status, ability to wait, and the high-level intent.

ponytail: regex + alias tables over ~5 crops and 21 districts. Good enough and
offline. The LLM path (sarvam.extract_intent_llm) handles messier free text when
a key is present; this guarantees the app works without one.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Optional

from .mandi_data import resolve_crop

# Devanagari digits -> ASCII
_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Common district Hindi aliases (town/district -> canonical mandi name).
_DISTRICT_HI = {
    "बाराबंकी": "Barabanki", "लखनऊ": "Lucknow", "कानपुर": "Kanpur",
    "उन्नाव": "Unnao", "सीतापुर": "Sitapur", "हरदोई": "Hardoi",
    "कन्नौज": "Kannauj", "फर्रुखाबाद": "Farrukhabad", "आगरा": "Agra",
    "अलीगढ़": "Aligarh", "मथुरा": "Mathura", "मेरठ": "Meerut",
    "बरेली": "Bareilly", "मुरादाबाद": "Moradabad", "गोंडा": "Gonda",
    "अयोध्या": "Ayodhya", "सुल्तानपुर": "Sultanpur", "गोरखपुर": "Gorakhpur",
    "प्रयागराज": "Prayagraj", "वाराणसी": "Varanasi", "झांसी": "Jhansi",
}
_DISTRICTS_EN = list({v for v in _DISTRICT_HI.values()})


@dataclass
class Intent:
    crop: Optional[str] = None            # canonical key
    crop_label: Optional[str] = None      # Hindi label for UI
    quantity_quintal: Optional[float] = None
    raw_quantity: Optional[str] = None
    village: Optional[str] = None         # resolved mandi/district name
    storage: Optional[str] = None         # cold_store / home / none
    ability_to_wait: Optional[bool] = None
    intent: str = "sell_or_hold"

    def to_dict(self) -> dict:
        return asdict(self)

    def missing(self) -> list[str]:
        """Fields we still need to give an advisory."""
        need = []
        if not self.crop:
            need.append("crop")
        if self.quantity_quintal is None:
            need.append("quantity")
        if not self.village:
            need.append("village")
        return need


def _to_quintal(value: float, unit: str) -> float:
    u = unit.lower()
    if u in ("kg", "किलो", "किग्रा", "kilo"):
        return value / 100.0
    if u in ("ton", "tonne", "टन"):
        return value * 10.0
    if u in ("bag", "बोरी", "बोरा", "sack"):   # assume ~0.5 q (50 kg) per bag
        return value * 0.5
    return value  # quintal / क्विंटल / default


def extract(text: str) -> Intent:
    raw = text or ""
    t = raw.translate(_DEV_DIGITS)
    low = t.lower()
    out = Intent()

    # Crop
    crop = resolve_crop(low)
    if crop:
        out.crop = crop["key"]
        out.crop_label = crop["hi"]

    # Quantity + unit
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*(क्विंटल|quintal|q\b|kg|किलो|किग्रा|kilo|ton|tonne|टन|बोरी|बोरा|bag|sack)?",
        low,
    )
    if m:
        val = float(m.group(1))
        unit = (m.group(2) or "quintal")
        out.raw_quantity = m.group(0).strip()
        out.quantity_quintal = round(_to_quintal(val, unit), 2)

    # Village / district
    for hi, en in _DISTRICT_HI.items():
        if hi in raw:
            out.village = en
            break
    if not out.village:
        for en in _DISTRICTS_EN:
            if re.search(rf"\b{re.escape(en.lower())}\b", low):
                out.village = en
                break

    # Storage
    if any(w in low for w in ("cold", "कोल्ड", "शीतगृह", "cold store", "cold storage")):
        out.storage = "cold_store"
    elif any(w in low for w in ("घर", "home", "ghar")):
        out.storage = "home"

    # Ability to wait
    if any(w in low for w in ("तुरंत", "turant", "abhi bech", "अभी बेच", "jaldi", "जल्दी")):
        out.ability_to_wait = False
    elif any(w in low for w in ("रुक", "ruk", "wait", "हफ्ता", "hafta", "रोक")):
        out.ability_to_wait = True

    # Intent
    if any(w in low for w in ("योजना", "yojana", "scheme", "msp", "सहायता", "subsidy")):
        out.intent = "scheme"
    elif any(w in low for w in ("भाव", "bhav", "price", "rate", "दाम", "रेट")):
        out.intent = "price_check"
    else:
        out.intent = "sell_or_hold"

    return out


def merge(base: Intent, new: Intent) -> Intent:
    """Overlay newly-extracted non-null fields onto an existing intent."""
    merged = Intent(**base.to_dict())
    for k, v in new.to_dict().items():
        if v is not None and k != "intent":
            setattr(merged, k, v)
    if new.intent and new.intent != "sell_or_hold":
        merged.intent = new.intent
    return merged
