# Stock News Agent — Part 2

Reads **everything** posted in the last 24 hours by a list of expert X
accounts and tech-industry news feeds (AI, semiconductors, robotics), and
uses Google Gemini's large context window to write a complete,
beginner-friendly market report in Markdown — with no trimming.

Part 1 of this project emails a short daily briefing but has to trim
content to fit a small-context LLM. Part 2 exists to fix that: read it
all, explain it simply.

## How it works

```
X accounts (Apify)  ─┐
RSS news feeds      ─┼─► collector ─► SQLite ─► Gemini (single pass,
                     ┘                          batches on huge days)
                                                   │
                                     reports/DATE_market_report.md
                                                   │
                                     short summary saved as memory
                                     for the next report
```

- **Dedupe + carry-over:** items are only reported once, and items
  collected by a crashed run are never lost.
- **Memory:** each report stores a ~200-word summary of itself; future
  reports read past summaries for continuity.
- **Model fallback:** Gemini model names retire often, so the code tries
  a candidate list and uses the first model that works.
- **Beginner-friendly output:** every jargon term is explained inline,
  plus a "New Words Today" glossary. Not financial advice.

## Setup

1. `pip install requests feedparser python-dotenv`
2. Create a `.env` file in this folder:
   ```
   APIFY_API_TOKEN=your_apify_token
   GEMINI_API_KEY=your_gemini_key
   ```
3. Edit `config.py` — your X accounts and news feeds live there.
4. Run: `python part2.py`

Reports land in `reports/`. The SQLite archive (`part2_memory.db`)
builds up over time.

## Files

| file | job |
|---|---|
| `part2.py` | main pipeline — run this |
| `config.py` | sources: X accounts + news feeds |
| `collect.py` | RSS news collector (run alone to test feeds) |
| `collect_x.py` | X collector via Apify (run alone to test) |
| `db.py` | SQLite: archive, dedupe, report memory |
| `summarize.py` | Gemini calls, batching, report + memory prompts |
