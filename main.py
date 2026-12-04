import argparse
import os

import config
from scrapers.maps_scraper import scrape_google_maps
from scrapers.directory_scraper import scrape_directory
from scrapers.website_scraper import enrich_leads
from utils.cleaner import clean_and_deduplicate_leads
from utils.exporter import export_leads


def parse_args():
    parser = argparse.ArgumentParser(
        description="Modular Lead Scraper (Google Maps + Directory + Emails & Socials + Batch Mode)"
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
        "--batch",
        default="",
        help="Path to a batch targets file (format per line: niche | city | max)",
    )
    parser.add_argument(
        "--show-browser",
        action="store_true",
        help="Run Chrome visibly instead of headless mode (Google Maps only)",
    )
    return parser.parse_args()


def load_batch_targets(filepath, default_max):
    """Load (niche, city, max_results) tuples from a text file."""
    if not os.path.exists(filepath):
        print(f"[Batch] File not found: {filepath}")
        return []

    targets = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line_num, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue

            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 2 or not parts[0] or not parts[1]:
                print(f"[Batch] Skipping invalid line {line_num}: {line}")
                continue

            niche = parts[0]
            city = parts[1]
            max_results = default_max
            if len(parts) >= 3 and parts[2].isdigit():
                max_results = int(parts[2])

            targets.append((niche, city, max_results))

    return targets


def collect_raw_leads(niche, city, max_results, source, headless):
    """Collect raw leads from the selected source(s) for one niche + city."""
    raw_leads = []

    if source in ("maps", "both"):
        raw_leads.extend(
            scrape_google_maps(
                niche=niche,
                city=city,
                max_results=max_results,
                headless=headless,
            )
        )

    if source in ("directory", "both"):
        raw_leads.extend(
            scrape_directory(
                niche=niche,
                city=city,
                max_results=max_results,
            )
        )

    return raw_leads


def print_summary(clean_leads, csv_path, xlsx_path):
    """Print clean outreach-ready metrics."""
    with_phone = sum(1 for lead in clean_leads if lead["phone"])
    with_email = sum(1 for lead in clean_leads if lead["email"])
    with_website = sum(1 for lead in clean_leads if lead["website"])
    with_socials = sum(
        1
        for lead in clean_leads
        if any(lead.get(k) for k in ("instagram", "linkedin", "facebook", "whatsapp"))
    )

    print("\n" + "=" * 60)
    print("SCRAPE COMPLETE")
    print(f"  Total Clean Leads : {len(clean_leads)}")
    print(f"  With Phone        : {with_phone}")
    print(f"  With Email        : {with_email}")
    print(f"  With Website      : {with_website}")
    print(f"  With Social Links : {with_socials}")
    print(f"  CSV Saved To      : {csv_path}")
    print(f"  Excel Saved To    : {xlsx_path}")
    print("=" * 60)


def run_pipeline(niche, city, max_results, source="maps", headless=True):
    """Run a single niche + city pipeline."""
    print("=" * 60)
    print(
        f"Lead Scraper | Source: {source} | Niche: {niche} | "
        f"City: {city} | Max: {max_results}"
    )
    print("=" * 60)

    raw_leads = collect_raw_leads(niche, city, max_results, source, headless)
    if not raw_leads:
        print("\nNo leads found. Try a broader niche or city name.")
        return

    enriched_leads = enrich_leads(raw_leads)
    clean_leads = clean_and_deduplicate_leads(enriched_leads)
    csv_path, xlsx_path = export_leads(clean_leads, f"{source}_{niche}", city)
    print_summary(clean_leads, csv_path, xlsx_path)


def run_batch(batch_file, default_max, source="maps", headless=True):
    """Run multiple targets from a batch file and export one master sheet."""
    targets = load_batch_targets(batch_file, default_max)
    if not targets:
        print("[Batch] No valid targets to run.")
        return

    print("=" * 60)
    print(f"BATCH MODE | Source: {source} | Targets: {len(targets)}")
    print("=" * 60)

    all_leads = []
    for idx, (niche, city, max_results) in enumerate(targets, start=1):
        print(f"\n--- Target {idx}/{len(targets)}: {niche} in {city} (max {max_results}) ---")
        raw = collect_raw_leads(niche, city, max_results, source, headless)
        if raw:
            enriched = enrich_leads(raw)
            all_leads.extend(enriched)

    if not all_leads:
        print("\n[Batch] No leads found across any targets.")
        return

    clean_leads = clean_and_deduplicate_leads(all_leads)
    csv_path, xlsx_path = export_leads(clean_leads, f"batch_{source}", f"{len(targets)}_targets")
    print_summary(clean_leads, csv_path, xlsx_path)


def main():
    args = parse_args()
    headless = not args.show_browser if args.show_browser else config.HEADLESS

    if args.batch:
        run_batch(
            batch_file=args.batch,
            default_max=args.max,
            source=args.source,
            headless=headless,
        )
    else:
        run_pipeline(
            niche=args.niche,
            city=args.city,
            max_results=args.max,
            source=args.source,
            headless=headless,
        )


if __name__ == "__main__":
    main()
