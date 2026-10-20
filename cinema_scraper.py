"""
Cinema Scraper — TIFF Bell Lightbox + Imagine Cinemas Carlton + Fox Theatre +
                 Revue Cinema + Paradise Theatre + Hot Docs Ted Rogers Cinema +
                 Cineplex (Scotiabank Theatre Toronto, Yonge-Eglinton and VIP)
==============================================================================
Scrapes all venues and saves everything into one JSON file
under the same structure, keyed by theatre name:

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
  "Fox Theatre": { ... },
  "Revue Cinema": { ... },
  "Paradise Theatre": { ... },
  "Hot Docs Ted Rogers Cinema": { ... }
}

Install:
    pip install selenium webdriver-manager beautifulsoup4 requests

Run:
    python3 cinema_scraper.py                          # scrapes all, saves cinemas.json
    python cinema_scraper.py --output cinemas.csv     # CSV output
    python cinema_scraper.py --tiff-only
    python cinema_scraper.py --carlton-only
    python cinema_scraper.py --fox-only
    python cinema_scraper.py --revue-only
    python cinema_scraper.py --paradise-only
    python cinema_scraper.py --hotdocs-only
    python cinema_scraper.py --cineplex-only           # needs cineplex_scraper.py alongside
    python cinema_scraper.py --no-cache
    python cinema_scraper.py --cache-hours 6
"""

import argparse
import csv
import json
import os
import random
import time
import requests
from datetime import datetime, timedelta
from pathlib import Path

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager

# ─── Config ───────────────────────────────────────────────────────────────────

TIFF_URL      = "https://tiff.net/calendar"
CARLTON_URL   = "https://imaginecinemas.com/cinema/carlton/"
FOX_URL       = "https://www.foxtheatre.ca/whats-on/now-showing/"
REVUE_URL     = "https://revuecinema.ca/calendar/"
PARADISE_URL  = "https://paradiseonbloor.com/coming-soon/"
HOTDOCS_URL   = "https://hotdocs.ca/whats-on"
CACHE_FILE  = Path(".cinema_cache.json")

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

HEADERS = {"User-Agent": USER_AGENT}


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


# ─── Shared browser setup ─────────────────────────────────────────────────────

def make_driver() -> webdriver.Chrome:
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1440,900")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    opts.add_argument(f"user-agent={USER_AGENT}")

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()), options=opts
    )
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"}
    )
    return driver


# ─── Shared helpers ───────────────────────────────────────────────────────────

def safe_text(el, by: By, selector: str) -> str:
    try:
        return el.find_element(by, selector).text.strip()
    except Exception:
        return ""


def safe_attr(el, by: By, selector: str, attr: str) -> str:
    try:
        return el.find_element(by, selector).get_attribute(attr) or ""
    except Exception:
        return ""


def scroll_to_bottom(driver: webdriver.Chrome):
    print("[→] Scrolling to load all content...")
    last_height = driver.execute_script("return document.body.scrollHeight")
    current_pos = 0
    step = max(last_height // 6, 400)
    while current_pos < last_height:
        current_pos += step
        driver.execute_script(f"window.scrollTo(0, {current_pos})")
        time.sleep(random.uniform(0.6, 1.3))
        last_height = driver.execute_script("return document.body.scrollHeight")
    driver.execute_script("window.scrollTo(0, 0)")


def build_label(date_key: str) -> str:
    try:
        dt = datetime.strptime(date_key, "%Y-%m-%d")
        return dt.strftime("%a, %b %-d, %Y")
    except Exception:
        return date_key


def normalize_fc_days(driver: webdriver.Chrome, venue_tag: str) -> dict:
    """
    Shared parser for FullCalendar-based sites (Fox, Revue).
    Reads fc-day cells and returns the normalised day dict.
    """
    days: dict = {}

    day_cells = driver.find_elements(By.CLASS_NAME, "fc-day")
    print(f"[{venue_tag}] Found {len(day_cells)} calendar cell(s).")

    for cell in day_cells:
        date_key = cell.get_attribute("data-date")
        if not date_key:
            continue

        # REFACTOR USELESS LABEL
        label = build_label(date_key)
        if date_key not in days:
            days[date_key] = {"label": label, "movies": []}

        harnesses = cell.find_elements(By.CLASS_NAME, "fc-daygrid-event-harness")
        for harness in harnesses:
            try:
                page_link = harness.find_element(
                    By.CLASS_NAME, "fc-daygrid-dot-event"
                ).get_attribute("href")
                                
                play_time = harness.find_element(
                    By.CLASS_NAME, "fc-event-time"
                ).get_property("innerText").strip()

                raw_title = harness.find_element(
                    By.CLASS_NAME, "fc-event-title"
                ).get_attribute("innerHTML")
                title = BeautifulSoup(raw_title, "html.parser").get_text().strip()

                if play_time and title and page_link:
                    # De-duplicate showtimes for the same title on the same day
                    existing = next(
                        (m for m in days[date_key]["movies"] if m["movie"] == title),
                        None,
                    )
                    if existing:
                        if play_time not in existing["showtimes"]:
                            existing["showtimes"].append(play_time)
                    else:
                        days[date_key]["movies"].append({
                            "movie":     title,
                            "director":  "",
                            "showtimes": [play_time],
                            "url":       page_link,
                        })
            except NoSuchElementException:
                continue

    # Drop empty days
    days = {k: v for k, v in days.items() if v["movies"]}
    return dict(sorted(days.items()))


# ─── TIFF scraper ─────────────────────────────────────────────────────────────

def parse_tiff_date_key(section_id: str) -> str:
    """'calendar-item-04-19-26'  →  '2026-04-19'"""
    try:
        parts = section_id.replace("calendar-item-", "").split("-")
        mm, dd, yy = parts[0], parts[1], parts[2]
        year = f"20{yy}" if len(yy) == 2 else yy
        return f"{year}-{mm}-{dd}"
    except Exception:
        return ""


def scrape_tiff() -> dict:
    """Returns { "2026-04-19": { "label": "...", "movies": [...] }, ... }"""
    print("\n[TIFF] Loading calendar...")
    driver = make_driver()
    days: dict = {}

    try:
        driver.get(TIFF_URL)

        wait = WebDriverWait(driver, 25)
        try:
            wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, "h2.style__date___312bI")
            ))
            print("[TIFF] Page rendered.")
        except Exception:
            print("[TIFF] Timed out — extracting whatever loaded.")

        time.sleep(random.uniform(2.0, 4.0))
        scroll_to_bottom(driver)

        day_sections = driver.find_elements(By.CSS_SELECTOR, "div.calendar-list-item")
        print(f"[TIFF] Found {len(day_sections)} day section(s).")

        for section in day_sections:
            section_id = section.get_attribute("id") or ""
            date_key   = parse_tiff_date_key(section_id)
            label      = build_label(date_key)

            if date_key not in days:
                days[date_key] = {"label": label, "movies": []}

            for item in section.find_elements(By.CSS_SELECTOR, "li"):
                title = safe_text(item, By.CSS_SELECTOR, "h3.style__cardTitle___3rkLd")
                if not title:
                    continue

                url      = safe_attr(item, By.CSS_SELECTOR, "h3.style__cardTitle___3rkLd a", "href")
                director = safe_text(item, By.CSS_SELECTOR, "div.style__cardDirectors___2NAuU")

                # Programme type labels (e.g. "Short Cuts", "Midnight Madness")
                programme_els = item.find_elements(
                    By.CSS_SELECTOR, "div.style__programmeLinks___3DqkH a"
                )
                programme_types = [p.text.strip() for p in programme_els if p.text.strip()]

                time_els  = item.find_elements(
                    By.CSS_SELECTOR, "div.style__screeningButton___3rUW8 span:first-child"
                )
                showtimes = [t.text.strip() for t in time_els if t.text.strip()]

                # if not showtimes:
                #     free = safe_text(item, By.CSS_SELECTOR, "div.style__freeDropInScreening___3LZOO")
                #     if free:
                #         showtimes = [free]

                days[date_key]["movies"].append({
                    "movie":           title,
                    "director":        director,
                    "showtimes":       showtimes,
                    "url":             url,
                    "programme_types": programme_types,
                })

        if not days:
            Path("tiff_dump.txt").write_text(
                driver.find_element(By.TAG_NAME, "body").text, encoding="utf-8"
            )
            print("[TIFF] Nothing found — page text saved to tiff_dump.txt")

        total = sum(len(d["movies"]) for d in days.values())
        print(f"[TIFF] Extracted {total} film(s) across {len(days)} day(s).")

    finally:
        driver.quit()

    return dict(sorted(days.items()))


# ─── Carlton scraper ──────────────────────────────────────────────────────────

def get_carlton_dates(driver: webdriver.Chrome) -> list[dict]:
    driver.get(CARLTON_URL)
    wait = WebDriverWait(driver, 5)
    wait.until(EC.presence_of_element_located(
        (By.CSS_SELECTOR, "select[name='date'] option[value]")
    ))
    options = driver.find_elements(By.CSS_SELECTOR, "select[name='date'] option[value]")
    dates = []
    for opt in options:
        value = opt.get_attribute("value").strip()
        label = opt.text.strip()
        if value:
            dates.append({"value": value, "label": label})
    return dates


def parse_carlton_showtimes(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    movies = []
    for h2 in soup.find_all("h2"):
        title = h2.get_text(strip=True)
        if not title:
            continue
        # container = h2.find_parent(["div", "section", "article"])
        # if not container:
        #     continue
          
          
        # # showtime_links = container.find_all(
        # #     "a", title=lambda t: t and t.startswith("Buy tickets for")
        # # )
        # # showtimes = [a.get_text(strip=True) for a in showtime_links]
        
        container = h2.find_parent("div", class_="col movie-information")
        if not container:
          continue
        showtime_links = container.find_all("a", class_="movie-performance")
        showtimes = [showtime.get_text(strip=True) for showtime in showtime_links]
        if showtimes:
            movies.append({
                "movie":     title,
                "director":  "",
                "showtimes": showtimes,
                "url":       "",
            })
    return movies


def scrape_carlton() -> dict:
    print("\n[Carlton] Loading date list...")
    driver = make_driver()
    try:
        dates = get_carlton_dates(driver)
    finally:
        driver.quit()

    if not dates:
        print("[Carlton] No dates found.")
        return {}

    print(f"[Carlton] Found {len(dates)} date(s).")
    days: dict = {}

    for d in dates:
        date_key = d["value"]  # already YYYY-MM-DD
        label    = build_label(date_key)
        url      = f"{CARLTON_URL}?date={d['value']}"

        print(f"[Carlton] Scraping {label}...")
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
        movies = parse_carlton_showtimes(response.text)

        days[date_key] = {"label": label, "movies": movies}
        time.sleep(random.uniform(0.8, 2.0))

    total = sum(len(d["movies"]) for d in days.values())
    print(f"[Carlton] Extracted {total} film(s) across {len(days)} day(s).")
    return dict(sorted(days.items()))


# ─── Fox Theatre scraper ──────────────────────────────────────────────────────

def scrape_fox() -> dict:
    """
        Returns { "2026-05-24": { "label": "...", "movies": [...] }, ... }
    """
    print("\n[Fox] Loading calendar...")
    driver = make_driver()
    days: dict = {}

    try:
        driver.get(FOX_URL)
        time.sleep(2)

        # Switch to calendar view
        try:
            calendar_tab = driver.find_element(By.CSS_SELECTOR, 'a[href="#calendar-view"]')
            ActionChains(driver).move_to_element(calendar_tab).click(calendar_tab).perform()
            print("[Fox] Switched to calendar view.")
            time.sleep(3)
        except Exception:
            print("[Fox] Could not click calendar tab — proceeding with whatever is loaded.")

        days = normalize_fc_days(driver, "Fox")

        total = sum(len(d["movies"]) for d in days.values())
        print(f"[Fox] Extracted {total} film(s) across {len(days)} day(s).")

    except Exception as e:
        print(f"[Fox] Error: {e}")
    finally:
        driver.quit()

    return days


# ─── Revue Cinema scraper ─────────────────────────────────────────────────────

def scrape_revue() -> dict:
    """Returns { "2026-05-24": { "label": "...", "movies": [...] }, ... }"""
    print("\n[Revue] Loading calendar...")
    driver = make_driver()
    days: dict = {}

    try:
        driver.get(REVUE_URL)
        time.sleep(3)

        days = normalize_fc_days(driver, "Revue")

        total = sum(len(d["movies"]) for d in days.values())
        print(f"[Revue] Extracted {total} film(s) across {len(days)} day(s).")

    except Exception as e:
        print(f"[Revue] Error: {e}")
    finally:
        driver.quit()

    return days


# ─── Paradise Theatre scraper ─────────────────────────────────────────────────

def parse_paradise_timestamp(ts: str) -> str:
    """Convert a Unix timestamp (seconds) to 'YYYY-MM-DD'."""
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
        # director = ""
        # for label in block.select("span.show-spec-label"):
        #     if "Director" in label.get_text():
        #         director_val = label.find_next_sibling(string=True)
        #         if director_val:
        #             director = director_val.strip().lstrip(":").strip()
        #         else:
        #             # sometimes the value is the tail of the parent span
        #             parent = label.parent
        #             if parent:
        #                 full = parent.get_text(strip=True)
        #                 director = full.replace("Director:", "").strip()
        #         break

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
                    "director":  "",
                    "showtimes": showtimes,
                    "url":       movie_url,
                })

    total = sum(len(d["movies"]) for d in days.values())
    print(f"[Paradise] Extracted {total} film(s) across {len(days)} day(s).")
    return dict(sorted(days.items()))


# ─── Hot Docs Ted Rogers Cinema scraper ───────────────────────────────────────

def scrape_hotdocs() -> dict:
    """
    Returns { "2026-05-24": { "label": "...", "movies": [...] }, ... }

    boxoffice.hotdocs.ca blocks plain requests with a host allowlist — Selenium
    is required to load the page.

    Parse strategy (in priority order):
      1. JSON-LD <script type="application/ld+json"> — clean ISO dates, very reliable
      2. HTML fallback — div.Item.ItemShow + div.ShowingTimes
    """
    print("\n[Hot Docs] Loading schedule page...")
    driver = make_driver()
    days: dict = {}

    try:
        # Navigate to the public whats-on page first — the boxoffice subdomain
        # blocks direct requests, but clicking through from the main site works.
        driver.get("https://hotdocs.ca/whats-on")

        try:
            see_whats_on = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable(
                    (By.CSS_SELECTOR, "a.button.button--green.button--small.button--arrow")
                )
            )
            see_whats_on.click()
            print("[Hot Docs] Clicked 'See What's On', waiting for listing...")
        except Exception:
            print("[Hot Docs] Could not find 'See What's On' button.")

        # Wait for the boxoffice listing page to load
        try:
            WebDriverWait(driver, 20).until(
                lambda d: d.find_elements(By.CSS_SELECTOR, "div.Item.ItemShow")
                or d.find_elements(By.CSS_SELECTOR, "script[type='application/ld+json']")
            )
        except Exception:
            print("[Hot Docs] Timed out waiting for listing content.")

        time.sleep(2)
        soup = BeautifulSoup(driver.page_source, "html.parser")

    finally:
        driver.quit()

    # ── Primary: JSON-LD ──────────────────────────────────────────────────────
    ld_tag = soup.find("script", {"type": "application/ld+json"})
    if ld_tag and ld_tag.string:
        try:
            events = json.loads(ld_tag.string)
            if isinstance(events, dict):
                events = [events]

            for evt in events:
                name  = evt.get("name", "").strip()
                start = evt.get("startDate", "")
                if not name or not start:
                    continue

                try:
                    dt = datetime.fromisoformat(start)
                except ValueError:
                    continue

                date_key = dt.strftime("%Y-%m-%d")
                showtime = dt.strftime("%-I:%M %p").lstrip("0")
                label    = build_label(date_key)
                url      = evt.get("offers", {}).get("url", "")

                if date_key not in days:
                    days[date_key] = {"label": label, "movies": []}

                existing = next(
                    (m for m in days[date_key]["movies"] if m["movie"] == name), None
                )
                if existing:
                    if showtime not in existing["showtimes"]:
                        existing["showtimes"].append(showtime)
                else:
                    days[date_key]["movies"].append({
                        "movie":     name,
                        "director":  "",
                        "showtimes": [showtime],
                        "url":       url,
                    })

            if days:
                total = sum(len(d["movies"]) for d in days.values())
                print(f"[Hot Docs] Extracted {total} event(s) across {len(days)} day(s) "
                      f"(via JSON-LD).")
                return dict(sorted(days.items()))

        except Exception as e:
            print(f"[Hot Docs] JSON-LD parse failed ({e}), falling back to HTML.")

    # ── Fallback: rendered HTML ───────────────────────────────────────────────
    for item in soup.select("div.Item.ItemShow"):
        name_tag = item.select_one("h3.Name")
        if not name_tag:
            continue
        for sub in name_tag.select("div"):
            sub.decompose()
        title     = name_tag.get_text(strip=True)
        movie_url = item.select_one("a.ViewLink")
        movie_url = movie_url["href"] if movie_url else ""

        for showing_div in item.select("div.ShowingTimes"):
            date_span = showing_div.select_one("span.Date")
            time_span = showing_div.select_one("span.Showing")
            if not date_span or not time_span:
                continue

            date_text = date_span.get_text(strip=True)
            try:
                dt       = datetime.strptime(date_text, "%a, %b %d").replace(year=datetime.now().year)
                date_key = dt.strftime("%Y-%m-%d")
            except ValueError:
                continue

            showtime = time_span.get_text(strip=True)
            label    = build_label(date_key)

            if date_key not in days:
                days[date_key] = {"label": label, "movies": []}

            existing = next(
                (m for m in days[date_key]["movies"] if m["movie"] == title), None
            )
            if existing:
                if showtime not in existing["showtimes"]:
                    existing["showtimes"].append(showtime)
            else:
                days[date_key]["movies"].append({
                    "movie":     title,
                    "director":  "",
                    "showtimes": [showtime],
                    "url":       movie_url,
                })

    total = sum(len(d["movies"]) for d in days.values())
    print(f"[Hot Docs] Extracted {total} event(s) across {len(days)} day(s) (via HTML).")
    return dict(sorted(days.items()))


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


# ─── Cineplex scraper wrapper ─────────────────────────────────────────────────

CINEPLEX_THEATRES = (
    "Scotiabank Theatre Toronto",
    "Cineplex Cinemas Yonge-Eglinton and VIP",
)


def scrape_cineplex() -> dict:
    """Returns { theatre_name: { "YYYY-MM-DD": { "label": ..., "movies": [...] } } }"""
    try:
        from cineplex_scraper import scrape as run_cineplex
    except ImportError as e:
        raise RuntimeError(
            "cineplex_scraper.py not found alongside cinema_scraper.py"
        ) from e

    print("\n[Cineplex] Starting scrape of " + ", ".join(CINEPLEX_THEATRES) + "...")
    theatres = run_cineplex(headless=True)

    for name, days in theatres.items():
        total = sum(len(d["movies"]) for d in days.values())
        print(f"[Cineplex] {name}: {total} film(s) across {len(days)} day(s).")
    return theatres


# ─── Venue registry ───────────────────────────────────────────────────────────

# Maps a short slug to (display name, scrape function).
# Add new venues here and nowhere else.
#
# A venue whose scraper covers several theatres gives a tuple of names instead;
# its function then returns { theatre_name: days, ... } rather than just days.
VENUES: list[tuple[str, str | tuple[str, ...], callable]] = [
    ("tiff",     "TIFF Bell Lightbox",                scrape_tiff),
    ("carlton",  "Imagine Cinemas Carlton",            scrape_carlton),
    ("fox",      "Fox Theatre",                        scrape_fox),
    ("revue",    "Revue Cinema",                       scrape_revue),
    ("paradise", "Paradise Theatre",                   scrape_paradise),
    ("hotdocs",  "Hot Docs Ted Rogers Cinema",         scrape_hotdocs),
    ("cineplex", CINEPLEX_THEATRES,                    scrape_cineplex),
]


def venue_names(name) -> list[str]:
    """Theatre name(s) for a VENUES entry, always as a list."""
    return list(name) if isinstance(name, tuple) else [name]


def add_result(results: dict, name, data: dict) -> int:
    """Merge one scraper's return value into results; returns films added."""
    if not data:
        return 0
    per_theatre = data if isinstance(name, tuple) else {name: data}
    films = 0
    for theatre, days in per_theatre.items():
        if days:
            results[theatre] = days
            films += sum(len(d["movies"]) for d in days.values())
    return films


# ─── Parallel scraping ────────────────────────────────────────────────────────

import threading

def _scrape_one(slug: str, name: str, fn: callable, results: dict, lock: threading.Lock):
    """Run a single scrape function in a thread, storing the result safely."""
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
    """Run all scrape functions concurrently using threads. Failures are isolated."""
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
            "  python cinema_scraper.py                   # all venues, sequential\n"
            "  python cinema_scraper.py --parallel        # all venues, parallel\n"
            "  python cinema_scraper.py --tiff-only       # one venue\n"
            "  python cinema_scraper.py --parallel --tiff-only --fox-only  # subset, parallel\n"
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

    # One flag per venue — dynamically generated from VENUES registry
    for slug, name, _ in VENUES:
        parser.add_argument(f"--{slug}-only", action="store_true",
                            help=f"Include {' + '.join(venue_names(name))}")

    args = parser.parse_args()

    # Build the list of venues to run
    any_only = any(getattr(args, f"{slug}_only") for slug, _, __ in VENUES)
    venues_to_run = [
        (slug, name, fn)
        for slug, name, fn in VENUES
        if not any_only or getattr(args, f"{slug}_only")
    ]

    # ── Try cache first ──
    if not args.no_cache:
        cached = load_cache(args.cache_hours)
        if cached:
            print_summary(cached)
            if args.output.endswith(".csv"):
                save_csv(cached, args.output)
            else:
                save_json(cached, args.output)
            return

    # ── Drop existing DB rows for the venues being scraped ──
    drop_cinemas_from_db([n for _, name, _ in venues_to_run for n in venue_names(name)])

    # ── Scrape ──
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