"""
Cineplex scraper -> movie dictionary.

Output shape (written to cineplex_movies.json):
{
  "Movie Title": {
    "Scotiabank Theatre Toronto": {"Fri, Oct 9": ["4:00 PM", "7:15 PM"], ...},
    "Cineplex Cinemas Yonge-Eglinton and VIP": {...}
  },
  ...
}

Requirements:  pip install selenium   (Selenium 4.6+ fetches chromedriver itself)
Run:           python cineplex_scraper.py            (add --headless to hide the browser)
"""

import argparse
import json
import re
import time
from datetime import datetime

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

import threading

MAX_WORKERS = 3  # more browsers than this puts too much load on Cineplex at once



HOME_URL = "https://www.cineplex.com/"

THEATRES = [
    "Scotiabank Theatre Toronto",
    "Cineplex Cinemas Yonge-Eglinton and VIP",
]

# International titles containing any of these words are added to the blacklist.
INTERNATIONAL_KEYWORDS = ["punjab", "hindi", "tagalog"]

# Tab id -> grid container id
TABS = {
    "events": ("category-tab-event", "cineplex-Events-category-grid-container"),
    "international": ("category-tab-international", "cineplex-International-category-grid-container"),
    "all": ("category-tab-all", "cineplex-Movies-category-grid-container"),
}

# Class names on cineplex.com carry build hashes (e.g. __1oDm1). Matching on the
# stable prefix keeps the script working after their next deploy.
def cls(prefix: str) -> str:
    return f"contains(@class, '{prefix}')"


SCREEN_CONTAINER = "HomepageCategoryTabs_screenContainer"

#movie - date - theatre
SELECT_BUTTONS = "ShowtimesContent_selectButtonsContainer"

MOVIES_CONTAINER = "SelectMoviesDrawer_moviesContainer"
MOVIE_BUTTON = "SelectMoviesDrawer_movieContainer"
MOVIE_TITLE = "SelectMoviesDrawer_movieTitle"

SHOWTIME_DETAILS = "MovieDetails_showtimeDetailsContainer"

SHOW_MORE_BUTTON = "ShowMoreCard_card__18L8Z"  # the "show more" button in each homepage grid
SHOW_MORE = "ShowMoreCard_card"  # prefix, used only if the exact class above disappears

# id="metanav-route-9-container"
BACK_CONTAINER="metanav-route-9-container"

DATE_BUTTON = "SelectDateDrawer_dateContainer__UOXZm"  # one button per date in the date drawer


# --------------------------------------------------------------------------- helpers

def norm(text: str) -> str:
    """Normalise a title for comparison."""
    return re.sub(r"\s+", " ", (text or "")).strip().lower()


def safe_click(driver, el):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
    try:
        el.click()
    except (ElementClickInterceptedException, ElementNotInteractableException,
            StaleElementReferenceException):
        driver.execute_script("arguments[0].click();", el)


def dismiss_cookie_banner(driver, timeout=2):
    """Click OK on the OneTrust container (ot-sdk-container) if it shows up."""
    xpath = (
        "//*[@id='onetrust-accept-btn-handler']"
        " | //*[@id='ot-sdk-container']//button"
        " | //*[contains(@id,'onetrust')]//button[normalize-space()='OK' or normalize-space()='Ok']"
    )
    try:
        btn = WebDriverWait(driver, timeout).until(EC.element_to_be_clickable((By.XPATH, xpath)))
        safe_click(driver, btn)
        time.sleep(1)
    except TimeoutException:
        pass  # banner didn't appear


def grid_container(driver, grid_id, timeout=2):
    """Grid lives in the sibling of HomepageCategoryTabs_screenContainer."""
    xpath = (
        f"//div[{cls(SCREEN_CONTAINER)}]/following-sibling::*//*[@id='{grid_id}']"
        f" | //div[{cls(SCREEN_CONTAINER)}]/following-sibling::*[@id='{grid_id}']"
    )
    try:
        return WebDriverWait(driver, timeout).until(EC.presence_of_element_located((By.XPATH, xpath)))
    except TimeoutException:
        # Fall back to the id alone if the sibling structure changes.
        return WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.ID, grid_id)))


def find_show_more(container):
    """Return the button with class ShowMoreCard_card__18L8Z nested in the grid, or None."""
    buttons = container.find_elements(By.CLASS_NAME, SHOW_MORE_BUTTON)
    if not buttons:
        # Fallback in case Cineplex redeploys and the __18L8Z suffix changes.
        buttons = container.find_elements(By.XPATH, f".//*[{cls(SHOW_MORE)}]")
    return buttons[0] if buttons else None


def expand_grid(driver, grid_id, max_clicks=100):
    """While a ShowMoreCard_card__18L8Z button exists in the grid, click it and wait 1s."""
    clicks = 0
    for _ in range(max_clicks):
        container = grid_container(driver, grid_id)
        button = find_show_more(container)
        if button is None:
            print(f"[{grid_id}] show-more clicked {clicks} time(s); none left")
            return
        try:
            safe_click(driver, button)
            clicks += 1
        except StaleElementReferenceException:
            pass  # grid re-rendered mid-click; re-query on the next pass
        time.sleep(1)
    print(f"[{grid_id}] stopped after {max_clicks} clicks; show-more button still present")


def grid_titles(driver, grid_id, links=None):
    """Collect movie names from a homepage grid (tries several card patterns)."""
    container = grid_container(driver, grid_id)
    titles = []
    for xp in [
        ".//*[self::h2 or self::h3 or self::h4 or self::p or self::span][contains(@class,'itle')]",
        ".//a[@aria-label]",
        ".//img[@alt]",
    ]:
        # Skip anything inside the show-more card so its label isn't taken as a title.
        xp += f"[not(ancestor-or-self::*[{cls(SHOW_MORE)}])]"
        els = container.find_elements(By.XPATH, xp)
        for el in els:
            t = el.text or el.get_attribute("aria-label") or el.get_attribute("alt") or ""
            t = t.strip()
            if t and t not in titles:
                titles.append(t)
                if links is not None:
                    anchors = el.find_elements(By.XPATH, "./ancestor-or-self::a[@href][1]")
                    if anchors:
                        links[norm(t)] = anchors[0].get_attribute("href")  # absolute URL
        if titles:
            break
    return titles


def scrape_tab(driver, key, expand=True, links=None):
    tab_id, grid_id = TABS[key]
    tab = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.ID, tab_id)))
    safe_click(driver, tab)
    time.sleep(1.5)
    if expand:
        expand_grid(driver, grid_id)
    titles = grid_titles(driver, grid_id, links)
    print(f"[{key}] {len(titles)} titles \n{titles}")
    return titles


# --------------------------------------------------------------------------- showtimes page

def select_card(driver, testid):
    container = WebDriverWait(driver, 1).until(
        EC.presence_of_element_located((By.XPATH, f"//div[{cls(SELECT_BUTTONS)}]"))
    )
    card = container.find_element(By.CSS_SELECTOR, f"[data-testid='{testid}']")
    safe_click(driver, card)
    time.sleep(2)


def go_back(driver, testid):
    container = WebDriverWait(driver, 1).until(
        EC.presence_of_element_located((By.ID, BACK_CONTAINER))
    )
    card = container.find_element(By.CSS_SELECTOR, f"[data-testid='{testid}']")
    safe_click(driver, card)
    time.sleep(1)


def open_drawer_root(driver):
    """Best guess at the currently open drawer/dialog element."""
    for xp in ["//*[@role='dialog']", "//*[contains(@class,'Drawer')]"]:
        els = [e for e in driver.find_elements(By.XPATH, xp) if e.is_displayed()]
        if els:
            return els[-1]
    return driver.find_element(By.TAG_NAME, "body")


def close_drawer(driver):
    driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
    time.sleep(1)


def drawer_movie_titles(driver):
    #container=ShowtimesContent_selectButtonsContainer__pjgcm
    #class=TicketModuleButton_button__gOEtJ
    #id="meta-nav-menu--tickets"
    select_card(driver, "select-movie")
    container = WebDriverWait(driver, 1).until(
        EC.presence_of_element_located((By.XPATH, f"//div[{cls(MOVIES_CONTAINER)}]"))
    )
    titles = [
        el.text.strip()
        for el in container.find_elements(By.XPATH, f".//*[{cls(MOVIE_TITLE)}]")
        if el.text.strip()
    ]
    close_drawer(driver)
    return titles


def pick_movie(driver, title):
        # 4. Tickets page
    tickets = WebDriverWait(driver, 1).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, "#meta-nav-container--tickets #meta-nav-menu--tickets"))
    )
    safe_click(driver, tickets)
    time.sleep(1)
    dismiss_cookie_banner(driver, timeout=3)
    
    select_card(driver, "select-movie")
    container = WebDriverWait(driver, 1).until(
        EC.presence_of_element_located((By.XPATH, f"//div[{cls(MOVIES_CONTAINER)}]"))
    )
    for btn in container.find_elements(By.XPATH, f".//*[{cls(MOVIE_BUTTON)}]"):
        try:
            t = btn.find_element(By.XPATH, f".//*[{cls(MOVIE_TITLE)}]").text
        except NoSuchElementException:
            continue
        if norm(t) == norm(title):
            safe_click(driver, btn)
            time.sleep(2)  # returns to the showtimes page
            return True
    # close_drawer(driver)
    return False



# def pick_theatre(driver, theatre):
    # select_card(driver, "select-theatre")
    # drawer = open_drawer_root(driver)

    # # If the drawer has a search box, type the name to bring the theatre into view.
    # # inputs = [i for i in drawer.find_elements(By.TAG_NAME, "input") if i.is_displayed()]
    # inputs = [
    #     i for i in drawer.find_elements(
    #         By.XPATH, ".//input[not(@type) or @type='text' or @type='search']"
    #     )
    #     if i.is_displayed() and i.is_enabled()
    # ]

    # if inputs:
    #     try:
    #         inputs[0].clear()
    #         inputs[0].send_keys(theatre)
    #         time.sleep(1)
    #     except ElementNotInteractableException:
    #         pass  # box can't be typed into; look for the name in the full list instead

    # xpath = f".//*[normalize-space(text())=\"{theatre}\"]"
    # try:
    #     label = WebDriverWait(drawer, 2).until(lambda d: d.find_element(By.XPATH, xpath))
    #     print("label:", label.tag_name, repr(label.text))
    # except TimeoutException:
    #     close_drawer(driver)
    #     return False
    # # Click the nearest clickable ancestor (button / link / role=button), else the label.
    # try:
    #     target = label.find_element(By.XPATH, "./ancestor-or-self::*[self::button or self::a or @role='button'][1]")
    #     print("target:", target.tag_name, target.get_attribute("class"))
    # except NoSuchElementException:
    #     target = label
        
    # print('target', target)
    # safe_click(driver, target)
    # time.sleep(3)
    # return True

def pick_theatre(driver, theatre):
    """Expand this theatre's accordion section (without collapsing it if already open)."""
    xpath = (
        "//button[contains(@class,'TheatreAccordionItem_accordionButton')]"
        f"[.//h2[normalize-space(.)=\"{theatre}\"]]"
    )
    try:
        button = WebDriverWait(driver, 3).until(lambda d: d.find_element(By.XPATH, xpath))
    except TimeoutException:
        return False
    expanded = "accordionExpanded" in (button.get_attribute("class") or "")
    print(f"{theatre}: accordion {'already open' if expanded else 'opening'}")
    if not expanded:
        safe_click(driver, button)
        time.sleep(1)
    return True


# def date_options(driver):
#     """Open the date card and return the option labels (in order)."""
#     select_card(driver, "select-date")
#     drawer = open_drawer_root(driver)
#     opts = [
#         b for b in drawer.find_elements(By.XPATH, ".//button | .//*[@role='button'] | .//li")
#         if b.is_displayed() and b.text.strip()
#     ]
#     # Drop drawer chrome like Close / Cancel.
#     labels = [o.text.strip() for o in opts if norm(o.text) not in {"close", "cancel", "done", "x"}]
#     return labels


def date_buttons(driver, timeout=5):
    """Date options in the open date drawer: only buttons with class
    SelectDateDrawer_dateContainer__UOXZm (so the Back button is ignored)."""
    xpath = f"//*[contains(concat(' ', normalize-space(@class), ' '), ' {DATE_BUTTON} ')]"
    try:
        WebDriverWait(driver, timeout).until(lambda d: d.find_elements(By.XPATH, xpath))
    except TimeoutException:
        return []
    return [b for b in driver.find_elements(By.XPATH, xpath) if b.is_displayed() and b.text.strip()]


def date_options(driver):
    """Open the date card and return the option labels (in order)."""
    select_card(driver, "select-date")
    return [b.text.strip() for b in date_buttons(driver)]


# def pick_date(driver, label):
#     select_card(driver, "select-date")
#     drawer = open_drawer_root(driver)
#     for o in drawer.find_elements(By.XPATH, ".//button | .//*[@role='button'] | .//li"):
#         if o.is_displayed() and o.text.strip() == label:
#             safe_click(driver, o)
#             time.sleep(2)
#             return True
#     # close_drawer(driver)
#     return False


def pick_date(driver, label):
    select_card(driver, "select-date")
    for b in date_buttons(driver):
        if b.text.strip() == label:
            safe_click(driver, b)
            time.sleep(2)
            return True
    close_drawer(driver)
    return False


def read_showtimes(driver):
    details = driver.find_elements(By.XPATH, f"//div[{cls(SHOWTIME_DETAILS)}]")
    print("showtimes", details)
    if not details:
        return []
    times = []
    for block in details[0].find_elements(By.CSS_SELECTOR, "[data-testid='showtime-details-container']"):
        for btn in block.find_elements(By.TAG_NAME, "button"):
            t = btn.text.strip()
            if t and t not in times:
                times.append(t)
    return times


# --------------------------------------------------------------------------- main flow

# Ad / tracking hosts blocked at the network level, so ads never load
# regardless of which layout or user agent the site decides to serve.
BLOCKED_URLS = [
    "*doubleclick.net*",
    "*googlesyndication.com*",
    "*googleadservices.com*",
    "*google-analytics.com*",
    "*googletagservices.com*",
    "*adnxs.com*",
    "*amazon-adsystem.com*",
    "*criteo.com*",
    "*taboola.com*",
    "*outbrain.com*",
    "*moatads.com*",
    "*adsafeprotected.com*",
    "*pubmatic.com*",
    "*rubiconproject.com*",
    "*casalemedia.com*",
]


def build_driver(headless):
    opts = webdriver.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    driver = webdriver.Chrome(options=opts)

    # Headless Chrome reports "HeadlessChrome" in its UA; swap that for the real
    # installed version so the UA always matches the actual browser.
    ua = driver.execute_script("return navigator.userAgent").replace("HeadlessChrome", "Chrome")
    driver.execute_cdp_cmd("Network.setUserAgentOverride", {"userAgent": ua})

    # Runs on every page load (a plain execute_script would only hit about:blank).
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"},
    )

    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setBlockedURLs", {"urls": BLOCKED_URLS})
    return driver

TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*([AaPp][Mm])\s*$")
DATE_RE = re.compile(r"([A-Z][a-z]+ \d{1,2}, \d{4})")


def parse_date(label):
    """'Tomorrow\\nOctober 15, 2026' -> datetime.date(2026, 10, 15), or None."""
    m = DATE_RE.search(label or "")
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%B %d, %Y").date()
    except ValueError:
        return None


def clean_times(raw_times):
    """Keep only real times ('Preview seats' etc. dropped), format as '4:20PM',
    remove duplicates and sort from earliest to latest."""
    found = {}
    for t in raw_times:
        m = TIME_RE.match(t)
        if not m:
            continue
        hour, minute, ampm = int(m.group(1)), int(m.group(2)), m.group(3).upper()
        minutes = (hour % 12 + (12 if ampm == "PM" else 0)) * 60 + minute
        found[minutes] = f"{hour}:{minute:02d}{ampm}"
    return [found[k] for k in sorted(found)]


def restructure(raw, urls):
    """{movie: {theatre: {date_label: [times]}}}
    -> {theatre: {"YYYY-MM-DD": {"label": ..., "movies": [{movie, director,
       showtimes, url, programme_types}]}}}   (same shape as the TIFF output)"""
    out = {}
    for movie, theatres in raw.items():
        for theatre, dates in theatres.items():
            for label, times in dates.items():
                d = parse_date(label)
                showtimes = clean_times(times)
                if d is None or not showtimes:
                    continue
                day = out.setdefault(theatre, {}).setdefault(
                    d.isoformat(),
                    {"label": f"{d:%a}, {d:%b} {d.day}, {d.year}", "movies": []},
                )
                day["movies"].append({
                    "movie": movie,
                    "director": None,        # Cineplex's pages scraped here don't list it
                    "showtimes": showtimes,
                    "url": urls.get(norm(movie)),
                    "programme_types": [],   # no equivalent category on Cineplex
                })
    # Sort dates and movies so the file reads in order.
    for theatre in out:
        out[theatre] = dict(sorted(out[theatre].items()))
        for day in out[theatre].values():
            day["movies"].sort(key=lambda m: m["movie"].lower())
    return out




def scrape_movie(driver, movie, tag=""):
    """Showtimes for one movie: {theatre: {date_label: [times]}}."""
    print(f"{tag}> {movie}")
    per_theatre = {}
    for theatre in THEATRES:
        if not pick_movie(driver, movie):
            break
        if not pick_theatre(driver, theatre):
            print(f"{tag}    {theatre}: not found")
            continue

        labels = date_options(driver)
        go_back(driver, "back-button")
        per_date = {}
        for label in labels:
            if not pick_date(driver, label):
                continue
            times = read_showtimes(driver)
            if times:
                per_date[label] = times
        if per_date:
            per_theatre[theatre] = per_date
            print(f"{tag}    {movie} / {theatre}: {sum(len(v) for v in per_date.values())} showtimes")
    return per_theatre


def movie_worker(wid, todo, result, lock, headless):
    """Own browser, starts at the homepage, takes movies off the shared list
    (removing them so no other thread repeats one) until it's empty."""
    tag = f"[w{wid}] "
    driver = build_driver(headless)
    try:
        driver.get(HOME_URL)
        dismiss_cookie_banner(driver)
        while True:
            with lock:
                if not todo:
                    break
                movie = todo.pop(0)
                print(f"{tag}took '{movie}' ({len(todo)} left)")
            try:
                data = scrape_movie(driver, movie, tag)
                if data:
                    with lock:
                        result[movie] = data
            except Exception as e:  # one bad movie shouldn't stop this thread
                print(f"{tag}! {movie} failed: {e}")
                driver.get(HOME_URL)  # reset; pick_movie clicks Tickets from here
    finally:
        driver.quit()


def scrape(headless=True, workers=MAX_WORKERS):

    driver = build_driver(headless)
    try:
        driver.get(HOME_URL)
        dismiss_cookie_banner(driver)
        # 1. Events -> blacklist
        blacklist = scrape_tab(driver, "events")

        # 2. International -> keep only titles with punjab/hindi/tagalog, add to blacklist
        international = scrape_tab(driver, "international")
        flagged = [t for t in international if any(k in norm(t) for k in INTERNATIONAL_KEYWORDS)]
        blacklist += flagged
        print(f"Blacklist: {len(blacklist)} titles ({len(flagged)} from international)")

        # 3. All movies minus blacklist
        blocked = {norm(t) for t in blacklist}
        movie_urls = {}
        all_movies = scrape_tab(driver, "all", links=movie_urls)
        movies = [m for m in all_movies if norm(m) not in blocked]
        print(f"Movies to scrape: {len(movies)}")
        
        # movies = ["Street Fighter"]
        # 4. Tickets page
        tickets = WebDriverWait(driver, 1).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "#meta-nav-container--tickets #meta-nav-menu--tickets"))
        )
        safe_click(driver, tickets)
        # time.sleep(2)
        # dismiss_cookie_banner(driver, timeout=3)

        available = {norm(t) for t in drawer_movie_titles(driver)}

        todo = []
        for movie in movies:
            if norm(movie) in available:
                todo.append(movie)
            else:
                print(f"  - {movie}: not in tickets drawer, skipped")
    finally:
        driver.quit()  # list is built; this browser isn't needed any more

    workers = max(1, min(workers, MAX_WORKERS, len(todo)))
    result, lock = {}, threading.Lock()
    print(f"Scraping {len(todo)} movies with {workers} thread(s)...")
    threads = [
        threading.Thread(target=movie_worker, args=(i + 1, todo, result, lock, headless))
        for i in range(workers)
    ]
    for t in threads:
        t.start()
        time.sleep(2)  # stagger start-up so the homepage isn't hit all at once
    for t in threads:
        t.join()

    return restructure(result, movie_urls)


# def scrape(headless=True):
    
#     driver = build_driver(headless)
#     try:
#         driver.get(HOME_URL)
#         dismiss_cookie_banner(driver)

#         # 1. Events -> blacklist
#         blacklist = scrape_tab(driver, "events")

#         # 2. International -> keep only titles with punjab/hindi/tagalog, add to blacklist
#         international = scrape_tab(driver, "international")
#         flagged = [t for t in international if any(k in norm(t) for k in INTERNATIONAL_KEYWORDS)]
#         blacklist += flagged
#         print(f"Blacklist: {len(blacklist)} titles ({len(flagged)} from international)")

#         # 3. All movies minus blacklist
#         blocked = {norm(t) for t in blacklist}
#         movie_urls = {}
#         all_movies = scrape_tab(driver, "all", links=movie_urls)
#         movies = [m for m in all_movies if norm(m) not in blocked]
#         print(f"Movies to scrape: {len(movies)}")
        
#         # 4. Tickets page
#         tickets = WebDriverWait(driver, 1).until(
#             EC.element_to_be_clickable((By.CSS_SELECTOR, "#meta-nav-container--tickets #meta-nav-menu--tickets"))
#         )
#         safe_click(driver, tickets)
#         # time.sleep(2)
#         # dismiss_cookie_banner(driver, timeout=3)

#         available = {norm(t) for t in drawer_movie_titles(driver)}

#         result = {}
#         for movie in movies:
#             if norm(movie) not in available:
#                 print(f"  - {movie}: not in tickets drawer, skipped")
#                 continue
#             print(f"> {movie}")
#             for theatre in THEATRES:
#                 if not pick_movie(driver, movie):
#                     break
#                 if not pick_theatre(driver, theatre):
#                     print(f"    {theatre}: not found")
#                     continue
                
#                 print(movie, theatre)

#                 labels = date_options(driver)
#                 print("labels::: ", labels)
#                 go_back(driver, "back-button")
#                 print("went back now")
#                 # close_drawer(driver)
#                 per_date = {}
#                 for label in labels:
#                     print()
#                     if not pick_date(driver, label):
#                         continue
#                     times = read_showtimes(driver)
#                     if times:
#                         per_date[label] = times
#                 if per_date:
#                     result.setdefault(movie, {})[theatre] = per_date
#                     print(f"    {theatre}: {sum(len(v) for v in per_date.values())} showtimes")
#         return restructure(result, movie_urls)

#     finally:
#         driver.quit()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--out", default="cineplex_movies.json")
    args = ap.parse_args()

    output = scrape(args.headless)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(output)} theatres to {args.out}")

if __name__ == "__main__":
    main()