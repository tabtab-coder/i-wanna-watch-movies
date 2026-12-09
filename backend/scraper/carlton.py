"""Imagine Cinemas Carlton scraper."""

import random
import time

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from utils import HEADERS, build_label, make_driver

NAME = "Imagine Cinemas Carlton"
CARLTON_URL = "https://imaginecinemas.com/cinema/carlton/"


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
