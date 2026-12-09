"""Hot Docs Ted Rogers Cinema scraper."""

import json
import random
import time
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from utils import build_label, make_driver

NAME = "Hot Docs Ted Rogers Cinema"
HOTDOCS_URL = "https://hotdocs.ca/whats-on"


def scrape_hotdocs() -> dict:
    """
    Returns { "2026-05-24": { "label": "...", "movies": [...] }, ... }
    """
    print("\n[Hot Docs] Loading schedule page...")
    driver = make_driver()
    days: dict = {}

    try:
        driver.get(HOTDOCS_URL)

        try:
            close_btn = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "button.mfp-close"))
            )
            close_btn.click()
            print("[Hot Docs] Closed popup.")
            time.sleep(0.5)
        except Exception:
            pass

        try:
            see_whats_on = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable(
                    (By.CSS_SELECTOR,
                     "a.button.button--green.button--arrow[href*='websales/pages/list.aspx']")
                )
            )
            try:
                see_whats_on.click()
            except Exception:
                driver.execute_script("arguments[0].click();", see_whats_on)
            print("[Hot Docs] Clicked 'See What's On', waiting for listing...")
        except Exception:
            print("[Hot Docs] No 'See What's On' button found, continuing.")

        try:
            WebDriverWait(driver, 20).until(
                lambda d: d.find_elements(By.CSS_SELECTOR, "div.Item.ItemShow")
                or d.find_elements(By.CSS_SELECTOR, "script[type='application/ld+json']")
            )
        except Exception:
            print("[Hot Docs] Timed out waiting for listing content.")

        time.sleep(2)
        listing_url = driver.current_url
        soup = BeautifulSoup(driver.page_source, "html.parser")

        days = _parse_listing(soup, listing_url)
        _fetch_film_details(driver, days)

    finally:
        driver.quit()

    total = sum(len(d["movies"]) for d in days.values())
    print(f"[Hot Docs] Extracted {total} event(s) across {len(days)} day(s).")
    return dict(sorted(days.items()))


def _fetch_film_details(driver, days: dict) -> None:
    """
    Visit each unique film page and read #evtPropLinks:
      aria-label="Director(s): Sean Menard"  → director
      aria-label="Copyright: 2025"           → appended to title as "NAME (2025)"
    Updates `days` in place.
    """
    urls = {m["url"] for d in days.values() for m in d["movies"] if m["url"]}
    print(f"[Hot Docs] Fetching film details for {len(urls)} film page(s)...")
    details: dict = {}  # url -> (director, year)

    for url in sorted(urls):
        director, year = "", ""
        try:
            driver.get(url)
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "evtPropLinks"))
            )
            page = BeautifulSoup(driver.page_source, "html.parser")
            directors = []
            for el in page.select("#evtPropLinks [aria-label]"):
                key, _, value = el["aria-label"].partition(":")
                key, value = key.strip(), value.strip()
                if key == "Director(s)" and value:
                    directors.append(value)
                elif key == "Copyright" and value and not year:
                    year = value
            director = ", ".join(directors)
        except Exception:
            pass
        details[url] = (director, year)
        time.sleep(random.uniform(0.4, 1.0))

    for d in days.values():
        for m in d["movies"]:
            director, year = details.get(m["url"], ("", ""))
            if director and not m["director"]:
                m["director"] = director
            if year and not m["movie"].endswith(f"({year})"):
                m["movie"] = f"{m['movie']} ({year})"

def _parse_html(soup: BeautifulSoup, base_url: str) -> dict:
    """
    Parse showtimes as shown on the rendered page (already Toronto time).
    """

    days: dict = {}
    for item in soup.select("div.Item.ItemShow"):
        name_tag = item.select_one("h3.Name")
        if not name_tag:
            continue
        for sub in name_tag.select("div"):
            sub.decompose()
        title     = name_tag.get_text(strip=True)
        movie_url = item.select_one("a.ViewLink")
        movie_url = urljoin(base_url, movie_url["href"]) if movie_url else ""

        for showing_div in item.select("div.ShowingTimes"):
            date_span = showing_div.select_one("span.Date")
            time_span = showing_div.select_one("span.Showing")
            if not date_span or not time_span:
                continue

            date_text = date_span.get_text(strip=True)
            try:
                dt = datetime.strptime(date_text, "%a, %b %d").replace(year=datetime.now().year)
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
    return days

def _parse_listing(soup: BeautifulSoup, base_url: str) -> dict:
    days: dict = {}
    
    days = _parse_html(soup, base_url)
    if days:
        return days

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
                url      = urljoin(base_url, evt.get("offers", {}).get("url", "") or "")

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
                return days

        except Exception as e:
            print(f"[Hot Docs] JSON-LD parse failed ({e}), skipping.")

    return days

