"""
Daily news briefing.

Fetches RSS feeds, asks Claude Code to curate them, writes a markdown
briefing, and opens it in a new terminal window.

Usage:
    python3 script.py             # run now, open in terminal
    python3 script.py --no-open   # run now, don't open terminal (for cron)
    python3 script.py --dry-run   # fetch only, skip Claude call
    python3 script.py --display   # try to display news without calling Claude

Requirements:
    pip install feedparser
    Claude Code installed and authenticated (`claude` on PATH)
"""

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path
import os.path

import feedparser
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text


# ---------- CONFIG ----------

FEEDS = [
    ("BBC World", "http://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC Tech", "http://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("Hacker News", "https://hnrss.org/frontpage"),
    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index"),
    ("The Verge", "https://www.theverge.com/rss/index.xml"),
    ("Guardian World", "https://www.theguardian.com/world/rss"),
]

# Outline all specific interests. TODO: have feature to review stories generated.
INTERESTS = """
- AI / machine learning developments, especially applied research and shipped products
- Major world news (geopolitics, economy, conflict)
- Tech industry news (big company moves, funding, layoffs)
- Interesting science or engineering stories
"""

# Help LLM determine what stories do not interest you.
SKIP = """
- Celebrity gossip, lifestyle, entertainment
- Sports unless it's a historic moment
- Routine stock movements or crypto price changes
- Incremental product updates from minor companies
"""

# TODO: Change to use relative path based on current directory (make it install friendly)
OUTPUT_DIR = Path.home() / "dev" / "news" / "briefings"
HOURS_LOOKBACK = 24
MAX_ITEMS_TO_CLAUDE = 60  # cap to keep prompt size reasonable

DISPLAY_WIDTH = 80  # characters per line
console = Console(width=DISPLAY_WIDTH)

# ---------- FETCHING ----------

def fetch_items():
    """Pull recent items from all feeds. Returns list of dicts."""
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=HOURS_LOOKBACK)
    items = []
    for source, url in FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries:
                # parse published time, skip if older than cutoff
                published = None
                for key in ("published_parsed", "updated_parsed"):
                    if entry.get(key):
                        published = dt.datetime(*entry[key][:6], tzinfo=dt.timezone.utc)
                        break
                # any articles published before cutoff should be skipped
                if published and published < cutoff:
                    continue
                # get headlines and summaries for news articles
                items.append({
                    "source": source,
                    "title": entry.get("title", "").strip(),
                    "summary": entry.get("summary", "").strip()[:300],
                    "url": entry.get("link", ""),
                })
        except Exception as e:
            print(f"[warn] failed to fetch {source}: {e}", file=sys.stderr)
    return items[:MAX_ITEMS_TO_CLAUDE]

def format_items_for_claude(items):
    lines = []
    for i, it in enumerate(items, 1):
        lines.append(f"{i}. [{it['source']}] {it['title']}")
        if it["summary"]:
            lines.append(f"   {it['summary']}")
        lines.append(f"   {it['url']}")
    return "\n".join(lines)

# ---------- CURATION ----------

PROMPT_TEMPLATE = """You are curating a daily news briefing for me.

I care about:
{interests}

Skip:
{skip}

Below are {n} headlines from the last {hours} hours. 
Pick 5-8 stories which best fit my interests and do NOT include stories
I want to skip.

For each, write:

- A bold one-line headline (your own wording, not the original)
- One sentence on what happened
- One sentence on why it matters to me
- The source link

Format as clean markdown. Start with a `# Daily Briefing — {date}` heading,
then a one-sentence intro summarizing the day's themes, then the stories
as a numbered list. Don't include any preamble like "Here's your briefing"
before the heading — just produce the document directly.

Headlines:
{items}
"""

def curate_with_claude(items_text, n_items):
    prompt = PROMPT_TEMPLATE.format(
        interests=INTERESTS.strip(),
        skip=SKIP.strip(),
        n=n_items,
        hours=HOURS_LOOKBACK,
        date=dt.date.today().strftime("%A, %B %d"),
        items=items_text,
    )
    # Pipe prompt via stdin to avoid arg-length limits and quoting issues.
    result = subprocess.run(
        ["claude", "--max-turns", "3", "-p"],
        input=prompt,
        capture_output=True,
        text=True,
        timeout=180,
    )
    if result.returncode != 0:
        raise RuntimeError(f"claude failed: {result.stderr}")
    return result.stdout.strip()

# ---------- OUTPUT ----------

def save_briefing(text):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{dt.date.today().isoformat()}.md"
    path.write_text(text)
    return path

def display_briefing(path):
    text = path.read_text()
    console.print()
    console.print(Panel.fit(
        Text("📰  DAILY BRIEFING", style="bold cyan"),
        border_style="cyan",
        padding=(0, 2),
    ))
    console.print()
    console.print(Markdown(text))
    console.print()
    console.print(f"[dim]Saved to {path}[/dim]", justify="right")
    console.print()

# ---------- MAIN ----------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-open", action="store_true", help="don't open terminal window")
    parser.add_argument("--dry-run", action="store_true", help="fetch only, skip Claude")
    parser.add_argument("--display", action="store_true", help="only display, throw if we haven't fetched yet!")
    args = parser.parse_args()

    path = OUTPUT_DIR / f"{dt.date.today().isoformat()}.md"

    # check if file already exists and just display briefing
    if (os.path.isfile(path)):
        display_briefing(path)
        return
        
    # if I want to only display today's story, exit if we haven't fetched data yet
    if (args.display and not os.path.isfile(path)):
        print("Haven't acquired briefing for the day yet!", file=sys.stderr)
        sys.exit(1)

    print(f"[{dt.datetime.now():%H:%M:%S}] fetching feeds...")
    items = fetch_items()
    print(f"[{dt.datetime.now():%H:%M:%S}] got {len(items)} items")

    if args.dry_run:
        print(format_items_for_claude(items))
        return

    if not items:
        print("no items to curate, exiting", file=sys.stderr)
        sys.exit(1)

    print(f"[{dt.datetime.now():%H:%M:%S}] asking claude to curate...")
    briefing = curate_with_claude(format_items_for_claude(items), len(items))

    path = save_briefing(briefing)
    print(f"[{dt.datetime.now():%H:%M:%S}] briefing saved to {path}")

    if not args.no_open:
        display_briefing(path)

if __name__ == "__main__":
    main()
