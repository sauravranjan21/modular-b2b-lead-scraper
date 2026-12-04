import argparse

import config
from scrapers.maps_scraper import scrape_google_maps
from scrapers.website_scraper import enrich_leads_with_emails
from utils.cleaner import clean_and_deduplicate_leads
from utils.exporter import export_leads


def parse_args():
    parser = argparse.ArgumentParser(
        description="Modular Google Maps & Website Lead Scraper"
    )
    parser.add_argument(
        "--niche",
        default=config.SEARCH_NICHE,
        help="Target business type (e.g., 'dentists', 'real estate agents')",
    )
    parser.add_argument(
        "--city",
        default=config.SEARCH_CITY,
        help="Target city or location (e.g., 'Noida', 'Austin TX')",
    )
    parser.add_argument(
        "--max",
        type=int,
        default=config.MAX_RESULTS,
        help="Maximum number of leads to collect",
    )
    parser.add_argument(
        "--show-browser",
        action="store_true",
        help="Run Chrome visibly instead of headless mode",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    headless = not args.show_browser if args.show_browser else config.HEADLESS

    print("=" * 55)
    print(f"Lead Scraper | Niche: {args.niche} | City: {args.city} | Max: {args.max}")
    print("=" * 55)

    # 1. Scrape Google Maps
    raw_leads = scrape_google_maps(
        niche=args.niche,
        city=args.city,
        max_results=args.max,
        headless=headless,
    )

    if not raw_leads:
        print("\nNo leads found. Try a broader niche or city name.")
        return

    # 2. Enrich leads by scanning business websites for emails
    enriched_leads = enrich_leads_with_emails(raw_leads)

    # 3. Clean & deduplicate
    clean_leads = clean_and_deduplicate_leads(enriched_leads)

    # 4. Export to CSV & Excel
    csv_path, xlsx_path = export_leads(clean_leads, args.niche, args.city)

    # 5. Summary
    with_phone = sum(1 for lead in clean_leads if lead["phone"])
    with_email = sum(1 for lead in clean_leads if lead["email"])
    with_website = sum(1 for lead in clean_leads if lead["website"])

    print("\n" + "=" * 55)
    print("SCRAPE COMPLETE")
    print(f"  Total Clean Leads : {len(clean_leads)}")
    print(f"  With Phone        : {with_phone}")
    print(f"  With Email        : {with_email}")
    print(f"  With Website      : {with_website}")
    print(f"  CSV Saved To      : {csv_path}")
    print(f"  Excel Saved To    : {xlsx_path}")
    print("=" * 55)


if __name__ == "__main__":
    main()
