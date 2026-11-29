"""Gemini (free tier) reads messy Hebrew/English posts and returns structured facts."""
import base64
import json
import os
import time

import requests

from .config import GEMINI_MODELS, TARGET_BREEDS

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

FIELDS = f"""For each post return an object with:
- id: the id you were given
- is_dog_listing: true only if a specific dog/puppy (or litter) is offered for sale, adoption or rehoming. false for "looking for a dog" posts, lost/found dogs, services, food, accessories, or non-dogs.
- breeds: list of breed keys from {sorted(TARGET_BREEDS)} that apply (a mix of cocker counts as cocker_spaniel). Use ["other"] if none apply.
- breed_text: the breed as written in the post (short)
- is_mix: true if mixed breed
- age_min_months, age_max_months: integers or null. Exact age -> both equal. A range like "גור - עד 9 חודשים" -> 0 and 9. "צעיר - 9 חודשים עד 24 חודשים" -> 9 and 24. "בוגר - 7-2 שנים" -> 24 and 84. "גורים" with no age -> 0 and 6. Unknown -> null.
- price_ils: integer price in shekels, or null if no price is stated. Ignore phone numbers.
- is_free: true if given away free (למסירה / ללא תשלום). Adoption with a fee is not free; put the fee in price_ils.
- city: city/area or null
- sex: "זכר" / "נקבה" / null
- summary: one short Hebrew sentence about the dog (temperament, energy level, vaccinated etc.)
"""


def _parse_json(text: str):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=0)
        end = max(text.rfind("}"), text.rfind("]")) + 1
        return json.loads(text[start:end])


def _call(parts: list) -> dict:
    key = os.environ["GEMINI_API_KEY"]
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
    }
    models = [os.environ["GEMINI_MODEL"]] if os.environ.get("GEMINI_MODEL") else GEMINI_MODELS
    last_err = None
    for model in models:
        cfg = dict(body["generationConfig"], thinkingConfig={"thinkingBudget": 0})
        for attempt in range(3):
            try:
                r = requests.post(API.format(model=model), params={"key": key},
                                  json=dict(body, generationConfig=cfg), timeout=150)
            except requests.exceptions.Timeout:
                last_err = f"{model}: timeout"
                print("GEMINI", last_err, flush=True)
                break  # try next model
            if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in cfg:
                cfg = {k: v for k, v in cfg.items() if k != "thinkingConfig"}
                continue
            if r.status_code == 400 and ("mime" in r.text.lower() or "json" in r.text.lower()) \
                    and "responseMimeType" in cfg:
                cfg = {k: v for k, v in cfg.items() if k != "responseMimeType"}
                continue
            if r.status_code == 404:
                last_err = f"{model}: not found {r.text[:150]}"
                print("GEMINI", last_err, flush=True)
                break
            if r.status_code in (429, 500, 503):
                last_err = f"{model}: {r.status_code} {r.text[:200]}"
                print("GEMINI", last_err, flush=True)
                if attempt >= 1:
                    break  # overloaded / rate limited: move to the next model
                time.sleep(10)
                continue
            if r.status_code != 200:
                last_err = f"{model}: {r.status_code} {r.text[:300]}"
                print("GEMINI", last_err, flush=True)
                break
            parts = r.json()["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            return _parse_json(text)
    try:
        lr = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                          params={"key": key, "pageSize": 200}, timeout=30)
        names = [m["name"] for m in lr.json().get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
        print("GEMINI available models:", names if names else lr.text[:300], flush=True)
    except Exception as e:
        print("GEMINI list failed:", e, flush=True)
    raise RuntimeError(f"Gemini failed: {last_err}")


def extract_batch(cards: list) -> dict:
    """cards: [{id, text}] -> {id: info}"""
    posts = "\n\n".join(f"### id={c['id']}\n{c['text']}" for c in cards)
    prompt = (
        "You read Israeli pet classified listings (mostly Hebrew). "
        + FIELDS
        + '\nReturn JSON: {"items": [ ... one object per post ... ]}\n\nPOSTS:\n'
        + posts
    )
    data = _call([{"text": prompt}])
    items = data.get("items", data if isinstance(data, list) else [])
    return {str(i.get("id")): i for i in items}


def extract_single(text: str, image_bytes: bytes | None = None, mime: str = "image/jpeg") -> dict:
    prompt = (
        "This is a single post (text and/or screenshot), usually from a Facebook dog group in Israel. "
        + FIELDS
        + '\nAlso add "enough_info": false if the input is just a link or is unreadable.\n'
        'Return one JSON object with id="1".\n\nPOST TEXT:\n' + (text or "(none)")
    )
    parts = [{"text": prompt}]
    if image_bytes:
        parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(image_bytes).decode()}})
    data = _call(parts)
    if isinstance(data, dict) and "items" in data and data["items"]:
        return data["items"][0]
    if isinstance(data, list) and data:
        return data[0]
    return data
