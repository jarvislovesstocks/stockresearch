# ============================================================
#  Part 2 — collector (stage 2: RSS news feeds)
#
#  Run this file directly to TEST every feed:
#      python collect.py
#
#  It prints a status line per source so we can see which
#  feed URLs actually work before building anything else.
# ============================================================

import time
from datetime import datetime, timedelta, timezone

import requests
import feedparser

from config import NEWS_FEEDS, HOURS_LOOKBACK, REQUEST_HEADERS


def fetch_feed(url):
    """Download one RSS feed and parse it. Returns feedparser result or None."""
    try:
        resp = requests.get(url, headers=REQUEST_HEADERS, timeout=15)
        if resp.status_code != 200:
            return None
        parsed = feedparser.parse(resp.content)
        # A working feed has at least one entry
        if not parsed.entries:
            return None
        return parsed
    except Exception:
        return None


def entry_datetime(entry):
    """Get an entry's publish time as a timezone-aware datetime, or None."""
    for field in ("published_parsed", "updated_parsed"):
        t = entry.get(field)
        if t:
            return datetime(*t[:6], tzinfo=timezone.utc)
    return None


def entry_text(entry):
    """Pull the fullest text the feed offers (full article > summary > title)."""
    if entry.get("content"):
        return entry.content[0].get("value", "")
    return entry.get("summary", "") or entry.get("title", "")


def collect_news():
    """
    Fetch every news source in config.NEWS_FEEDS.

    Returns (items, statuses):
      items    = list of dicts: source, title, link, published, text
      statuses = list of human-readable strings, one per source
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=HOURS_LOOKBACK)
    items, statuses = [], []

    for source, candidate_urls in NEWS_FEEDS.items():
        parsed, used_url = None, None
        for url in candidate_urls:
            parsed = fetch_feed(url)
            if parsed:
                used_url = url
                break

        if not parsed:
            statuses.append(f"FAILED  {source}  (no candidate URL responded)")
            continue

        fresh, undated, total = 0, 0, len(parsed.entries)
        for entry in parsed.entries:
            when = entry_datetime(entry)
            if when is None:
                undated += 1
                continue
            if when < cutoff:
                continue
            items.append({
                "source": source,
                "title": entry.get("title", "(no title)"),
                "link": entry.get("link", ""),
                "published": when.isoformat(),
                "text": entry_text(entry),
            })
            fresh += 1

        note = f", {undated} undated skipped" if undated else ""
        statuses.append(
            f"OK      {source}  ({total} entries, {fresh} from last "
            f"{HOURS_LOOKBACK}h{note})  ->  {used_url}"
        )
        time.sleep(1)  # be polite between sources

    return items, statuses


if __name__ == "__main__":
    print(f"Testing {len(NEWS_FEEDS)} news feeds "
          f"(lookback: {HOURS_LOOKBACK}h)...\n")

    items, statuses = collect_news()

    for line in statuses:
        print(line)

    print(f"\nTotal fresh items collected: {len(items)}")

    # Show a small sample so we can eyeball the data quality
    for item in items[:5]:
        preview = item["text"][:80].replace("\n", " ")
        print(f"  - [{item['source']}] {item['title'][:70]}")
        print(f"      {preview}...")

    # Rough size estimate: ~4 characters per token
    total_chars = sum(len(i["text"]) + len(i["title"]) for i in items)
    print(f"\nRough size of today's news haul: "
          f"~{total_chars // 4:,} tokens (news only, X not included yet)")
