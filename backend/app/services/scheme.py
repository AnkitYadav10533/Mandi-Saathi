"""Scheme Saathi: match a farmer's crop + district to relevant government schemes.

Curated, source-cited data (see data/schemes.json). Never invents benefits or
deadlines. When nothing matches with confidence, returns the Kisan Call Centre
handoff instead of guessing.

ponytail: exact crop/state match over ~4-12 curated schemes — a dict filter, not
a vector DB. Add retrieval/embeddings only when the circular set grows large.
"""
from __future__ import annotations

import json
from functools import lru_cache

from ..config import DATA_DIR


@lru_cache
def _schemes_doc() -> dict:
    return json.loads((DATA_DIR / "schemes.json").read_text(encoding="utf-8"))


def kisan_call_centre() -> str:
    return _schemes_doc().get("kisan_call_centre", "1800-180-1551")


def schemes_for(
    crop_key: str,
    state: str = "Uttar Pradesh",
    district: str | None = None,
) -> dict:
    """Return matching schemes plus a handoff note.

    Shape:
        {"schemes": [...], "kisan_call_centre": "...", "note": "..."}
    """
    doc = _schemes_doc()
    matches = []
    for sc in doc["schemes"]:
        if crop_key not in sc["crops"]:
            continue
        if sc["states"] and state not in sc["states"]:
            continue
        if sc["districts"] and district and district not in sc["districts"]:
            continue
        matches.append(sc)

    note = None
    if not matches:
        note = (
            "इस फसल/जिले के लिए कोई पुष्ट योजना नहीं मिली। कृपया किसान कॉल सेंटर "
            f"({kisan_call_centre()}) से पुष्टि करें।"
        )
    return {
        "schemes": matches,
        "kisan_call_centre": kisan_call_centre(),
        "note": note,
    }
