import re
import urllib.parse
import requests
import urllib3
from bs4 import BeautifulSoup

import config

# Suppress noisy warnings when retrying small-business sites with expired SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")

SKIP_DOMAINS = (
    "instagram.com",
    "facebook.com",
    "fb.com",
    "linkedin.com",
    "twitter.com",
    "x.com",
    "youtube.com",
    "wa.me",
    "whatsapp.com",
    "linktr.ee",
    "google.com",
    "goo.gl",
)

JUNK_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp",
    ".ico", ".css", ".js", ".woff", ".woff2", ".ttf", ".pdf",
)

JUNK_DOMAINS = {
    "example.com",
    "domain.com",
    "email.com",
    "yoursite.com",
    "yourdomain.com",
    "sentry.io",
    "wixpress.com",
    "sentry.wixpress.com",
    "wordpress.org",
    "w3.org",
    "schema.org",
    "godaddy.com",
    "cloudflare.com",
}

CONTACT_KEYWORDS = ("contact", "about", "reach", "connect", "enquiry", "inquiry")


def is_skippable_url(url):
    """Skip empty URLs and social media/directory profiles."""
    if not url:
        return True
    parsed = urllib.parse.urlparse(url.lower())
    domain = parsed.netloc
    return any(skip in domain for skip in SKIP_DOMAINS)


def is_valid_email(email):
    """Filter out image filenames, placeholders, and tracking addresses."""
    email = email.strip().lower().rstrip(".,;:")
    if not email or len(email) > 80 or ".." in email:
        return False
    if email.endswith(JUNK_EXTENSIONS):
        return False
    parts = email.split("@")
    if len(parts) != 2:
        return False
    domain = parts[1]
    if domain in JUNK_DOMAINS or "." not in domain:
        return False
    return True


def fetch_html(session, url):
    """Fetch a webpage's HTML safely with an SSL fallback for older business sites."""
    try:
        resp = session.get(url, timeout=config.REQUEST_TIMEOUT, allow_redirects=True)
    except requests.exceptions.SSLError:
        try:
            resp = session.get(
                url, timeout=config.REQUEST_TIMEOUT, allow_redirects=True, verify=False
            )
        except Exception:
            return ""
    except Exception:
        return ""

    content_type = resp.headers.get("Content-Type", "").lower()
    if resp.status_code != 200 or "text/html" not in content_type:
        return ""

    return resp.text


def extract_emails_from_html(html):
    """Extract clean, unique email addresses from mailto links and page text."""
    if not html:
        return set()

    soup = BeautifulSoup(html, "html.parser")
    found = set()

    # 1. Check explicit mailto: links first
    for tag in soup.select('a[href^="mailto:"]'):
        href = tag.get("href", "")
        raw = href.replace("mailto:", "").split("?")[0].strip()
        if is_valid_email(raw):
            found.add(raw.lower())

    # 2. Scan visible page text and raw HTML
    for match in EMAIL_REGEX.findall(soup.get_text(" ")):
        if is_valid_email(match):
            found.add(match.lower())

    for match in EMAIL_REGEX.findall(html):
        if is_valid_email(match):
            found.add(match.lower())

    return found


def find_contact_pages(html, base_url):
    """Find up to 2 internal Contact/About links on the same domain."""
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    base_domain = urllib.parse.urlparse(base_url).netloc.lower()
    contact_urls = []
    seen = {base_url.rstrip("/")}

    for tag in soup.find_all("a", href=True):
        href = tag["href"].strip()
        link_text = tag.get_text(" ", strip=True).lower()
        combined = f"{href.lower()} {link_text}"

        if any(word in combined for word in CONTACT_KEYWORDS):
            full_url = urllib.parse.urljoin(base_url, href).split("#")[0].rstrip("/")
            parsed = urllib.parse.urlparse(full_url)
            if parsed.scheme in ("http", "https") and parsed.netloc.lower() == base_domain:
                if full_url not in seen:
                    seen.add(full_url)
                    contact_urls.append(full_url)
                    if len(contact_urls) >= 2:
                        break

    return contact_urls


def scrape_emails_from_website(url, session=None):
    """Scrape emails from a business homepage and its Contact/About pages."""
    if is_skippable_url(url):
        return []

    own_session = session is None
    if own_session:
        session = requests.Session()
        session.headers.update(config.HEADERS)

    emails = set()
    try:
        homepage_html = fetch_html(session, url)
        if not homepage_html:
            return []

        emails.update(extract_emails_from_html(homepage_html))

        # If homepage had no email, check Contact/About pages
        if not emails:
            for sub_url in find_contact_pages(homepage_html, url):
                sub_html = fetch_html(session, sub_url)
                emails.update(extract_emails_from_html(sub_html))
                if emails:
                    break
    finally:
        if own_session:
            session.close()

    return sorted(emails)


def enrich_leads_with_emails(leads):
    """Visit each lead's website and add any newly discovered emails without losing existing ones."""
    print(f"\n[Website] Scanning websites for {len(leads)} leads...")
    session = requests.Session()
    session.headers.update(config.HEADERS)

    try:
        for index, lead in enumerate(leads, start=1):
            existing = [
                e.strip().lower()
                for e in (lead.get("email") or "").split(",")
                if e.strip()
            ]
            website = lead.get("website", "")

            if is_skippable_url(website):
                status = ", ".join(existing) if existing else "Skipped (no website)"
                print(f"  [{index}/{len(leads)}] {lead['name']} -> {status}")
                continue

            scraped = scrape_emails_from_website(website, session=session)
            merged = list(dict.fromkeys(existing + scraped))
            lead["email"] = ", ".join(merged[:2])

            status = lead["email"] if lead["email"] else "No email found"
            print(f"  [{index}/{len(leads)}] {lead['name']} -> {status}")
    finally:
        session.close()

    return leads


if __name__ == "__main__":
    # Quick test using the real websites from your Maps test
    test_sites = [
        "https://executiveimplantdentalclinic.com/",
        "http://www.careredefined.in/",
        "https://www.instagram.com/invites/contact/?i=1vhfquqj0yl25&utm_content=nae6buy",
    ]
    for site in test_sites:
        found = scrape_emails_from_website(site)
        print(f"{site} => {found}")
