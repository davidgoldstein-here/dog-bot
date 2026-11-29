"""Pull listing cards (link + nearby text + photo) out of a listing page."""
import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from .config import USER_AGENT

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "he-IL,he;q=0.9,en;q=0.8",
}


def fetch(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.text


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def extract_cards(html: str, source: dict) -> list:
    """Return [{key, url, text, image}] for each listing link on the page."""
    soup = BeautifulSoup(html, "html.parser")
    pattern = re.compile(source["link"])
    cards, seen = [], set()

    for a in soup.find_all("a", href=True):
        m = pattern.search(a["href"])
        if not m:
            continue
        item_id = (m.group(1) if m.groups() else None) or m.group(0)
        key = f"{source['base']}|{item_id}"
        if key in seen:
            continue
        seen.add(key)

        # Climb to the card container: stop before a parent that holds another listing.
        node = a
        for _ in range(6):
            parent = node.parent
            if parent is None or parent.name in ("body", "html"):
                break
            other_ids = {
                ((pm.group(1) if pm.groups() else None) or pm.group(0))
                for x in parent.find_all("a", href=True)
                if (pm := pattern.search(x["href"]))
            }
            if len(other_ids) > 1:
                break
            node = parent
            if len(_clean(node.get_text(" "))) > 400:
                break

        text = _clean(node.get_text(" "))[:1200]
        image = None
        for img in node.find_all("img"):
            src = img.get("src") or img.get("data-src") or ""
            if src and not src.startswith("data:") and not src.endswith(".svg"):
                image = urljoin(source["base"], src)
                break

        cards.append({
            "key": key,
            "url": urljoin(source["base"], a["href"]),
            "text": text,
            "image": image,
            "source": source["name"],
        })
    return cards
