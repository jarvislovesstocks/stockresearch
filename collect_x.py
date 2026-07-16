# ============================================================
#  Part 2 — X collector (stage 3)
#  Adapted from Part 1's working Apify code, with two changes:
#    1. No "lang: en" filter  -> Korean posts (polarislog) are kept
#    2. Filters out "mock_tweet" filler that Kaito pads in
#
#  Run this file directly to TEST it:
#      python collect_x.py
#
#  Needs a .env file in this folder containing:
#      APIFY_API_TOKEN=your_token_here
#  (same token as Part 1 — copy the line from Part 1's .env)
# ============================================================

import os
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv

from config import X_ACCOUNTS, APIFY_ACTOR_ID, APIFY_MAX_ITEMS, HOURS_LOOKBACK

load_dotenv()


def _extract_field(item, *names):
    """Grab the first present, non-empty field (Kaito's field names vary)."""
    for n in names:
        if n in item and item[n]:
            return item[n]
    return None


def _parse_date(raw):
    """Parse the various date formats Apify actors return into UTC datetime."""
    if not raw:
        return None
    if isinstance(raw, (int, float)):
        try:
            return datetime.fromtimestamp(raw, tz=timezone.utc)
        except Exception:
            return None
    s = str(raw).strip()
    for fmt in ("%a %b %d %H:%M:%S %z %Y", "%Y-%m-%dT%H:%M:%S.%fZ",
                "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def collect_x():
    """
    Pull the last 24h of posts for all accounts in ONE Apify run
    (one call = one minimum charge, no matter how many accounts).

    Returns (items, report) where items are dicts shaped exactly like
    the news collector's output: source, title, link, published, text.
    """
    token = os.environ.get("APIFY_API_TOKEN", "").strip()
    if not token:
        raise SystemExit(
            "\nMissing APIFY_API_TOKEN.\n"
            "Create a file named  .env  in this folder containing:\n"
            "    APIFY_API_TOKEN=your_token_here\n"
            "(copy the same line from Part 1's .env file)\n"
        )

    cutoff = datetime.now(timezone.utc) - timedelta(hours=HOURS_LOOKBACK)
    since_str = cutoff.strftime("%Y-%m-%d_%H:%M:%S_UTC")

    url = (
        f"https://api.apify.com/v2/acts/{APIFY_ACTOR_ID}"
        f"/run-sync-get-dataset-items?token={token}"
    )
    payload = {
        "searchTerms": [f"from:{h} since:{since_str}" for h in X_ACCOUNTS],
        "maxItems": APIFY_MAX_ITEMS,
        "sort": "Latest",
        # deliberately NO "lang" key — we want Korean posts too
    }

    print(f"Asking Apify for posts from {len(X_ACCOUNTS)} accounts "
          f"(last {HOURS_LOOKBACK}h)... this can take a minute.")
    resp = requests.post(url, json=payload, timeout=300)
    if resp.status_code not in (200, 201):
        raise SystemExit(f"Apify returned HTTP {resp.status_code}: {resp.text[:300]}")
    raw_items = resp.json()
    if not isinstance(raw_items, list):
        raise SystemExit(f"Unexpected Apify response shape: {type(raw_items)}")

    handle_map = {h.lower(): h for h in X_ACCOUNTS}
    per_account = {h: 0 for h in X_ACCOUNTS}
    mock_count = 0
    items = []

    for item in raw_items:
        # Filter Kaito's paid filler ("mock_tweet" rows are ads, not tweets)
        if item.get("type") == "mock_tweet" or item.get("id") == -1:
            mock_count += 1
            continue

        author_obj = item.get("author") or item.get("user") or {}
        author = (
            _extract_field(item, "userName", "username", "screen_name", "authorUsername")
            or _extract_field(author_obj, "userName", "screen_name", "username", "handle")
        )
        if not author:
            continue
        canonical = handle_map.get(str(author).lstrip("@").lower())
        if not canonical:
            continue  # not one of our accounts

        text = _extract_field(item, "text", "full_text", "fullText", "content")
        if not text:
            continue

        when = _parse_date(_extract_field(item, "createdAt", "created_at", "date", "timestamp"))
        if when is None or when < cutoff:
            continue

        items.append({
            "source": f"X @{canonical}",
            "title": text[:80],
            "link": _extract_field(item, "url", "twitterUrl", "tweetUrl") or "",
            "published": when.isoformat(),
            "text": text,
        })
        per_account[canonical] += 1

    report = {
        "raw_returned": len(raw_items),
        "mock_filtered": mock_count,
        "kept": len(items),
        "per_account": per_account,
    }
    return items, report


if __name__ == "__main__":
    items, report = collect_x()

    print(f"\nApify returned {report['raw_returned']} rows "
          f"({report['mock_filtered']} mock/filler rows filtered out)")
    print(f"Real posts kept from last {HOURS_LOOKBACK}h: {report['kept']}\n")

    for handle, count in report["per_account"].items():
        flag = "" if count else "   <- nothing in 24h (or check spelling)"
        print(f"  @{handle}: {count} posts{flag}")

    print("\nSample posts:")
    for item in items[:5]:
        preview = item["text"][:90].replace("\n", " ")
        print(f"  - [{item['source']}] {preview}...")

    total_chars = sum(len(i["text"]) for i in items)
    print(f"\nRough size of today's X haul: ~{total_chars // 4:,} tokens")
