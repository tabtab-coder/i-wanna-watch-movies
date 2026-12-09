"""TIFF Bell Lightbox scraper."""

import random
import time
from pathlib import Path

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from utils import build_label, make_driver, safe_attr, safe_text, scroll_to_bottom

NAME = "TIFF Bell Lightbox"
TIFF_URL = "https://tiff.net/calendar"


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
    """
    Returns { "2026-04-19": { "label": "...", "movies": [...] }, ... }
    """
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

                url = safe_attr(item, By.CSS_SELECTOR, "h3.style__cardTitle___3rkLd a", "href")
                director = safe_text(item, By.CSS_SELECTOR, "div.style__cardDirectors___2NAuU")

                programme_els = item.find_elements(By.CSS_SELECTOR, "div.style__programmeLinks___3DqkH a")
                programme_types = [p.text.strip() for p in programme_els if p.text.strip()]

                time_els  = item.find_elements(By.CSS_SELECTOR, "div.style__screeningButton___3rUW8 span:first-child")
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
            Path("tiff_dump.txt").write_text(driver.find_element(By.TAG_NAME, "body").text, encoding="utf-8")
            print("[TIFF] Nothing found — page text saved to tiff_dump.txt")

        total = sum(len(d["movies"]) for d in days.values())
        print(f"[TIFF] Extracted {total} film(s) across {len(days)} day(s).")

    finally:
        driver.quit()

    return dict(sorted(days.items()))
