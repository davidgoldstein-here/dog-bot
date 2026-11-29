"""Detect the same dog posted again (new link, same phone/photo/text)."""
import hashlib
import re
import time

from .config import DUPLICATE_WINDOW_DAYS

PHONE_RE = re.compile(r"(?<!\d)(0(?:5\d|[2-4]|[89]|7\d))[-\s.]?(\d{3})[-\s.]?(\d{3,4})(?!\d)")
WORD_RE = re.compile(r"[\w֐-׿]+")
SKETCH_K = 48


def _h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def phones(text: str) -> list:
    out = set()
    for m in PHONE_RE.finditer(text or ""):
        num = "".join(m.groups())
        if 9 <= len(num) <= 10:
            out.add(num)
    return sorted(out)


def sketch(text: str) -> list:
    """Bottom-k MinHash sketch of word 3-shingles."""
    words = [w.lower() for w in WORD_RE.findall(text or "")]
    if len(words) < 3:
        shingles = {" ".join(words)} if words else set()
    else:
        shingles = {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}
    hashes = sorted({int(hashlib.md5(s.encode()).hexdigest()[:8], 16) for s in shingles})
    return hashes[:SKETCH_K]


def similarity(a: list, b: list) -> float:
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    union_k = sorted(sa | sb)[:SKETCH_K]
    both = sum(1 for h in union_k if h in sa and h in sb)
    return both / len(union_k)


def fingerprint(text: str, image_url: str | None, breeds: list, label: str) -> dict:
    return {
        "t": int(time.time()),
        "ph": [_h(p) for p in phones(text)],
        "img": [_h(image_url)] if image_url else [],
        "sk": sketch(text),
        "br": sorted(breeds),
        "label": label,
    }


def find_duplicate(fp: dict, history: list) -> dict | None:
    cutoff = time.time() - DUPLICATE_WINDOW_DAYS * 86400
    for old in reversed(history):
        if old["t"] < cutoff:
            continue
        if set(fp["img"]) & set(old["img"]):
            return old
        if set(fp["ph"]) & set(old["ph"]) and set(fp["br"]) & set(old["br"]):
            return old
        if len(fp["sk"]) >= 8 and similarity(fp["sk"], old["sk"]) >= 0.5:
            return old
    return None


def prune(history: list, keep: int = 800) -> list:
    cutoff = time.time() - DUPLICATE_WINDOW_DAYS * 86400
    return [h for h in history if h["t"] >= cutoff][-keep:]
