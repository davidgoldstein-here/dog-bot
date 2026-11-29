"""Minimal Telegram Bot API client + message formatting."""
import html

import requests

from .config import TARGET_BREEDS


class Telegram:
    def __init__(self, token: str):
        self.base = f"https://api.telegram.org/bot{token}"
        self.file_base = f"https://api.telegram.org/file/bot{token}"

    def _post(self, method: str, **data):
        r = requests.post(f"{self.base}/{method}", json=data, timeout=30)
        res = r.json()
        if not res.get("ok"):
            raise RuntimeError(f"Telegram {method} failed: {res}")
        return res["result"]

    def updates(self, offset: int | None) -> list:
        data = {"timeout": 0, "allowed_updates": ["message"]}
        if offset:
            data["offset"] = offset
        return self._post("getUpdates", **data)

    def send(self, chat_id, text: str, photo: str | None = None, reply_to: int | None = None):
        extra = {"reply_to_message_id": reply_to} if reply_to else {}
        if photo and len(text) <= 1024:
            try:
                return self._post("sendPhoto", chat_id=chat_id, photo=photo,
                                  caption=text, parse_mode="HTML", **extra)
            except Exception:
                pass  # photo URL rejected; fall back to text
        return self._post("sendMessage", chat_id=chat_id, text=text, parse_mode="HTML",
                          disable_web_page_preview=False, **extra)

    def download_photo(self, file_id: str) -> bytes:
        f = self._post("getFile", file_id=file_id)
        r = requests.get(f"{self.file_base}/{f['file_path']}", timeout=60)
        r.raise_for_status()
        return r.content


def esc(s) -> str:
    return html.escape(str(s)) if s is not None else ""


def fmt_age(amin, amax) -> str:
    def one(m):
        if m < 12:
            return f"{m} חודשים"
        y = m / 12
        return f"{y:g} שנים" if y != 1 else "שנה"
    if amin is None and amax is None:
        return "לא צוין"
    if amin == amax:
        return one(amin)
    if not amin:
        return f"עד {one(amax)}"
    if amax is None:
        return f"מעל {one(amin)}"
    return f"{one(amin)} עד {one(amax)}"


def fmt_price(info: dict) -> str:
    if info.get("is_free"):
        return "בחינם / למסירה"
    p = info.get("price_ils")
    return f"₪{p:,}" if p is not None else "לא צוין"


def format_alert(info: dict, verdict, url: str | None, source: str | None) -> str:
    head = "🐶 <b>נמצאה התאמה!</b>" if verdict.status == "match" else (
        f"🤔 <b>אולי מתאים</b> (חסר: {esc(', '.join(verdict.missing))})")
    breed = info.get("breed_text") or ", ".join(TARGET_BREEDS[b]["he"] for b in verdict.breeds)
    if info.get("is_mix"):
        breed += " (מעורב)"
    lines = [
        head,
        "",
        f"🐕 גזע: {esc(breed)}",
        f"🎂 גיל: {esc(fmt_age(info.get('age_min_months'), info.get('age_max_months')))}",
        f"💰 מחיר: {esc(fmt_price(info))}",
        f"📍 מיקום: {esc(info.get('city') or 'לא צוין')}",
    ]
    if info.get("sex"):
        lines.append(f"⚧ מין: {esc(info['sex'])}")
    if info.get("summary"):
        lines += ["", f"📝 {esc(info['summary'])}"]
    for w in verdict.warnings:
        lines.append(esc(w))
    if url:
        lines += ["", f'🔗 <a href="{esc(url)}">למודעה</a>' + (f" ({esc(source)})" if source else "")]
    return "\n".join(lines)
