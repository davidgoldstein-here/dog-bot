"""Everything you might want to tweak lives here."""

# ---- What the friend is looking for -------------------------------------

# Breed keys Gemini is allowed to return. Mixes of these count too.
TARGET_BREEDS = {
    "cocker_spaniel": {"he": "קוקר ספניאל", "max_price": 2500},
    "golden_retriever": {"he": "גולדן רטריבר", "max_price": 1500},
    "corgi": {"he": "קורגי", "max_price": 1500},
    "australian_shepherd": {"he": "רועה אוסטרלי", "max_price": 1500},
}

# Breeds that get a "high energy" warning on the alert.
HIGH_ENERGY_BREEDS = {"australian_shepherd"}

MAX_AGE_MONTHS = 48  # 4 years

# Same phone / same photo / near-identical text within this window = same dog.
DUPLICATE_WINDOW_DAYS = 30

# ---- Where to look --------------------------------------------------------
# url: the listing page to scan
# link: regex that matches links to single listings (group 1 = listing id)
SOURCES = [
    {
        "name": "Yad2 (מכירה)",
        "url": "https://www.yad2.co.il/pets/sale?species=1",
        "link": r"/pets/item/([a-z0-9]+)",
        "base": "https://www.yad2.co.il",
        "context": "Yad2 dogs-for-sale section: every item is a dog offered for sale.",
    },
    {
        "name": "Yad2 (למסירה)",
        "url": "https://www.yad2.co.il/pets/adoption?species=1",
        "link": r"/pets/item/([a-z0-9]+)",
        "base": "https://www.yad2.co.il",
        "context": "Yad2 dogs-given-away section: every item is a dog given away for free.",
    },
    {
        "name": "Yad4 (אימוץ)",
        "url": "https://www.yad4.co.il/search?type=%D7%9B%D7%9C%D7%91",
        "link": r"/animal/([0-9a-f]{24})",
        "base": "https://www.yad4.co.il",
        "context": "Yad4 rescue adoption site: every item is a dog up for adoption (small adoption fee, price unknown).",
    },
    {
        "name": "Agora (אימוץ כלבים)",
        "url": "https://www.agora.co.il/toGet.asp?searchType=subCategory&dealType=1&iseek=80009",
        "link": r"/cache/\d{4}-\d{2}/(\d+)_o\.asp",
        "base": "https://www.agora.co.il",
        "context": "Agora free-giveaway dog section: every item is a dog given away for free. Titles are short; the word after the breed is the city, then the post age.",
    },
]

# After this many failed runs in a row, the bot warns you that a source broke.
SOURCE_FAIL_ALERT_AFTER = 12

# Gemini models to try, in order (first one that exists wins).
GEMINI_MODELS = ["gemini-flash-lite-latest", "gemini-3-flash-preview", "gemini-flash-latest", "gemma-4-31b-it"]
GEMINI_BATCH_SIZE = 12

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
