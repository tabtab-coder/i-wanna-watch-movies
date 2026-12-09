import time

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By

from utils import make_driver, normalize_fc_days

NAME = "Fox Theatre"
FOX_URL = "https://www.foxtheatre.ca/whats-on/now-showing/"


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
