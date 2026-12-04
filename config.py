import os

# Search Settings
SEARCH_NICHE = "dentists"
SEARCH_CITY = "Noida"
MAX_RESULTS = 20

# Browser & Low-RAM Settings
HEADLESS = True          # Set to False if you want to watch Chrome work
PAGE_LOAD_TIMEOUT = 25   # Seconds before timing out a slow page
SCROLL_PAUSE = 2.0       # Seconds to wait after each scroll
ACTION_DELAY = 1.5       # Polite delay between visiting business pages

# Website Email Scraper Settings
REQUEST_TIMEOUT = 10
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

# Output Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)
