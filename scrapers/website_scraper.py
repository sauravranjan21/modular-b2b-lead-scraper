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
SOCIAL_KEYS = ("instagram", "linkedin", "facebook", "whatsapp")

SOCIAL_IGNORE_PARTS = (
    "/sharer",
    "/share.php",
    "/share?",
    "/dialog/",
    "/plugins/",
    "/intent/",
    "/sharing/",
    "facebook.com/tr",
    "instagram.com/p/",
    "instagram.com/reel/",
    "instagram.com/explore/",
)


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


def classify_social_url(raw_url):
    """Return (platform, clean_url) if raw_url is a valid business social link."""
    if not raw_url:
        return None, ""

    url = raw_url.strip()
    if url.startswith("//"):
        url = "https:" + url
    if not url.startswith(("http://", "https://")):
        return None, ""

    lower = url.lower()
    if any(bad in lower for bad in SOCIAL_IGNORE_PARTS):
        return None, ""

    parsed = urllib.parse.urlparse(url)
    domain = parsed.netloc.lower().replace("www.", "")
    path = parsed.path.strip("/")

    # WhatsApp links (keep query string for api.whatsapp.com/send?phone=...)
    if domain == "wa.me" or domain.endswith("whatsapp.com"):
        if domain == "wa.me" and not path:
            return None, ""
        clean = url.split("#")[0].strip()
        return "whatsapp", clean

    # Strip tracking query params for IG, LinkedIn, and Facebook
    clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")

    if domain.endswith("instagram.com"):
        if not path or path.lower() in ("accounts", "about", "developer"):
            return None, ""
        return "instagram", clean

    if domain.endswith("linkedin.com"):
        if not path or not (path.startswith("company/") or path.startswith("in/")):
            return None, ""
        return "linkedin", clean

    if domain.endswith("facebook.com") or domain == "fb.com":
        if not path or path.lower() in ("home.php", "login.php", "privacy", "policies"):
            return None, ""
        return "facebook", clean

    return None, ""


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


def extract_emails_from_html(html, soup=None):
    """Extract clean, unique email addresses from mailto links and page text."""
    if not html:
        return set()

    soup = soup or BeautifulSoup(html, "html.parser")
    found = set()

    for tag in soup.select('a[href^="mailto:"]'):
        href = tag.get("href", "")
        raw = href.replace("mailto:", "").split("?")[0].strip()
        if is_valid_email(raw):
            found.add(raw.lower())

    for match in EMAIL_REGEX.findall(soup.get_text(" ")):
        if is_valid_email(match):
            found.add(match.lower())

    for match in EMAIL_REGEX.findall(html):
        if is_valid_email(match):
            found.add(match.lower())

    return found


def extract_socials_from_soup(soup, base_url):
    """Extract Instagram, LinkedIn, Facebook, and WhatsApp links from a parsed page."""
    socials = {key: "" for key in SOCIAL_KEYS}
    if not soup:
        return socials

    for tag in soup.find_all("a", href=True):
        href = tag["href"].strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        full_url = urllib.parse.urljoin(base_url, href)
        platform, clean_url = classify_social_url(full_url)
        if platform and not socials[platform]:
            socials[platform] = clean_url

    return socials


def find_contact_pages(soup, base_url):
    """Find up to 2 internal Contact/About links on the same domain."""
    if not soup:
        return []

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


def scrape_website_contacts(url, session=None):
    """Scrape emails and social links from a business homepage and Contact/About pages."""
    socials = {key: "" for key in SOCIAL_KEYS}

    # If the business listed a social profile as its website, capture it directly
    direct_platform, direct_url = classify_social_url(url)
    if direct_platform:
        socials[direct_platform] = direct_url
        return [], socials

    if is_skippable_url(url):
        return [], socials

    own_session = session is None
    if own_session:
        session = requests.Session()
        session.headers.update(config.HEADERS)

    emails = set()
    try:
        homepage_html = fetch_html(session, url)
        if not homepage_html:
            return [], socials

        soup = BeautifulSoup(homepage_html, "html.parser")
        emails.update(extract_emails_from_html(homepage_html, soup=soup))
        page_socials = extract_socials_from_soup(soup, url)
        for key, val in page_socials.items():
            if val and not socials[key]:
                socials[key] = val

        # Check Contact/About pages if email is still missing
        if not emails:
            for sub_url in find_contact_pages(soup, url):
                sub_html = fetch_html(session, sub_url)
                if not sub_html:
                    continue
                sub_soup = BeautifulSoup(sub_html, "html.parser")
                emails.update(extract_emails_from_html(sub_html, soup=sub_soup))
                sub_socials = extract_socials_from_soup(sub_soup, sub_url)
                for key, val in sub_socials.items():
                    if val and not socials[key]:
                        socials[key] = val
                if emails:
                    break
    finally:
        if own_session:
            session.close()

    return sorted(emails), socials


def enrich_leads(leads):
    """Enrich each lead with website emails and social media links."""
    print(f"\n[Website] Scanning websites for emails & social links ({len(leads)} leads)...")
    session = requests.Session()
    session.headers.update(config.HEADERS)

    try:
        for index, lead in enumerate(leads, start=1):
            for key in SOCIAL_KEYS:
                lead.setdefault(key, "")

            existing_emails = [
                e.strip().lower()
                for e in (lead.get("email") or "").split(",")
                if e.strip()
            ]
            website = lead.get("website", "")

            if not website:
                status = ", ".join(existing_emails) if existing_emails else "Skipped (no website)"
                print(f"  [{index}/{len(leads)}] {lead['name']} -> {status}")
                continue

            scraped_emails, found_socials = scrape_website_contacts(website, session=session)
            merged_emails = list(dict.fromkeys(existing_emails + scraped_emails))
            lead["email"] = ", ".join(merged_emails[:2])

            for key in SOCIAL_KEYS:
                if found_socials[key] and not lead[key]:
                    lead[key] = found_socials[key]

            found_social_names = [k for k in SOCIAL_KEYS if lead[k]]
            email_display = lead["email"] if lead["email"] else "No email"
            social_display = ", ".join(found_social_names) if found_social_names else "No socials"
            print(
                f"  [{index}/{len(leads)}] {lead['name']} -> "
                f"Email: {email_display} | Socials: {social_display}"
            )
    finally:
        session.close()

    return leads


# Backward-compatible alias
enrich_leads_with_emails = enrich_leads


if __name__ == "__main__":
    test_sites = [
        "https://austincosmetic.com",
        "https://www.blvddentistry.com/",
        "https://www.instagram.com/invites/contact/?i=1vhfquqj0yl25&utm_content=nae6buy",
    ]
    for site in test_sites:
        emails, socials = scrape_website_contacts(site)
        print(f"{site}\n  Emails : {emails}\n  Socials: {socials}")
