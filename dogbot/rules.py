"""Deterministic match rules. Gemini extracts facts, this file decides."""
from dataclasses import dataclass, field

from .config import HIGH_ENERGY_BREEDS, MAX_AGE_MONTHS, TARGET_BREEDS


@dataclass
class Verdict:
    status: str  # "match" | "possible" | "skip"
    reason: str = ""
    missing: list = field(default_factory=list)
    breeds: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def evaluate(info: dict) -> Verdict:
    if not info.get("is_dog_listing"):
        return Verdict("skip", "לא מודעה על כלב שמחפש בית")

    breeds = [b for b in (info.get("breeds") or []) if b in TARGET_BREEDS]
    if not breeds:
        return Verdict("skip", f"גזע לא מתאים ({info.get('breed_text') or 'לא ידוע'})")

    limit = max(TARGET_BREEDS[b]["max_price"] for b in breeds)
    missing = []

    amin, amax = info.get("age_min_months"), info.get("age_max_months")
    if amin is not None and amin > MAX_AGE_MONTHS:
        return Verdict("skip", "מבוגר מגיל 4", breeds=breeds)
    if amax is None and amin is None:
        missing.append("גיל")
    elif amax is None or amax > MAX_AGE_MONTHS:
        missing.append("גיל מדויק")

    price = info.get("price_ils")
    if info.get("is_free"):
        price = 0
    if price is None:
        missing.append("מחיר")
    elif price > limit:
        return Verdict("skip", f"מחיר ₪{price:,} מעל התקציב (₪{limit:,})", breeds=breeds)

    warnings = []
    if any(b in HIGH_ENERGY_BREEDS for b in breeds):
        warnings.append("⚡ גזע עם הרבה אנרגיה, צריך הרבה פריקה")

    status = "possible" if missing else "match"
    return Verdict(status, missing=missing, breeds=breeds, warnings=warnings)
