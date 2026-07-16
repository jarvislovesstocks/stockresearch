# ============================================================
#  Part 2 — configuration
#  This is the ONLY file you edit to add/remove sources.
# ============================================================

# X accounts to read via Apify (no @ symbol)
X_ACCOUNTS = [
    "semianalysis_",
    "melvininvests",
    "polarislog",        # posts in Korean — Gemini reads it natively
    "pequityresearch",
    "firstadopter",
    "sean_________",
    "analysisop",
    "dnystedt",
]

# Same Apify actor Part 1 uses (Kaito tweet scraper)
APIFY_ACTOR_ID = "kaitoeasyapi~twitter-x-data-tweet-scraper-pay-per-result-cheapest"

# Safety cap: max total tweets per run across ALL accounts.
# Kaito charges per result, so this is also a cost cap.
# 200 = ~25 per account, plenty for 24 hours.
APIFY_MAX_ITEMS = 200

# NOTE: unlike Part 1, we do NOT filter by language ("lang": "en").
# polarislog posts in Korean — Gemini reads Korean natively, so we
# want those posts kept, not thrown away by Apify.

# News sources.
# Each source gets a LIST of candidate feed URLs. Feeds move and die,
# so the collector tries each URL in order and uses the first one
# that responds with real articles. All 7 verified working 2026-07-09.
NEWS_FEEDS = {
    "IEEE Spectrum": [
        "https://spectrum.ieee.org/feeds/feed.rss",
        "https://spectrum.ieee.org/rss/fulltext",
    ],
    "SemiEngineering": [
        "https://semiengineering.com/feed/",
    ],
    "MIT Technology Review": [
        "https://www.technologyreview.com/feed/",
    ],
    "SemiAnalysis": [
        "https://semianalysis.substack.com/feed",
        "https://www.semianalysis.com/feed",
    ],
    "Xinhua (via Google News)": [
        "https://news.google.com/rss/search?q=site:english.news.cn+(semiconductor+OR+AI+OR+robotics+OR+chips)&hl=en-US&gl=US&ceid=US:en",
    ],
    "Reuters Tech (via Google News)": [
        "https://news.google.com/rss/search?q=site:reuters.com+technology&hl=en-US&gl=US&ceid=US:en",
    ],
    "Digitimes": [
        "https://www.digitimes.com/rss/daily.xml",
    ],
}

# How far back to collect (Part 2's whole job = the last 24 hours)
HOURS_LOOKBACK = 24

# Pretend to be a normal browser — some sites block "python" requests
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0 Safari/537.36"
    )
}
