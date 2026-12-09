import random
import re
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from utils import make_driver, normalize_fc_days

NAME = "Revue Cinema"
REVUE_URL = "https://revuecinema.ca/calendar/"


DIRECTOR_DIV_ID = "brxe-vseovw"  # Bricks element holding "Cast/Crew Info" on Revue film pages


def parse_director(text: str) -> str:
    """'
    Cast/Crew Info\\nDirector: Various | Cast:'  →  'Various'
    """
    m = re.search(r"Directors?\s*:\s*([^|\n]*)", text or "")
    return m.group(1).strip() if m else ""


def fill_directors(driver: webdriver.Chrome, days: dict, venue_tag: str):
    """
    Visit each film's page and fill in movie["director"] from the
    <p> inside div#brxe-vseovw. Each URL is visited once, however many days it shows.
    """
    urls = {m["url"] for day in days.values() for m in day["movies"] if m["url"]}
    print(f"[{venue_tag}] Fetching director info from {len(urls)} film page(s)...")

    directors: dict[str, str] = {}
    for url in urls:
        director = ""
        try:
            driver.get(url)
            div = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, DIRECTOR_DIV_ID))
            )
            for p in div.find_elements(By.TAG_NAME, "p"):
                director = parse_director(p.get_property("innerText"))
                if director:
                    break
        except Exception as e:
            print(f"[{venue_tag}] No director info at {url} ({type(e).__name__})")
        directors[url] = director
        time.sleep(random.uniform(0.5, 1.2))

    for day in days.values():
        for m in day["movies"]:
            m["director"] = directors.get(m["url"], "")

    found = sum(1 for d in directors.values() if d)
    print(f"[{venue_tag}] Found directors for {found}/{len(urls)} film(s).")


def scrape_revue() -> dict:
    """
    Returns { "2026-05-24": { "label": "...", "movies": [...] }, ... }
    """
    print("\n[Revue] Loading calendar...")
    driver = make_driver()
    days: dict = {}

    try:
        driver.get(REVUE_URL)
        time.sleep(2)

        days = normalize_fc_days(driver, "Revue")
        fill_directors(driver, days, "Revue")

        total = sum(len(d["movies"]) for d in days.values())
        print(f"[Revue] Extracted {total} film(s) across {len(days)} day(s).")

    except Exception as e:
        print(f"[Revue] Error: {e}")
    finally:
        driver.quit()

    return days
