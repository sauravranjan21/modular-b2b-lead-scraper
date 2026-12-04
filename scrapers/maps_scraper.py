import time
import urllib.parse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager

import config


def create_driver(headless=True):
    """Create a lightweight Chrome WebDriver tuned for low-RAM 32-bit Windows."""
    options = Options()
    if headless:
        options.add_argument("--headless=new")

    # Low-RAM & stability flags
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-notifications")
    options.add_argument("--window-size=1280,800")
    options.add_argument("--lang=en-US")
    options.add_argument("--log-level=3")

    # Disable images to cut RAM and bandwidth usage
    prefs = {"profile.managed_default_content_settings.images": 2}
    options.add_experimental_option("prefs", prefs)

    try:
        # Try Selenium's built-in driver manager first
        driver = webdriver.Chrome(options=options)
    except Exception:
        # Fallback to webdriver-manager
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)

    driver.set_page_load_timeout(config.PAGE_LOAD_TIMEOUT)
    return driver


def safe_text(driver, css_selector):
    """Return stripped text for a CSS selector, or empty string if missing."""
    try:
        el = driver.find_element(By.CSS_SELECTOR, css_selector)
        return el.text.strip()
    except NoSuchElementException:
        return ""


def safe_attr(driver, css_selector, attr):
    """Return an attribute value for a CSS selector, or empty string if missing."""
    try:
        el = driver.find_element(By.CSS_SELECTOR, css_selector)
        return (el.get_attribute(attr) or "").strip()
    except NoSuchElementException:
        return ""


def collect_place_urls(driver, query, max_results):
    """Search Google Maps and scroll the results feed to collect unique place URLs."""
    encoded_query = urllib.parse.quote_plus(query)
    url = f"https://www.google.com/maps/search/{encoded_query}?hl=en"
    print(f"[Maps] Searching: {query}")
    driver.get(url)

    try:
        feed = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div[role="feed"]'))
        )
    except TimeoutException:
        print("[Maps] Could not find results list. Check internet or query.")
        return []

    place_urls = []
    seen = set()
    stale_scrolls = 0

    while len(place_urls) < max_results and stale_scrolls < 5:
        links = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/maps/place/"]')
        previous_count = len(place_urls)

        for link in links:
            href = link.get_attribute("href")
            if href and href not in seen:
                seen.add(href)
                place_urls.append(href)
                if len(place_urls) >= max_results:
                    break

        if len(place_urls) >= max_results:
            break

        # Check if we hit the bottom of the list
        page_text = feed.text
        if "You've reached the end of the list" in page_text:
            break

        if len(place_urls) == previous_count:
            stale_scrolls += 1
        else:
            stale_scrolls = 0

        driver.execute_script(
            "arguments[0].scrollTop = arguments[0].scrollHeight", feed
        )
        time.sleep(config.SCROLL_PAUSE)

    print(f"[Maps] Collected {len(place_urls)} business links.")
    return place_urls


def extract_place_details(driver, place_url):
    """Open a single Google Maps business page and extract structured fields."""
    driver.get(place_url)
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "h1"))
        )
    except TimeoutException:
        return None

    time.sleep(config.ACTION_DELAY)

    name = safe_text(driver, "h1.DUwDvf") or safe_text(driver, "h1")
    category = safe_text(driver, 'button[jsaction*="category"]')
    rating = safe_text(driver, 'div.F7nice span[aria-hidden="true"]')

    address_label = safe_attr(driver, 'button[data-item-id="address"]', "aria-label")
    address = address_label.replace("Address:", "").strip()

    phone_label = safe_attr(driver, 'button[data-item-id^="phone:tel:"]', "aria-label")
    phone = phone_label.replace("Phone:", "").strip()

    website = safe_attr(driver, 'a[data-item-id="authority"]', "href")

    return {
        "name": name,
        "category": category,
        "rating": rating,
        "phone": phone,
        "email": "",
        "website": website,
        "address": address,
        "source": "Google Maps",
        "maps_url": place_url,
    }


def scrape_google_maps(niche, city, max_results=None, headless=None):
    """Run the full Google Maps scrape for a given niche and city."""
    max_results = max_results or config.MAX_RESULTS
    headless = config.HEADLESS if headless is None else headless
    query = f"{niche} in {city}"

    driver = create_driver(headless=headless)
    leads = []

    try:
        urls = collect_place_urls(driver, query, max_results)
        for index, url in enumerate(urls, start=1):
            try:
                details = extract_place_details(driver, url)
                if details and details["name"]:
                    leads.append(details)
                    print(
                        f"  [{index}/{len(urls)}] {details['name']} | "
                        f"Phone: {details['phone'] or 'N/A'} | "
                        f"Web: {details['website'] or 'N/A'}"
                    )
            except Exception as err:
                print(f"  [{index}/{len(urls)}] Skipped due to error: {err}")
    finally:
        driver.quit()

    return leads


if __name__ == "__main__":
    # Quick standalone test (5 leads only)
    sample_leads = scrape_google_maps(
        niche=config.SEARCH_NICHE,
        city=config.SEARCH_CITY,
        max_results=5,
        headless=config.HEADLESS,
    )
    print(f"\nTest complete! Total leads scraped: {len(sample_leads)}")
