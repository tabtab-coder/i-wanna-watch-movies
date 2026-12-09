"""Paradise Theatre scraper (static HTML, no Selenium)."""

from datetime import datetime

import requests
from bs4 import BeautifulSoup

from utils import HEADERS, build_label

NAME = "Paradise Theatre"
PARADISE_URL = "https://paradiseonbloor.com/coming-soon/"


def parse_paradise_timestamp(ts: str) -> str:
    """
    Convert a Unix timestamp (seconds) to 'YYYY-MM-DD'.
    """
    try:
        return datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d")
    except Exception:
        return ""


def scrape_paradise() -> dict:
    """
    Returns { "2026-05-24": { "label": "...", "movies": [...] }, ... }

    Paradise renders its schedule server-side as static HTML (cached content),
    so a plain requests fetch is sufficient — no Selenium needed.

    Structure parsed:
      div.show-details
        h2.show-title > a          → movie title + URL
        span.show-spec-label       → director
        li[data-date] > a.showtime → showtime text + date key
    """
    print("\n[Paradise] Fetching schedule page...")
    try:
        response = requests.get(PARADISE_URL, headers=HEADERS, timeout=20)
        response.raise_for_status()
    except Exception as e:
        print(f"[Paradise] Request failed: {e}")
        return {}

    soup = BeautifulSoup(response.text, "html.parser")
    days: dict = {}

    for block in soup.select("div.show-details"):
        # ── Title & URL ──
        title_tag = block.select_one("h2.show-title a.title")
        if not title_tag:
            continue
        title = title_tag.get_text(strip=True)
        movie_url = title_tag.get("href", "")

        # ── Director ──
        # <span><span class="show-spec-label">Director:</span> Name</span>
        director = ""
        for label in block.select("span.show-spec-label"):
            if label.get_text(strip=True).startswith("Director"):
                value = label.find_next_sibling(string=True)
                director = value.strip().lstrip(":").strip() if value else ""
                break

        # ── Showtimes, grouped by date ──
        # Each <li data-date="unix_ts"> holds one showtime button
        showtime_map: dict[str, list[str]] = {}
        for li in block.select("li[data-date]"):
            ts = li.get("data-date", "")
            date_key = parse_paradise_timestamp(ts)
            if not date_key:
                continue

            # grab the visible time text from the anchor (or span for sold-out)
            time_el = li.select_one("a.showtime, span.showtime")
            if not time_el:
                continue
            # The time text is the direct text node before any child spans
            raw = time_el.get_text(separator=" ", strip=True)
            # drop trailing extra labels like "SOLD OUT"
            extra = time_el.select_one("span.extra")
            if extra:
                raw = raw.replace(extra.get_text(strip=True), "").strip()
            showtime_text = raw.strip()
            if not showtime_text:
                continue

            showtime_map.setdefault(date_key, [])
            if showtime_text not in showtime_map[date_key]:
                showtime_map[date_key].append(showtime_text)

        # Films with no confirmed showtimes yet still appear (opening soon).
        # Include them under their first listed date or skip if truly dateless.
        if not showtime_map:
            # Check for a "no-showtimes-date" hint, e.g. "Opens on June 8"
            no_show = block.select_one("div.no-showtimes-date")
            if no_show:
                text = no_show.get_text(strip=True)
                # Try to parse a date from the text e.g. "Opens on June 8" / "Coming on May 28"
                for fmt in ("%B %d", "%B %-d"):
                    try:
                        parsed = datetime.strptime(
                            text.split("on")[-1].strip(), fmt
                        ).replace(year=datetime.now().year)
                        date_key = parsed.strftime("%Y-%m-%d")
                        showtime_map[date_key] = ["TBA"]
                        break
                    except ValueError:
                        continue

        for date_key, showtimes in showtime_map.items():
            label = build_label(date_key)
            if date_key not in days:
                days[date_key] = {"label": label, "movies": []}

            # De-duplicate: same title may appear multiple times in the HTML
            existing = next(
                (m for m in days[date_key]["movies"] if m["movie"] == title),
                None,
            )
            if existing:
                for st in showtimes:
                    if st not in existing["showtimes"]:
                        existing["showtimes"].append(st)
            else:
                days[date_key]["movies"].append({
                    "movie":     title,
                    "director":  director,
                    "showtimes": showtimes,
                    "url":       movie_url,
                })

    total = sum(len(d["movies"]) for d in days.values())
    print(f"[Paradise] Extracted {total} film(s) across {len(days)} day(s).")
    return dict(sorted(days.items()))
