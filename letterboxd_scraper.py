import json

from selenium import webdriver
from selenium.webdriver.common.by import By
import time
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException

username = "tabtab"
page = 1

options = webdriver.ChromeOptions()
# options.add_argument('--ignore-certificate-errors')
# options.add_argument("--no-sandbox")
# options.add_argument("--disable-gpu")
# options.add_argument("--disable-blink-features=AutomationControlled")
# options.add_experimental_option("excludeSwitches", ["enable-automation"])
# options.add_experimental_option("useAutomationExtension", False)

options.page_load_strategy = "eager"
options.add_argument("--log-level=3") 

driver = webdriver.Chrome(options=options)


# time.sleep(3)
print("in")

while True:
  url = f"https://letterboxd.com/{username}/watchlist/page/{page}"
  
  driver.get(url)
  wait = WebDriverWait(driver, 10)
  titles = []

  grid = wait.until(EC.presence_of_element_located((By.CLASS_NAME, "poster-grid")))
  movies = grid.find_elements(By.CLASS_NAME, "griditem")
  print(len(movies))

  for item in movies:
      el = item.find_element(By.CLASS_NAME, "frame-title")
      film_name = el.get_attribute("textContent")[:-6].strip()
      released_year = el.get_attribute("textContent")[-6:].strip("(").strip(")")
      titles.append((film_name, released_year))
      
  # if not driver.find_element(By.CLASS_NAME, "pagination"):
  #   print("no next page")
  #   break 
  
  # pagination = driver.find_element(By.CLASS_NAME, "pagination")
  # pagination_next = pagination.find_element(By.CLASS_NAME, "next")
  # page = pagination_next.get_attribute("href").strip().split("/")[-2]
  # time.sleep(6)

        
print(titles)

formatted_titles = [{"film_name": entry[0], "released_year": entry[1]} for entry in titles]

data = {"wishlist": formatted_titles}

with open("letterboxd_wishlist.json", "w") as json_file:
    json.dump(data, json_file, indent=4)
        
# driver.implicitly_wait(0.5)

# driver.maximize_window()
# Wait for the page to load
# driver.implicitly_wait(10)


# grid = driver.find_element(By.CLASS_NAME, "poster-grid")
# print(grid)
# movies = grid.find_elements(By.CLASS_NAME, "griditem")

# print([item.find_element(By.CLASS_NAME, "frame-title").text for item in movies])

# text_box.send_keys("Selenium")
# submit_button.click()

driver.quit()
