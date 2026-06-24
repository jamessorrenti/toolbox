#!/usr/bin/env python3
"""
linkedin_to_markdown.py

Converts a LinkedIn "Shares" CSV export into individual Markdown files.

Usage:
    python3 linkedin_to_markdown.py [--csv PATH] [--out DIR] [--dry-run]

Defaults:
    --csv   ./Shares_*.csv   (first match in current directory)
    --out   ./              (same folder the script lives in)

Place this script and the CSV export in ~/src/js-social/linkedin/
Run from that folder:
    python3 linkedin_to_markdown.py

Output format per file:
    YYYY-MM-DD-slug.md

    > [View on LinkedIn](https://www.linkedin.com/...)

    ---

    Post body here...

    ---
    *Word count: N*
"""

import argparse
import glob
import os
import re
import sys
import textwrap
from datetime import datetime, timedelta

import pandas as pd


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def slugify(text: str, max_len: int = 50) -> str:
    """Turn the first sentence / line of a post into a URL-safe slug."""
    if not text:
        return "untitled"
    # Take first line only
    first_line = text.strip().splitlines()[0]
    # Strip punctuation, lowercase, replace spaces with hyphens
    slug = re.sub(r"[^\w\s-]", "", first_line.lower())
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    # Trim to max_len without cutting mid-word
    if len(slug) > max_len:
        slug = slug[:max_len].rsplit("-", 1)[0]
    return slug or "untitled"


def clean_commentary(raw: str) -> str:
    """
    LinkedIn's CSV export wraps the whole field in outer quotes and escapes
    internal newlines as literal  \"\\n\"\"  sequences. Undo that.
    """
    if pd.isna(raw):
        return ""
    # The CSV uses  "\n"  (with surrounding double-quotes as part of the escape)
    # After pandas parsing, we typically get:  \n""\n"  or similar patterns.
    # Normalise the most common variants:
    text = raw
    text = text.replace('"\n"', "\n")   # "\\n" pairs from LinkedIn export
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")
    # Strip surrounding quotes the CSV sometimes leaves
    text = text.strip('"').strip()
    return text


def word_count(text: str) -> int:
    return len(text.split())


def build_markdown(date_str: str, share_link: str, commentary: str,
                   shared_url: str, media_urls: list = None) -> str:
    """Assemble the markdown content for one post."""
    lines = []

    # Metadata header
    lines.append(f"> [View on LinkedIn]({share_link})")
    if not pd.isna(shared_url):
        lines.append(f"> [Shared URL]({shared_url})")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Post body
    if commentary:
        lines.append(commentary)
    else:
        lines.append("*(Reshare — no commentary)*")

    # Media attachments
    if media_urls:
        lines.append("")
        lines.append("**Media:**")
        for url in media_urls:
            lines.append(f"- {url}")

    lines.append("")
    lines.append("---")
    lines.append(f"*Word count: {word_count(commentary)}*")

    return "\n".join(lines)


def parse_media_date(s: str):
    """Parse LinkedIn's Rich_Media date format: 'You uploaded a video on May 13, 2026 at 7:56 PM (GMT)'"""
    m = re.search(r'on (.+?) at (\d+:\d+ [AP]M)', s)
    if m:
        try:
            return datetime.strptime(f'{m.group(1)} {m.group(2)}', '%B %d, %Y %I:%M %p')
        except ValueError:
            return None
    return None


def load_media_lookup(media_csv: str, shares_df: pd.DataFrame,
                      window_minutes: int = 2) -> dict:
    """
    Build a dict mapping share index → list of media URLs.
    Matches each media row to the nearest share within `window_minutes`.
    """
    media_df = pd.read_csv(media_csv)
    if 'Date/Time' not in media_df.columns or 'Media Link' not in media_df.columns:
        print(f"  [warn] {media_csv} missing expected columns — skipping media lookup")
        return {}

    media_df['parsed_dt'] = media_df['Date/Time'].apply(parse_media_date)
    shares_dt = pd.to_datetime(shares_df['Date']).dt.tz_localize(None)

    lookup = {}  # share index → [media_url, ...]
    window = timedelta(minutes=window_minutes)

    for _, mrow in media_df.iterrows():
        mdt = mrow['parsed_dt']
        if mdt is None:
            continue
        diff = (shares_dt - mdt).abs()
        closest_idx = diff.idxmin()
        if diff[closest_idx] <= window:
            lookup.setdefault(closest_idx, []).append(mrow['Media Link'])

    matched = sum(len(v) for v in lookup.values())
    print(f"Rich_Media: matched {matched} of {len(media_df)} media items to posts")
    return lookup


def safe_filename(date_str: str, commentary: str, existing: set) -> str:
    """
    Build a unique filename: YYYY-MM-DD-slug.md
    If a name collision exists (two posts same day, same first line),
    append -2, -3, etc.
    """
    dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
    date_prefix = dt.strftime("%Y-%m-%d")
    slug = slugify(commentary)
    base = f"{date_prefix}-{slug}"
    candidate = f"{base}.md"
    counter = 2
    while candidate in existing:
        candidate = f"{base}-{counter}.md"
        counter += 1
    existing.add(candidate)
    return candidate


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Convert LinkedIn CSV export to Markdown files.")
    parser.add_argument("--csv", default=None,
                        help="Path to LinkedIn Shares CSV (default: first Shares_*.csv in cwd)")
    parser.add_argument("--out", default=None,
                        help="Output directory for .md files (default: same folder as this script)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print filenames without writing files")
    args = parser.parse_args()

    # Resolve CSV path
    if args.csv:
        csv_path = args.csv
    else:
        matches = glob.glob("Shares_*.csv")
        if not matches:
            print("ERROR: No Shares_*.csv found in current directory. Use --csv PATH.")
            sys.exit(1)
        csv_path = matches[0]
        print(f"Using CSV: {csv_path}")

    # Resolve output directory
    out_dir = args.out if args.out else os.path.dirname(os.path.abspath(__file__))
    os.makedirs(out_dir, exist_ok=True)

    # Load CSV
    df = pd.read_csv(csv_path)
    required = {"Date", "ShareLink", "ShareCommentary"}
    missing = required - set(df.columns)
    if missing:
        print(f"ERROR: CSV is missing columns: {missing}")
        sys.exit(1)

    # Auto-detect Rich_Media CSV in the same folder as the Shares CSV
    media_lookup = {}
    csv_dir = os.path.dirname(os.path.abspath(csv_path))
    media_candidates = glob.glob(os.path.join(csv_dir, "Rich_Media*.csv"))
    if media_candidates:
        media_path = media_candidates[0]
        print(f"Found media file: {media_path}")
        media_lookup = load_media_lookup(media_path, df)
    else:
        print("No Rich_Media*.csv found — skipping media attachments")

    print(f"\nFound {len(df)} posts. Writing to: {out_dir}\n")

    existing_names: set = set()
    skipped = 0
    written = 0

    for _, row in df.iterrows():
        commentary = clean_commentary(row.get("ShareCommentary", ""))
        share_link = row["ShareLink"]
        date_str = row["Date"]
        shared_url = row.get("SharedUrl", float("nan"))

        filename = safe_filename(date_str, commentary, existing_names)
        filepath = os.path.join(out_dir, filename)

        if args.dry_run:
            print(f"  [dry-run] Would write: {filename}")
            continue

        # Skip if file already exists (re-run safety)
        if os.path.exists(filepath):
            print(f"  [skip] Already exists: {filename}")
            skipped += 1
            continue

        media_urls = media_lookup.get(_, [])
        content = build_markdown(date_str, share_link, commentary, shared_url, media_urls)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        print(f"  [ok] {filename}  ({word_count(commentary)} words)")
        written += 1

    print(f"\nDone. Written: {written}  Skipped: {skipped}")


if __name__ == "__main__":
    main()
