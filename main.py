import argparse

import config
from scrapers.maps_scraper import scrape_google_maps
from scrapers.directory_scraper import scrape_directory
from scrapers.website_scraper import enrich_leads_with_emails
from utils.cleaner import clean_and_deduplicate_leads
from utils.exporter import export_leads


def parse_args():
    parser = argparse.ArgumentParser(
        description="Modular Lead Scraper (Google Maps + Business Directory + Website Emails)"
    )
    parser.add_argument(
        "--source",
        choices=["maps", "directory", "both"],
        default="maps",
        help="Lead source to scrape: maps, directory, or both (default: maps)",
    )
    parser.add_argument(
        "--niche",
        default=config.SEARCH_NICHE,
        help="Target business type (e.g., 'dentists', 'plumbers')",
    )
    parser.add_argument(
        "--city",
        default=config.SEARCH_CITY,
        help="Target city or location (e.g., 'Noida', 'Austin, TX', 'London, UK')",
    )
    parser.add_argument(
        "--max",
        type=int,
        default=config.MAX_RESULTS,
        help="Maximum number of leads to collect per source",
    )
    parser.add_argument(
        "--show-browser",
        action="store_true",
        help="Run Chrome visibly instead of headless mode (Google Maps only)",
    )
    return parser.parse_args()


def run_pipeline(niche, city, max_results, source="maps", headless=True):
    """Run the full scrape -> enrich -> clean -> export pipeline."""
    print("=" * 60)
    print(
        f"Lead Scraper | Source: {source} | Niche: {niche} | "
        f"City: {city} | Max: {max_results}"
    )
    print("=" * 60)

    raw_leads = []

    if source in ("maps", "both"):
        maps_leads = scrape_google_maps(
            niche=niche,
            city=city,
            max_results=max_results,
            headless=headless,
        )
        raw_leads.extend(maps_leads)

    if source in ("directory", "both"):
        dir_leads = scrape_directory(
            niche=niche,
            city=city,
            max_results=max_results,
        )
        raw_leads.extend(dir_leads)

    if not raw_leads:
        print("\nNo leads found. Try a broader niche or city name.")
        return

    # Enrich leads by scanning business websites for additional emails
    enriched_leads = enrich_leads_with_emails(raw_leads)

    # Clean & deduplicate across all sources
    clean_leads = clean_and_deduplicate_leads(enriched_leads)

    # Export to CSV & Excel
    csv_path, xlsx_path = export_leads(clean_leads, f"{source}_{niche}", city)

    # Summary
    with_phone = sum(1 for lead in clean_leads if lead["phone"])
    with_email = sum(1 for lead in clean_leads if lead["email"])
    with_website = sum(1 for lead in clean_leads if lead["website"])

    print("\n" + "=" * 60)
    print("SCRAPE COMPLETE")
    print(f"  Total Clean Leads : {len(clean_leads)}")
    print(f"  With Phone        : {with_phone}")
    print(f"  With Email        : {with_email}")
    print(f"  With Website      : {with_website}")
    print(f"  CSV Saved To      : {csv_path}")
    print(f"  Excel Saved To    : {xlsx_path}")
    print("=" * 60)


def main():
    args = parse_args()
    headless = not args.show_browser if args.show_browser else config.HEADLESS
    run_pipeline(
        niche=args.niche,
        city=args.city,
        max_results=args.max,
        source=args.source,
        headless=headless,
    )


if __name__ == "__main__":
    main()
