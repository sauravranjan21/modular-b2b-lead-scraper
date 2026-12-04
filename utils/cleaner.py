import re
import urllib.parse


def normalize_whitespace(text):
    """Collapse extra spaces and newlines into a single space."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def clean_phone(phone):
    """Keep digits, spaces, dashes, and leading '+' only."""
    if not phone:
        return ""
    cleaned = re.sub(r"[^\d+\-\s()]", "", str(phone))
    return normalize_whitespace(cleaned)


def phone_digits(phone):
    """Return only digits for reliable duplicate detection."""
    return re.sub(r"\D", "", phone or "")


def prioritize_emails(email_str, website):
    """Deduplicate emails and place domain-matching business emails first."""
    if not email_str:
        return ""

    raw_list = [e.strip().lower() for e in str(email_str).split(",") if e.strip()]
    unique = list(dict.fromkeys(raw_list))
    if not unique or not website:
        return ", ".join(unique)

    domain = urllib.parse.urlparse(website.lower()).netloc.replace("www.", "")
    if not domain:
        return ", ".join(unique)

    unique.sort(key=lambda e: 0 if domain in e.split("@")[-1] else 1)
    return ", ".join(unique[:2])


def clean_and_deduplicate_leads(leads):
    """Clean all fields and remove duplicate businesses."""
    cleaned_leads = []
    seen_keys = set()

    for lead in leads:
        name = normalize_whitespace(lead.get("name", ""))
        if not name:
            continue

        phone = clean_phone(lead.get("phone", ""))
        website = normalize_whitespace(lead.get("website", ""))
        email = prioritize_emails(lead.get("email", ""), website)
        instagram = normalize_whitespace(lead.get("instagram", ""))
        linkedin = normalize_whitespace(lead.get("linkedin", ""))
        facebook = normalize_whitespace(lead.get("facebook", ""))
        whatsapp = normalize_whitespace(lead.get("whatsapp", ""))
        address = normalize_whitespace(lead.get("address", ""))
        category = normalize_whitespace(lead.get("category", ""))
        rating = normalize_whitespace(lead.get("rating", ""))
        source = normalize_whitespace(lead.get("source", "Google Maps"))
        maps_url = normalize_whitespace(lead.get("maps_url", ""))

        digits = phone_digits(phone)
        dedup_key = (name.lower(), digits) if digits else (name.lower(), address.lower())

        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)

        cleaned_leads.append(
            {
                "name": name,
                "category": category,
                "rating": rating,
                "phone": phone,
                "email": email,
                "website": website,
                "instagram": instagram,
                "linkedin": linkedin,
                "facebook": facebook,
                "whatsapp": whatsapp,
                "address": address,
                "source": source,
                "maps_url": maps_url,
            }
        )

    return cleaned_leads
