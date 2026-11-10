"""
{
  "TIFF Bell Lightbox": {
    "2026-04-19": {
      "label": "Sun, Apr 19, 2026",
      "movies": [
        {
          "movie": "Palestine '36",
          "director": "Annemarie Jacir",
          "showtimes": ["12:45pm", "7:20pm"],
          "url": "https://tiff.net/events/palestine-36"
        }
      ]
    }
  },
  "Imagine Cinemas Carlton": { ... },
  ...
}

Install:
    pip install selenium webdriver-manager beautifulsoup4 requests

Run (from the repo root):
    python3 scraper/main.py                          # scrapes all, saves cinemas.json
    python3 scraper/main.py --output cinemas.csv     # CSV output
    python3 scraper/main.py --tiff
    python3 scraper/main.py --carlton
    python3 scraper/main.py --fox
    python3 scraper/main.py --revue
    python3 scraper/main.py --paradise
    python3 scraper/main.py --hotdocs
    python3 scraper/main.py --cineplex
    python3 scraper/main.py --no-cache
    python3 scraper/main.py --cache-hours 6
"""

import argparse
import csv
import json
import os
import threading
from datetime import datetime, timedelta
from pathlib import Path

import carlton, cineplex, fox, hotdocs, paradise, revue, tiff

CACHE_FILE = Path(".cinema_cache.json")

VENUES: list[tuple[str, str | tuple[str, ...], callable]] = [
    ("tiff",     tiff.NAME,      tiff.scrape_tiff),
    ("carlton",  carlton.NAME,   carlton.scrape_carlton),
    ("fox",      fox.NAME,       fox.scrape_fox),
    ("revue",    revue.NAME,     revue.scrape_revue),
    ("paradise", paradise.NAME,  paradise.scrape_paradise),
    ("hotdocs",  hotdocs.NAME,   hotdocs.scrape_hotdocs),
    ("cineplex", cineplex.NAMES, cineplex.scrape_cineplex),
]


def venue_names(name) -> list[str]:
    """
    Theatre name(s) for a VENUES entry, always as a list.
    """
    return list(name) if isinstance(name, tuple) else [name]


def add_result(results: dict, name, data: dict) -> int:
    """
    Merge one scraper's return value into results; returns films added.
    """
    if not data:
        return 0
    per_theatre = data if isinstance(name, tuple) else {name: data}
    films = 0
    for theatre, days in per_theatre.items():
        if days:
            results[theatre] = days
            films += sum(len(d["movies"]) for d in days.values())
    return films


# ─── Cache ────────────────────────────────────────────────────────────────────

def load_cache(max_age_hours: float) -> dict | None:
    if not CACHE_FILE.exists():
        return None
    try:
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        saved_at = datetime.fromisoformat(data["saved_at"])
        age = datetime.now() - saved_at
        if age < timedelta(hours=max_age_hours):
            print(f"[✓] Using cache from {saved_at.strftime('%H:%M')} "
                  f"({age.seconds // 60} min ago). Use --no-cache to force refresh.")
            return data["cinemas"]
        print("[→] Cache expired — re-scraping.")
    except Exception:
        pass
    return None


def save_cache(cinemas: dict):
    payload = {"saved_at": datetime.now().isoformat(), "cinemas": cinemas}
    CACHE_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[→] Cached to {CACHE_FILE}.")


# ─── Database helpers ─────────────────────────────────────────────────────────

def drop_cinemas_from_db(theater_names: list[str]):
    """
    Delete all movies (and cascade-delete their showtimes) for the given theaters.
    Theater rows are kept so their color/URL settings are preserved.
    Reads DATABASE_URL from the environment; silently skips if not set.
    """
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        print("[db] DATABASE_URL not set — skipping pre-scrape DB drop.")
        return

    try:
        import psycopg2
    except ImportError:
        print("[db] psycopg2 not installed — skipping pre-scrape DB drop.")
        return

    try:
        conn = psycopg2.connect(db_url)
        cur  = conn.cursor()
        for name in theater_names:
            cur.execute(
                """
                DELETE FROM movies
                WHERE theater_id = (SELECT id FROM theaters WHERE name = %s)
                """,
                (name,),
            )
            deleted = cur.rowcount
            print(f"[db] Dropped {deleted} movie row(s) for: {name}")
        conn.commit()
    except Exception as e:
        print(f"[db] Drop failed: {e}")
    finally:
        try:
            cur.close()
            conn.close()
        except Exception:
            pass


# ─── Output ───────────────────────────────────────────────────────────────────

def save_json(data: dict, path: str):
    Path(path).write_text(
        json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    print(f"\n[✓] Saved → {path}")


def save_csv(data: dict, path: str):
    rows = []
    for theatre, dates in data.items():
        for date_key, day in dates.items():
            for movie in day["movies"]:
                for showtime in movie["showtimes"]:
                    rows.append({
                        "theatre":  theatre,
                        "date":     date_key,
                        "day":      day["label"],
                        "movie":    movie["movie"],
                        "director": movie["director"],
                        "showtime": showtime,
                        "url":      movie["url"],
                    })
    if not rows:
        print("[!] No data to save")
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n[✓] Saved {len(rows)} rows → {path}")


def print_summary(data: dict):
    for theatre, dates in data.items():
        total = sum(len(d["movies"]) for d in dates.values())
        print(f"\n{'─'*60}")
        print(f"  {theatre}  —  {total} film(s) across {len(dates)} day(s)")
        for date_key, day in dates.items():
            print(f"\n    {day['label']}  ({len(day['movies'])} films)")
            for movie in day["movies"]:
                times = "  ".join(movie["showtimes"])
                title = movie["movie"][:44].ljust(44)
                print(f"      {title}  {times}")
    print(f"\n{'─'*60}")


# ─── Parallel scraping ────────────────────────────────────────────────────────

def _scrape_one(slug: str, name, fn: callable, results: dict, lock: threading.Lock):
    """
    Run a single scrape function in a thread, storing the result safely.
    """
    prefix = f"[{slug}]"
    try:
        print(f"{prefix} starting...")
        data = fn()
        with lock:
            films = add_result(results, name, data)
            if films:
                print(f"{prefix} done — {films} film(s)")
            else:
                print(f"{prefix} done — no data returned")
    except Exception as e:
        print(f"{prefix} FAILED — {e}")


def scrape_parallel(venues_to_run: list[tuple]) -> dict:
    """
    Run all scrape functions concurrently using threads. Failures are isolated.
    """
    results: dict = {}
    lock    = threading.Lock()
    threads = []

    for slug, name, fn in venues_to_run:
        t = threading.Thread(
            target=_scrape_one,
            args=(slug, name, fn, results, lock),
            daemon=True,
        )
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    return results


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Scrape Toronto cinema schedules into one JSON",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scraper/main.py                          # all venues, sequential\n"
            "  python scraper/main.py --parallel               # all venues, parallel\n"
            "  python scraper/main.py --tiff                   # one venue\n"
            "  python scraper/main.py --parallel --tiff --fox  # subset, parallel\n"
        ),
    )
    parser.add_argument("--output",        default="cinemas.json",
                        help="Output file (.json or .csv)  [default: cinemas.json]")
    parser.add_argument("--cache-hours",   type=float, default=4.0,
                        help="Reuse cache if younger than N hours  [default: 4]")
    parser.add_argument("--no-cache",      action="store_true",
                        help="Ignore cache, always re-scrape")
    parser.add_argument("--parallel",      action="store_true",
                        help="Scrape all selected venues concurrently")

    for slug, name, _ in VENUES:
        parser.add_argument(f"--{slug}", action="store_true",
                            help=f"Include {' + '.join(venue_names(name))}")

    args = parser.parse_args()

    any_only = any(getattr(args, slug) for slug, _, __ in VENUES)
    venues_to_run = [
        (slug, name, fn)
        for slug, name, fn in VENUES
        if not any_only or getattr(args, slug)
    ]

    if not args.no_cache:
        cached = load_cache(args.cache_hours)
        if cached:
            print_summary(cached)
            if args.output.endswith(".csv"):
                save_csv(cached, args.output)
            else:
                save_json(cached, args.output)
            return

    drop_cinemas_from_db([n for _, name, _ in venues_to_run for n in venue_names(name)])

    if args.parallel and len(venues_to_run) > 1:
        print(f"[→] Running {len(venues_to_run)} scrapers in parallel...")
        cinemas = scrape_parallel(venues_to_run)
    else:
        cinemas = {}
        for slug, name, fn in venues_to_run:
            try:
                add_result(cinemas, name, fn())
            except Exception as e:
                print(f"[{slug}] FAILED — {e}")

    if not cinemas:
        print("[!] No data scraped from any venue.")
        raise SystemExit(1)

    save_cache(cinemas)
    print_summary(cinemas)

    if args.output.endswith(".csv"):
        save_csv(cinemas, args.output)
    else:
        save_json(cinemas, args.output)


if __name__ == "__main__":
    main()
