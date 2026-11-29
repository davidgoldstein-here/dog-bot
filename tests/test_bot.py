import time

from dogbot import dedup, rules, scrape
from dogbot.config import SOURCES
from dogbot.telegram import fmt_age, format_alert


def info(**kw):
    base = dict(is_dog_listing=True, breeds=["cocker_spaniel"], breed_text="קוקר ספניאל",
                is_mix=False, age_min_months=3, age_max_months=3, price_ils=2000,
                is_free=False, city="ירושלים", sex="זכר", summary="גור רגוע")
    base.update(kw)
    return base


def test_cocker_match():
    assert rules.evaluate(info()).status == "match"


def test_cocker_over_budget():
    v = rules.evaluate(info(price_ils=3000))
    assert v.status == "skip" and "3,000" in v.reason


def test_golden_lower_budget():
    assert rules.evaluate(info(breeds=["golden_retriever"], price_ils=2000)).status == "skip"
    assert rules.evaluate(info(breeds=["golden_retriever"], price_ils=1500)).status == "match"


def test_cocker_mix_gets_cocker_budget():
    assert rules.evaluate(info(breeds=["cocker_spaniel", "other"], is_mix=True, price_ils=2400)).status == "match"


def test_wrong_breed_and_not_listing():
    assert rules.evaluate(info(breeds=["other"], breed_text="בוקסר")).status == "skip"
    assert rules.evaluate(info(is_dog_listing=False)).status == "skip"


def test_age_rules():
    assert rules.evaluate(info(age_min_months=60, age_max_months=60)).status == "skip"
    v = rules.evaluate(info(age_min_months=24, age_max_months=84))  # Yad2 "בוגר 2-7"
    assert v.status == "possible" and "גיל מדויק" in v.missing
    assert rules.evaluate(info(age_min_months=None, age_max_months=None)).status == "possible"


def test_missing_price_and_free():
    v = rules.evaluate(info(price_ils=None))
    assert v.status == "possible" and v.missing == ["מחיר"]
    assert rules.evaluate(info(price_ils=None, is_free=True)).status == "match"


def test_aussie_warning():
    v = rules.evaluate(info(breeds=["australian_shepherd"], price_ils=1000))
    assert v.status == "match" and v.warnings


def test_phones():
    assert dedup.phones("call 052-123-4567 or 0521234567") == ["0521234567"]
    assert dedup.phones("price 1500") == []


def test_dedup_phone_same_breed():
    a = dedup.fingerprint("גור קוקר מקסים 052-1234567", None, ["cocker_spaniel"], "x")
    b = dedup.fingerprint("קוקר חדש לגמרי טקסט אחר 0521234567", None, ["cocker_spaniel"], "x")
    c = dedup.fingerprint("גולדן 0521234567", None, ["golden_retriever"], "x")
    assert dedup.find_duplicate(b, [a])
    assert dedup.find_duplicate(c, [a]) is None


def test_dedup_similar_text():
    t1 = "קוקר ספניאל בן שנה מחונך לצרכים אוהב ילדים מחוסן ושבב עובר דירה ולא יכול להמשיך לגדל"
    t2 = t1 + " !!! דחוף"
    a = dedup.fingerprint(t1, None, ["cocker_spaniel"], "x")
    b = dedup.fingerprint(t2, None, ["cocker_spaniel"], "x")
    assert dedup.find_duplicate(b, [a])
    other = dedup.fingerprint("גולדן רטריבר גורים מהמגדל בצפון עם תעודות ושבב וחיסונים מלאים כולם", None, ["cocker_spaniel"], "x")
    assert dedup.find_duplicate(other, [a]) is None


def test_dedup_window():
    a = dedup.fingerprint("x", "http://img/1.jpg", ["corgi"], "x")
    a["t"] = int(time.time()) - 40 * 86400
    b = dedup.fingerprint("y", "http://img/1.jpg", ["corgi"], "x")
    assert dedup.find_duplicate(b, [a]) is None


YAD2_HTML = """
<html><body><div class="feed">
 <div class="card"><a href="/pets/item/abc123"><img src="https://img.yad2.co.il/1.jpg">
   <span>2,000 ₪</span><span>ירושלים</span><span>קוקר ספניאל</span><span>זכר גור - עד 9 חודשים</span></a></div>
 <div class="card"><a href="/pets/item/zzz999"><img src="/2.jpg">
   <span>לא צוין מחיר</span><span>חולון</span><span>טרייר</span></a></div>
 <a href="/pets/item/abc123">duplicate link</a>
</div></body></html>
"""


def test_extract_cards_yad2():
    cards = scrape.extract_cards(YAD2_HTML, SOURCES[0])
    assert [c["key"].split("|")[1] for c in cards] == ["abc123", "zzz999"]
    assert "קוקר" in cards[0]["text"] and "טרייר" not in cards[0]["text"]
    assert cards[0]["url"] == "https://www.yad2.co.il/pets/item/abc123"
    assert cards[1]["image"] == "https://www.yad2.co.il/2.jpg"


def test_format_alert():
    v = rules.evaluate(info(price_ils=None))
    msg = format_alert(info(price_ils=None), v, "https://x/1", "Yad2")
    assert "אולי מתאים" in msg and "למודעה" in msg
    assert fmt_age(0, 9) == "עד 9 חודשים" and fmt_age(18, 18) == "1.5 שנים"
