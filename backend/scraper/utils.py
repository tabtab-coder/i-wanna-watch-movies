"""Shared helpers used by the individual cinema scrapers."""

import random
import time
from datetime import datetime

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

HEADERS = {"User-Agent": USER_AGENT}


# ─── Shared browser setup ─────────────────────────────────────────────────────

def make_driver() -> webdriver.Chrome:
    opts = Options()
    # opts.add_argument("--headless=new")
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
    last_height = (driver.execute_script("return Math.max(document.body ? document.body.scrollHeight : 0, document.documentElement ? document.documentElement.scrollHeight : 0)") or 0)
    current_pos = 0
    step = max(last_height // 6, 400)
    while current_pos < last_height:
        current_pos += step
        driver.execute_script(f"window.scrollTo(0, {current_pos})")
        time.sleep(random.uniform(0.6, 1.3))
        last_height = (driver.execute_script("return Math.max(document.body ? document.body.scrollHeight : 0, document.documentElement ? document.documentElement.scrollHeight : 0)") or 0)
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
