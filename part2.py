# ============================================================
#  Part 2 — main script (full pipeline)
#
#      python part2.py
#
#  collect everything (last 24h)  ->  store in SQLite  ->
#  Gemini reads ALL of it  ->  Markdown report saved to reports/
#  ->  short memory summary stored for next time
# ============================================================

import os
from datetime import datetime

from collect import collect_news
from collect_x import collect_x
from db import (init_db, save_items, save_report_summary,
                get_past_summaries, archive_stats,
                get_unreported_items, mark_reported)
from summarize import generate_report, generate_memory_summary, estimate_tokens

REPORTS_DIR = "reports"


def gather_everything():
    """Run both collectors. One side failing never kills the whole run."""
    all_items, notes = [], []

    print("── Collecting news feeds ──")
    try:
        news_items, statuses = collect_news()
        for line in statuses:
            print("  " + line.split("  ->")[0])
        all_items.extend(news_items)
        notes.append(f"News: {len(news_items)} items")
    except Exception as e:
        notes.append(f"News collection FAILED: {e}")
        print(f"  ⚠ News collection failed: {e}")

    print("\n── Collecting X posts ──")
    try:
        x_items, report = collect_x()
        for handle, count in report["per_account"].items():
            print(f"  @{handle}: {count}")
        all_items.extend(x_items)
        notes.append(f"X: {report['kept']} posts "
                     f"({report['mock_filtered']} mock rows filtered)")
    except Exception as e:
        notes.append(f"X collection FAILED: {e}")
        print(f"  ⚠ X collection failed: {e}")

    return all_items, notes


def save_report_file(report_md, notes):
    os.makedirs(REPORTS_DIR, exist_ok=True)
    now = datetime.now()
    path = os.path.join(REPORTS_DIR,
                        now.strftime("%Y-%m-%d_%H%M") + "_market_report.md")
    footer = (
        "\n\n---\n*Sources this run: " + " | ".join(notes) + "*\n"
        "*This report is for information only and is not financial advice. "
        "Always do your own research.*\n"
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(report_md + footer)
    return path


if __name__ == "__main__":
    conn = init_db()
    today_str = datetime.now().strftime("%A, %B %d, %Y")

    # 1-2. Collect + store (dedupe happens inside save_items)
    items, notes = gather_everything()
    new_items, dupes = save_items(conn, items)

    # The report is built from EVERYTHING not yet covered by a report —
    # including items collected by earlier runs that never produced one.
    todo = get_unreported_items(conn)

    print("\n── Content check ──")
    print(f"  collected {len(items)}, newly stored {len(new_items)}, "
          f"already stored {dupes}")
    print(f"  waiting to be reported on: {len(todo)} items")

    if not todo:
        print("\nEverything collected has already been covered by a "
              "previous report. Nothing to do.")
        conn.close()
        raise SystemExit(0)

    # 3. Memory from past reports
    past = get_past_summaries(conn, limit=7)
    print(f"  memory: {len(past)} past report summaries loaded")

    # 4. Gemini reads everything and writes the report
    print("\n── Generating report with Gemini ──")
    report_md = generate_report(todo, past, today_str)

    # 5. Save the report file
    path = save_report_file(report_md, notes)
    print(f"\n✅ Report saved:  {os.path.abspath(path)}")

    # Only now do these items count as covered
    mark_reported(conn, todo)

    # 6. Store a short memory summary for next time
    print("── Saving memory summary ──")
    memory = generate_memory_summary(report_md)
    save_report_summary(conn, memory)

    total_items, total_reports = archive_stats(conn)
    print(f"  archive now: {total_items} items, {total_reports} reports")

    conn.close()
    print("\nDone. Open the report file above and have a read!")
