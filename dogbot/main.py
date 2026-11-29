"""One run: answer Telegram messages, scan sources, alert on new matches."""
import json
import os
import re
import sys
import time
from pathlib import Path

from . import dedup, gemini, rules, scrape
from .config import GEMINI_BATCH_SIZE, SOURCE_FAIL_ALERT_AFTER, SOURCES
from .telegram import Telegram, esc, format_alert

STATE_FILE = Path(os.environ.get("STATE_FILE", "state.json"))
MAX_SEEN = 6000

WELCOME = (
    "היי! 🐾 אני הבוט שמחפש לך כלב.\n\n"
    "מה אני מחפש: קוקר ספניאל (עד ₪2,500), גולדן רטריבר / קורגי / רועה אוסטרלי (עד ₪1,500), "
    "גם מעורבים, עד גיל 4.\n\n"
    "כל רבע שעה אני סורק את יד2, יד4 ואגורה ושולח לך כל כלב מתאים.\n\n"
    "ראית פוסט בפייסבוק? תעביר לי אותו (טקסט או צילום מסך) ואגיד לך אם הוא מתאים.\n"
    "/status מראה מה המצב של המקורות."
)


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict):
    state["seen"] = state.get("seen", [])[-MAX_SEEN:]
    state["history"] = dedup.prune(state.get("history", []))
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------- Telegram in

FB_ONLY = re.compile(r"^\s*https?://\S*(facebook\.com|fb\.watch|fb\.me)\S*\s*$", re.I)


def handle_message(tg: Telegram, state: dict, msg: dict):
    chat_id = msg["chat"]["id"]
    text = msg.get("text") or msg.get("caption") or ""
    owner = os.environ.get("TELEGRAM_CHAT_ID") or state.get("chat_id")

    if not owner and text.startswith("/start"):
        state["chat_id"] = owner = chat_id
        log("registered owner chat", chat_id)
    if str(chat_id) != str(owner):
        tg.send(chat_id, "זה בוט פרטי 🙂")
        return

    mid = msg["message_id"]
    if text.startswith("/start") or text.startswith("/help"):
        tg.send(chat_id, WELCOME)
        return
    if text.startswith("/status"):
        lines = ["📊 <b>סטטוס</b>"]
        for s in SOURCES:
            h = state.get("health", {}).get(s["name"], {})
            ok = "✅" if h.get("fails", 0) == 0 else f"⚠️ ({h.get('fails')} כישלונות ברצף)"
            lines.append(f"{esc(s['name'])}: {ok}, {h.get('last_count', '?')} מודעות בדף")
        lines.append(f"\nהתראות שנשלחו ב-30 יום אחרונים: {len(state.get('history', []))}")
        tg.send(chat_id, "\n".join(lines))
        return

    photo = None
    if msg.get("photo"):
        photo = tg.download_photo(msg["photo"][-1]["file_id"])
    if not photo and FB_ONLY.match(text):
        tg.send(chat_id, "אני לא יכול לפתוח קישורים של פייסבוק 😕 תעתיק את הטקסט של הפוסט או תשלח צילום מסך.",
                reply_to=mid)
        return
    if not photo and len(text.strip()) < 10:
        tg.send(chat_id, "תשלח לי טקסט של מודעה או צילום מסך ואבדוק אם הכלב מתאים 🐶", reply_to=mid)
        return

    info = gemini.extract_single(text, photo)
    if info.get("enough_info") is False:
        tg.send(chat_id, "לא הצלחתי לקרוא את הפוסט. נסה צילום מסך ברור יותר או להעתיק את הטקסט.", reply_to=mid)
        return
    v = rules.evaluate(info)
    if v.status == "skip":
        tg.send(chat_id, f"❌ לא מתאים: {esc(v.reason)}", reply_to=mid)
        return
    fp = dedup.fingerprint(text, None, v.breeds, info.get("breed_text") or "")
    dup = dedup.find_duplicate(fp, state.setdefault("history", []))
    reply = format_alert(info, v, None, None)
    if dup:
        reply += f"\n\n♻️ נראה שכבר שלחתי לך את הכלב הזה ב-{time.strftime('%d/%m', time.localtime(dup['t']))}"
    else:
        state["history"].append(fp)
    tg.send(chat_id, reply, reply_to=mid)


def process_updates(tg: Telegram, state: dict):
    ups = tg.updates(state.get("tg_offset"))
    log(f"telegram: {len(ups)} new messages from chats {[u.get('message',{}).get('chat',{}).get('id') for u in ups]}")
    for u in ups:
        state["tg_offset"] = u["update_id"] + 1
        msg = u.get("message")
        if not msg:
            continue
        try:
            handle_message(tg, state, msg)
        except Exception as e:  # never let one message kill the run
            log("message error:", e)
            try:
                tg.send(msg["chat"]["id"], "משהו השתבש בבדיקה, נסה שוב בעוד כמה דקות 🙏")
            except Exception:
                pass


# ---------------------------------------------------------------- Scanning

def scan_sources(tg: Telegram, state: dict, chat_id):
    seen = set(state.setdefault("seen", []))
    health = state.setdefault("health", {})
    new_cards = []

    for src in SOURCES:
        h = health.setdefault(src["name"], {"fails": 0})
        try:
            cards = scrape.extract_cards(scrape.fetch(src["url"]), src)
            if not cards:
                raise RuntimeError("no listings found on page (blocked or layout changed?)")
            h.update(fails=0, last_count=len(cards), warned=False)
            queued = {c["key"] for c in new_cards}
            fresh = [c for c in cards if c["key"] not in seen and c["key"] not in queued]
            log(f"{src['name']}: {len(cards)} cards, {len(fresh)} new")
            if os.environ.get("DEBUG_SOURCE") and os.environ["DEBUG_SOURCE"] in src["url"]:
                html = scrape.fetch(src["url"])
                for c in cards[:4]:
                    log("   card:", c["url"], "|", c["text"][:150])
                import re as _re
                hrefs = sorted(set(_re.findall(r'href="([^"]+)"', html)))
                log("   hrefs sample:", [h for h in hrefs if "asp" in h][:60])
            new_cards += fresh
        except Exception as e:
            h["fails"] = h.get("fails", 0) + 1
            log(f"{src['name']}: FAILED ({h['fails']}x): {e}")
            if h["fails"] >= SOURCE_FAIL_ALERT_AFTER and not h.get("warned"):
                tg.send(chat_id, f"⚠️ המקור {esc(src['name'])} לא עובד כבר כמה שעות. "
                                 "אולי האתר חוסם או שינה מבנה. שאר המקורות ממשיכים כרגיל.")
                h["warned"] = True

    for i in range(0, len(new_cards), GEMINI_BATCH_SIZE):
        batch = new_cards[i:i + GEMINI_BATCH_SIZE]
        try:
            infos = gemini.extract_batch([{"id": str(n), "text": c["text"]} for n, c in enumerate(batch)])
        except Exception as e:
            log("Gemini batch failed, will retry next run:", e)
            continue  # not marked seen -> retried
        for n, card in enumerate(batch):
            info = infos.get(str(n))
            if info is None:
                continue  # retry next run
            state["seen"].append(card["key"])
            seen.add(card["key"])
            v = rules.evaluate(info)
            log(f"  {v.status}: {info.get('breed_text')} | age {info.get('age_min_months')}-{info.get('age_max_months')}m"
                f" | ₪{info.get('price_ils')} | {v.reason}")
            if v.status == "skip":
                continue
            fp = dedup.fingerprint(card["text"], card["image"], v.breeds, info.get("breed_text") or "")
            if dedup.find_duplicate(fp, state.setdefault("history", [])):
                log("duplicate skipped:", card["url"])
                continue
            tg.send(chat_id, format_alert(info, v, card["url"], card["source"]), photo=card["image"])
            state["history"].append(fp)
            log(f"ALERT ({v.status}):", card["url"])


def main():
    tg = Telegram(os.environ["TELEGRAM_BOT_TOKEN"])
    state = load_state()
    try:
        process_updates(tg, state)
        chat_id = os.environ.get("TELEGRAM_CHAT_ID") or state.get("chat_id")
        if not chat_id:
            log("No chat registered yet. Ask your friend to open the bot and press Start.")
            return
        scan_sources(tg, state, chat_id)
        state["last_run"] = int(time.time())
    finally:
        save_state(state)


if __name__ == "__main__":
    sys.exit(main())
