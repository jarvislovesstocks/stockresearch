# ============================================================
#  Part 2 — Gemini summarizer (stage 6)
#
#  Talks to Gemini's free tier over plain HTTPS (no SDK needed).
#  Normal days: ONE request with everything in it (no trimming).
#  Freak huge days: automatically splits into batches, takes
#  notes on each, then combines — still reads every word.
#
#  Needs in .env:   GEMINI_API_KEY=your_key_here
# ============================================================

import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

# Google retires model names often. We try these IN ORDER and use the
# first one that exists. If the top one ever 404s, we fall through
# automatically instead of crashing. Add new names to the TOP over time.
MODEL_CANDIDATES = [
    "gemini-3.5-flash",         # stable successor (GA May 2026)
    "gemini-3-flash-preview",   # preview line, has a free tier
    "gemini-2.5-flash-lite",    # older but cheap/free fallback
    "gemini-2.5-flash",         # legacy (works for older API keys)
]

def _api_url(model):
    return (f"https://generativelanguage.googleapis.com/v1beta/"
            f"models/{model}:generateContent")

# If a day's content estimates above this, switch to batch mode.
# Chosen to stay safely under the free tier's tokens-per-minute cap.
SINGLE_PASS_TOKEN_LIMIT = 150_000


def _api_key():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit(
            "\nMissing GEMINI_API_KEY.\n"
            "Add this line to your .env file (key from aistudio.google.com):\n"
            "    GEMINI_API_KEY=your_key_here\n"
        )
    return key


_working_model = None   # remembered after the first success this run

def call_gemini(prompt, max_output_tokens=32768):
    """One Gemini request. Tries candidate models until one exists,
    and retries politely on rate limits."""
    global _working_model
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": max_output_tokens},
    }
    models = [_working_model] if _working_model else MODEL_CANDIDATES

    for model in models:
        for attempt in range(4):
            resp = requests.post(
                _api_url(model), params={"key": _api_key()},
                json=body, timeout=300,
            )
            if resp.status_code == 404:
                print(f"  (model '{model}' not available on this key — "
                      f"trying next candidate...)")
                break   # next model
            if resp.status_code == 429:
                wait = 35 * (attempt + 1)
                print(f"  (rate limit hit — waiting {wait}s and retrying...)")
                time.sleep(wait)
                continue
            if resp.status_code != 200:
                raise SystemExit(
                    f"Gemini returned HTTP {resp.status_code}: {resp.text[:400]}"
                )
            data = resp.json()
            try:
                parts = data["candidates"][0]["content"]["parts"]
            except (KeyError, IndexError):
                raise SystemExit(
                    f"Unexpected Gemini response shape: {str(data)[:400]}")
            if _working_model != model:
                _working_model = model
                print(f"  (using model: {model})")
            if data["candidates"][0].get("finishReason") == "MAX_TOKENS":
                print("  ⚠ WARNING: the response hit the output length limit "
                      "and was CUT OFF. Raise max_output_tokens in "
                      "summarize.py.")
            return "".join(p.get("text", "") for p in parts)
        else:
            raise SystemExit("Gemini rate limit persisted after several "
                             "retries — try again in a few minutes.")
    raise SystemExit(
        "None of the candidate Gemini models are available on this key.\n"
        "Check https://ai.google.dev/gemini-api/docs/models for current "
        "model names and add one to MODEL_CANDIDATES in summarize.py.")


def estimate_tokens(text):
    return len(text) // 4


def format_items(items):
    """Turn collected items into one big text block, grouped by source."""
    by_source = {}
    for it in items:
        by_source.setdefault(it["source"], []).append(it)

    blocks = []
    for source, group in by_source.items():
        lines = [f"===== SOURCE: {source} ({len(group)} items) ====="]
        for it in group:
            lines.append(f"\n--- {it['title']}")
            if it.get("published"):
                lines.append(f"    published: {it['published']}")
            if it.get("link"):
                lines.append(f"    link: {it['link']}")
            if it.get("text") and it["text"] != it["title"]:
                lines.append(f"    {it['text']}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


RULES = """
=== HOW TO WRITE (CRITICAL RULES) ===
1. AUDIENCE: a smart teenager who is brand new to investing. Every technical
   or industry term gets an immediate plain-English explanation in parentheses,
   every single time it first appears. Terms that always need explaining
   include: foundry, fab, wafer, node, HBM, CoWoS, packaging, substrate,
   hyperscaler, data center capex, GPU, accelerator, inference, training,
   export controls, EDA, IP, yield, market cap, guidance, earnings beat.
   WRONG: "TSMC's CoWoS capacity is constraining HBM supply."
   RIGHT: "TSMC's CoWoS capacity (an advanced way of packaging chips together)
   is limiting how much HBM (a special super-fast memory used in AI chips)
   can ship."

2. NEVER MAKE THINGS UP: you may only state facts that literally appear in
   the content above. Never add a number, price, percentage, or reason that
   is not written in the source. If a post is vague, say it is vague. If a
   post asks a question, report it as a question, not a recommendation.
   A made-up number is the worst possible error — real money may be at risk.

3. NON-ENGLISH POSTS: some posts are in Korean. Translate them and include
   them exactly like English posts if they are market-relevant.

4. SKIP NOISE: personal chit-chat, jokes with no market point, thank-you
   posts, and retweets with no comment do not belong in the report at all.

5. XINHUA CAUTION: Xinhua is Chinese state media. Report its items as
   "China's official position is..." rather than as neutral fact.

6. LINKS: when covering a specific article or post, include its link in
   markdown, like [Digitimes](http://example.com), so the reader can click
   through to the original.

7. Past-report memory (if provided) is READ-ONLY background so you
   understand ongoing stories. Never present old news as today's news, and
   never attribute anything to an account based on memory alone. When
   today's news continues a past story, say so ("this continues...").
"""

REPORT_FORMAT = """
=== REPORT FORMAT (markdown) ===
# Daily Market Report — {date}

## The Big Picture
3-6 sentences: the most important things that happened in the last 24 hours,
in plain language. What would you tell a friend at lunch?

## AI
Everything AI-related, most important first. Concrete events (announcements,
launches, deals, big claims by known analysts) before vague musings.

## Semiconductors
Same treatment for chip news: companies, supply chain, manufacturing, memory.

## Robotics & Supply Chain
Same treatment. Include factory automation and hardware supply chain items.

## Other Notable
Anything market-relevant that didn't fit above. Keep it short.

## Watch List
Companies that sources were POSITIVE about today (said good things, expect
them to do well, or are buying). Two lines:
Positive from X: $TICK1, $TICK2 (or "none today")
Positive from News: $TICK3 (or "none today")
Rules: positive sentiment only — a mere mention or a question is NOT positive.
Never carry tickers over from past days. Then this exact sentence:
"Positive mentions are not a guarantee or advice to buy — always do your own research."

## New Words Today
The 5-10 most useful terms that came up, each with a one-line plain
explanation. Skip terms already explained in past reports' memory if
they were listed there.
"""


def build_report_prompt(items_text, memory_text, date_str):
    memory_block = ""
    if memory_text:
        memory_block = (
            "\n=== MEMORY: SUMMARIES OF YOUR PAST REPORTS (READ-ONLY) ===\n"
            + memory_text
        )
    return (
        "You are a patient market tutor. Below is EVERYTHING collected in the "
        "last 24 hours from expert X accounts and tech-industry news sources, "
        "on the themes of AI, semiconductors, and robotics. Read all of it and "
        "write today's report.\n\n"
        "=== TODAY'S CONTENT ===\n"
        + items_text
        + memory_block
        + RULES
        + REPORT_FORMAT.replace("{date}", date_str)
    )


def build_notes_prompt(batch_text, batch_num, total_batches):
    return (
        f"You are preparing notes for a market report. This is batch "
        f"{batch_num} of {total_batches} of today's collected content. "
        "Write DETAILED notes on every market-relevant item below: what "
        "happened, who said it, numbers mentioned (only numbers that "
        "literally appear), links, and sentiment. Skip pure chit-chat. "
        "Translate non-English posts. Do not summarize away details — these "
        "notes are the only thing the report writer will see.\n\n"
        + batch_text
    )


def split_into_batches(items, max_tokens):
    """Split items into batches, each under max_tokens (estimated)."""
    batches, current, current_size = [], [], 0
    for it in items:
        size = estimate_tokens(it.get("text", "") + it.get("title", "")) + 20
        if current and current_size + size > max_tokens:
            batches.append(current)
            current, current_size = [], 0
        current.append(it)
        current_size += size
    if current:
        batches.append(current)
    return batches


def generate_report(items, past_summaries, date_str):
    """The main entry point. Returns the finished report markdown."""
    memory_text = "\n\n".join(
        f"[{s['date']}]\n{s['summary']}" for s in past_summaries
    )

    items_text = format_items(items)
    total = estimate_tokens(items_text)

    if total <= SINGLE_PASS_TOKEN_LIMIT:
        print(f"  Content ≈ {total:,} tokens — single pass, everything in "
              f"one request.")
        prompt = build_report_prompt(items_text, memory_text, date_str)
        return call_gemini(prompt)

    # Huge day: batch mode. Still reads everything — just in stages.
    batches = split_into_batches(items, SINGLE_PASS_TOKEN_LIMIT - 5000)
    print(f"  Content ≈ {total:,} tokens — big day! Using {len(batches)} "
          f"batches, then combining.")
    notes = []
    for i, batch in enumerate(batches, 1):
        print(f"  Taking notes on batch {i}/{len(batches)}...")
        notes.append(call_gemini(
            build_notes_prompt(format_items(batch), i, len(batches)),
            max_output_tokens=16384,
        ))
        time.sleep(30)   # respect the per-minute token limit

    combined = "\n\n===== NOTES FROM BATCH =====\n\n".join(notes)
    prompt = build_report_prompt(
        "(The content was large, so what follows are your own detailed notes "
        "on all of it, taken batch by batch.)\n\n" + combined,
        memory_text, date_str,
    )
    return call_gemini(prompt)


def generate_memory_summary(report_text):
    """~200-word summary of a finished report, stored as memory for next time."""
    prompt = (
        "Summarize this market report in AT MOST 200 words, capturing: the "
        "main storylines, companies discussed and the sentiment on each, and "
        "any ongoing situations worth tracking tomorrow. Also list (comma-"
        "separated) the jargon terms the report explained. Plain text only.\n\n"
        + report_text
    )
    return call_gemini(prompt, max_output_tokens=512)
