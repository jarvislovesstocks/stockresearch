# ============================================================
#  Part 2 — database layer (stage 4)
#
#  Two tables:
#    raw_items      = every post/article ever collected (the archive).
#                     Also how we skip duplicates between runs.
#    report_memory  = one short summary per past report, fed back
#                     into each new report for continuity.
# ============================================================

import re
import sqlite3
from html import unescape
from datetime import datetime, timezone

DB_PATH = "part2_memory.db"


def clean_html(text):
    """Strip HTML tags/junk from feed text. '<p>Hello <b>world</b></p>' -> 'Hello world'."""
    if not text:
        return ""
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text,
                  flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)      # remove all tags
    text = unescape(text)                      # &amp; -> &, etc.
    text = re.sub(r"\s+", " ", text).strip()   # collapse whitespace
    return text


def init_db(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS raw_items (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            dedup_key    TEXT UNIQUE,
            source       TEXT,
            title        TEXT,
            link         TEXT,
            published    TEXT,
            text         TEXT,
            collected_at TEXT
        )
    """)
    # Migration: add the 'reported' flag to databases created before it
    try:
        conn.execute("ALTER TABLE raw_items ADD COLUMN reported INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass   # column already exists
    conn.execute("""
        CREATE TABLE IF NOT EXISTS report_memory (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            date       TEXT,
            summary    TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    return conn


def save_items(conn, items):
    """
    Save collected items, cleaning HTML and skipping anything already
    stored on a previous run. Returns (new_items, duplicate_count).
    new_items = the cleaned items that were actually new today.
    """
    now = datetime.now(timezone.utc).isoformat()
    new_items, dupes = [], 0

    for item in items:
        # Dedup key: the link when there is one, otherwise source+title
        key = item.get("link") or f"{item['source']}|{item['title']}"
        cleaned = dict(item)
        cleaned["text"] = clean_html(item.get("text", ""))
        cleaned["title"] = clean_html(item.get("title", ""))
        try:
            conn.execute(
                "INSERT INTO raw_items "
                "(dedup_key, source, title, link, published, text, collected_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (key, cleaned["source"], cleaned["title"], cleaned.get("link", ""),
                 cleaned.get("published", ""), cleaned["text"], now),
            )
            new_items.append(cleaned)
        except sqlite3.IntegrityError:
            dupes += 1   # dedup_key already in the archive -> seen before

    conn.commit()
    return new_items, dupes


def save_report_summary(conn, summary):
    """Store the short memory-summary of a finished report."""
    now = datetime.now(timezone.utc)
    conn.execute(
        "INSERT INTO report_memory (date, summary, created_at) VALUES (?,?,?)",
        (now.date().isoformat(), summary, now.isoformat()),
    )
    conn.commit()


def get_past_summaries(conn, limit=7):
    """Most recent report summaries, newest first. This is the 'memory'."""
    rows = conn.execute(
        "SELECT date, summary FROM report_memory ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [{"date": r[0], "summary": r[1]} for r in rows]


def get_unreported_items(conn):
    """Everything collected but not yet covered by a saved report.
    This is what each report is built from — so items collected by a
    run that crashed are never lost, they carry over."""
    rows = conn.execute(
        "SELECT id, source, title, link, published, text "
        "FROM raw_items WHERE reported = 0 ORDER BY published"
    ).fetchall()
    return [{"id": r[0], "source": r[1], "title": r[2], "link": r[3],
             "published": r[4], "text": r[5]} for r in rows]


def mark_reported(conn, items):
    """Call ONLY after a report was successfully saved."""
    conn.executemany(
        "UPDATE raw_items SET reported = 1 WHERE id = ?",
        [(it["id"],) for it in items],
    )
    conn.commit()


def archive_stats(conn):
    """Small helper: how big is the archive?"""
    items = conn.execute("SELECT COUNT(*) FROM raw_items").fetchone()[0]
    reports = conn.execute("SELECT COUNT(*) FROM report_memory").fetchone()[0]
    return items, reports
