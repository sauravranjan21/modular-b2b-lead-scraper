# Modular B2B Lead Scraper

A lightweight, modular Python lead generation tool that collects business leads from **Google Maps** and the **OpenStreetMap Business Directory**, enriches them with **emails and social media links** from business websites, removes duplicates, and exports outreach-ready **CSV** and formatted **Excel (`.xlsx`)** sheets.

Built with pure-Python and 32-bit safe dependencies so it runs smoothly even on low-RAM Windows machines.

## Features

- **Multi-Source Scraping:** Pull business listings from Google Maps (Selenium), OpenStreetMap Overpass/Nominatim Directory (fast, zero-browser API), or both combined.
- **Website Contact Enrichment:** Automatically scans business homepages and internal Contact/About pages for email addresses and social profiles (Instagram, LinkedIn, Facebook, WhatsApp).
- **Smart Cleaning & Deduplication:** Normalizes phone numbers, prioritizes domain-matching business emails over generic ones, and removes duplicate entries across sources.
- **Batch Mode:** Scrape multiple niches and cities in a single run from a plain text file (`batch_targets.txt`) into one master sheet.
- **Interactive Menu + CLI:** Run `python main.py` for a guided menu, or pass CLI flags for automated workflows.
- **Formatted Output:** Exports UTF-8 `.csv` and styled `.xlsx` workbooks with frozen headers and auto-fitted columns.

## Project Structure

```text
lead_scraper/
├── scrapers/
│   ├── __init__.py
│   ├── maps_scraper.py        # Google Maps scraper (Selenium, low-RAM flags)
│   ├── directory_scraper.py   # OpenStreetMap Overpass + Nominatim fallback
│   └── website_scraper.py     # Email & social link extractor (Requests + BS4)
├── utils/
│   ├── __init__.py
│   ├── cleaner.py             # Field normalization, email sorting & deduplication
│   └── exporter.py            # CSV and styled Excel (.xlsx) exporter
├── output/                    # Generated lead sheets (git-ignored)
├── batch_targets.txt          # Multi-target batch input file
├── config.py                  # Default search, timeout, and browser settings
├── main.py                    # Interactive menu & CLI pipeline entry point
└── requirements.txt
```

## Setup

1. **Clone the repository**
   ```powershell
   git clone [https://github.com/](https://github.com/)<your-username>/<your-repo-name>.git
   cd <your-repo-name>
   ```

2. **Create and activate a virtual environment**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```
   *(Google Maps mode requires Google Chrome installed on your machine. Directory mode runs purely over HTTP with no browser required.)*

## Usage

### 1. Interactive Menu (Recommended for Quick Runs)
Run with no arguments to launch the guided menu:
```powershell
python main.py
```

### 2. Command-Line Mode (Single Search)
```powershell
# Scrape Google Maps
python main.py --source maps --niche "dentists" --city "Noida" --max 20

# Scrape OpenStreetMap Directory (fast, great for US/UK/Global)
python main.py --source directory --niche "dentists" --city "Austin, TX" --max 25

# Combine both sources and deduplicate automatically
python main.py --source both --niche "plumbers" --city "London, UK" --max 15

# Watch Chrome visibly while scraping Google Maps
python main.py --source maps --niche "real estate" --city "Noida" --max 10 --show-browser
```

### 3. Batch Mode (Multiple Niches & Cities)
Edit `batch_targets.txt` using one target per line (`niche | city | max_results`):
```text
dentists | Austin, TX | 10
dentists | London, UK | 10
plumbers | Chicago, IL | 15
```
Run the batch:
```powershell
python main.py --source directory --batch batch_targets.txt
```

## Exported Columns

| Column | Description |
| :--- | :--- |
| Business Name | Cleaned business name |
| Category | Primary business category |
| Rating | Star rating (when available from Google Maps) |
| Phone | Cleaned contact phone number |
| Email | Up to 2 deduplicated emails (domain-matching prioritized) |
| Website | Official business website URL |
| Instagram / LinkedIn / Facebook / WhatsApp | Extracted business social profiles |
| Address | Street/locality address |
| Source | Data source (`Google Maps` or `OpenStreetMap Directory`) |
| Profile URL | Direct link to the Google Maps or OpenStreetMap listing |

## Configuration

Default search terms, headless mode, timeouts, and polite delays can be adjusted in `config.py`.

## Disclaimer

This tool is built for legitimate B2B research and lead enrichment using publicly listed business contact information. Always respect website terms of service, rate limits, and applicable local outreach regulations.
