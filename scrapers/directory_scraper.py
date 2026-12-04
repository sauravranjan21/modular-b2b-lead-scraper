import math
import re
import time
import requests

import config

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_ENDPOINTS = (
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)

# OpenStreetMap requires a clear non-browser User-Agent
OSM_HEADERS = {
    "User-Agent": "DataLeadLabScraper/1.0 (https://github.com)",
    "Accept": "application/json",
}

# Maps common outreach niches to standard OpenStreetMap tag pairs
NICHE_TAG_MAP = {
    "dentist": [("amenity", "dentist")],
    "doctor": [("amenity", "doctors"), ("amenity", "clinic")],
    "clinic": [("amenity", "clinic"), ("amenity", "doctors")],
    "hospital": [("amenity", "hospital")],
    "pharmacy": [("amenity", "pharmacy")],
    "plumber": [("craft", "plumber")],
    "electrician": [("craft", "electrician")],
    "hvac": [("craft", "hvac")],
    "roofer": [("craft", "roofer")],
    "carpenter": [("craft", "carpenter")],
    "lawyer": [("office", "lawyer")],
    "attorney": [("office", "lawyer")],
    "accountant": [("office", "accountant")],
    "real estate": [("office", "estate_agent")],
    "realtor": [("office", "estate_agent")],
    "insurance": [("office", "insurance")],
    "it": [("office", "it")],
    "software": [("office", "it")],
    "restaurant": [("amenity", "restaurant")],
    "cafe": [("amenity", "cafe")],
    "coffee": [("amenity", "cafe")],
    "bakery": [("shop", "bakery")],
    "gym": [("leisure", "fitness_centre")],
    "fitness": [("leisure", "fitness_centre")],
    "salon": [("shop", "hairdresser"), ("shop", "beauty")],
    "barber": [("shop", "hairdresser")],
    "hotel": [("tourism", "hotel")],
    "school": [("amenity", "school")],
    "car repair": [("shop", "car_repair")],
    "mechanic": [("shop", "car_repair")],
}


def geocode_city(city):
    """Resolve a city string (e.g., 'Austin, TX') into (lat, lon, display_name)."""
    params = {"q": city, "format": "json", "limit": 1}
    try:
        resp = requests.get(
            NOMINATIM_URL, params=params, headers=OSM_HEADERS, timeout=15
        )
        resp.raise_for_status()
        data = resp.json()
        if not data:
            return None
        return (
            float(data[0]["lat"]),
            float(data[0]["lon"]),
            data[0].get("display_name", city),
        )
    except Exception as err:
        print(f"[Directory] Could not geocode '{city}': {err}")
        return None


def resolve_osm_tags(niche):
    """Find matching OSM (key, value) tags for a niche, or return empty list for text fallback."""
    cleaned = niche.strip().lower()
    singular = cleaned[:-1] if cleaned.endswith("s") and len(cleaned) > 3 else cleaned

    if cleaned in NICHE_TAG_MAP:
        return NICHE_TAG_MAP[cleaned]
    if singular in NICHE_TAG_MAP:
        return NICHE_TAG_MAP[singular]

    for keyword, tag_pairs in NICHE_TAG_MAP.items():
        if keyword in cleaned:
            return tag_pairs

    return []


def build_bbox(lat, lon, radius_km=12.0):
    """Build a fast (south,west,north,east) bounding box around a coordinate."""
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.2))
    return f"{lat - dlat:.4f},{lon - dlon:.4f},{lat + dlat:.4f},{lon + dlon:.4f}"


def build_overpass_query(niche, lat, lon, radius_km=12.0):
    """Build a fast Overpass QL query using a bounding box on nodes and ways."""
    bbox = build_bbox(lat, lon, radius_km=radius_km)
    tag_pairs = resolve_osm_tags(niche)
    filters = []

    if tag_pairs:
        for key, value in tag_pairs:
            filters.append(f'  node["{key}"="{value}"]({bbox});')
            filters.append(f'  way["{key}"="{value}"]({bbox});')
    else:
        safe_term = re.sub(r"[^a-zA-Z0-9\s]", "", niche).strip()
        if not safe_term:
            return ""
        filters.append(f'  node["name"~"{safe_term}",i]({bbox});')
        filters.append(f'  way["name"~"{safe_term}",i]({bbox});')

    filter_block = "\n".join(filters)
    return f"""[out:json][timeout:15];
(
{filter_block}
);
out center 150;
"""


def query_overpass(query):
    """Send query to public Overpass mirrors with fast automatic failover."""
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            resp = requests.post(
                endpoint,
                data={"data": query},
                headers=OSM_HEADERS,
                timeout=18,
            )
            if resp.status_code == 200:
                try:
                    data = resp.json()
                    elements = data.get("elements", [])
                    if elements:
                        return elements
                except ValueError:
                    print(f"[Directory] Non-JSON response from {endpoint}, trying next...")
            else:
                print(
                    f"[Directory] Mirror returned HTTP {resp.status_code}, trying next..."
                )
        except Exception as err:
            print(f"[Directory] Mirror failed ({err}), trying next...")
        time.sleep(1)

    return []


def normalize_website(url):
    """Ensure extracted website URLs start with http:// or https://."""
    if not url:
        return ""
    url = url.split(";")[0].strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def build_address(tags):
    """Assemble a readable street address from OSM addr:* tags."""
    street_line = " ".join(
        part
        for part in (tags.get("addr:housenumber", ""), tags.get("addr:street", ""))
        if part
    ).strip()
    parts = [
        street_line,
        tags.get("addr:city", ""),
        tags.get("addr:state", ""),
        tags.get("addr:postcode", ""),
    ]
    return ", ".join(p.strip() for p in parts if p and p.strip())


def parse_osm_elements(elements, max_results):
    """Convert raw OSM elements into our standard lead format, prioritizing contact-rich leads."""
    parsed = []
    seen = set()

    for el in elements:
        tags = el.get("tags", {})
        name = (tags.get("name") or "").strip()
        if not name:
            continue

        phone = (
            (tags.get("phone") or tags.get("contact:phone") or "").split(";")[0].strip()
        )
        website = normalize_website(
            tags.get("website") or tags.get("contact:website") or ""
        )
        email = (
            (tags.get("email") or tags.get("contact:email") or "")
            .split(";")[0]
            .strip()
            .lower()
        )
        address = build_address(tags)

        category = (
            tags.get("amenity")
            or tags.get("craft")
            or tags.get("office")
            or tags.get("shop")
            or tags.get("leisure")
            or tags.get("tourism")
            or ""
        ).replace("_", " ").title()

        el_type = el.get("type", "node")
        el_id = el.get("id", "")
        osm_url = f"https://www.openstreetmap.org/{el_type}/{el_id}" if el_id else ""

        dedup_key = (name.lower(), phone or address.lower())
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        parsed.append(
            {
                "name": name,
                "category": category,
                "rating": "",
                "phone": phone,
                "email": email,
                "website": website,
                "address": address,
                "source": "OpenStreetMap Directory",
                "maps_url": osm_url,
            }
        )

    parsed.sort(
        key=lambda item: (
            bool(item["website"]),
            bool(item["phone"]),
            bool(item["email"]),
        ),
        reverse=True,
    )

    return parsed[:max_results]


def nominatim_fallback_search(niche, city, max_results):
    """Fallback POI search via Nominatim when Overpass mirrors are overloaded."""
    print("[Directory] Overpass mirrors busy. Falling back to Nominatim POI search...")
    time.sleep(1.1)  # Respect Nominatim's 1 req/sec usage limit

    params = {
        "q": f"{niche} in {city}",
        "format": "jsonv2",
        "extratags": 1,
        "addressdetails": 1,
        "limit": min(max(max_results * 3, 20), 40),
    }

    try:
        resp = requests.get(
            NOMINATIM_URL, params=params, headers=OSM_HEADERS, timeout=15
        )
        resp.raise_for_status()
        items = resp.json()
    except Exception as err:
        print(f"[Directory] Nominatim fallback failed: {err}")
        return []

    parsed = []
    seen = set()

    for item in items:
        extra = item.get("extratags") or {}
        display_name = item.get("display_name") or ""
        name = (item.get("name") or display_name.split(",")[0]).strip()
        if not name:
            continue

        phone = (
            (extra.get("phone") or extra.get("contact:phone") or "")
            .split(";")[0]
            .strip()
        )
        website = normalize_website(
            extra.get("website") or extra.get("contact:website") or ""
        )
        email = (
            (extra.get("email") or extra.get("contact:email") or "")
            .split(";")[0]
            .strip()
            .lower()
        )
        category = (item.get("type") or item.get("category") or "").replace("_", " ").title()
        osm_type = item.get("osm_type", "node")
        osm_id = item.get("osm_id", "")
        osm_url = f"https://www.openstreetmap.org/{osm_type}/{osm_id}" if osm_id else ""

        dedup_key = (name.lower(), phone or display_name.lower())
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        parsed.append(
            {
                "name": name,
                "category": category,
                "rating": "",
                "phone": phone,
                "email": email,
                "website": website,
                "address": display_name,
                "source": "OpenStreetMap Directory",
                "maps_url": osm_url,
            }
        )

    parsed.sort(
        key=lambda lead: (
            bool(lead["website"]),
            bool(lead["phone"]),
            bool(lead["email"]),
        ),
        reverse=True,
    )

    return parsed[:max_results]


def scrape_directory(niche, city, max_results=None, radius_km=12.0):
    """Fetch business leads from OpenStreetMap (Overpass with Nominatim fallback)."""
    max_results = max_results or config.MAX_RESULTS
    print(f"[Directory] Resolving location: {city}")

    geo = geocode_city(city)
    if not geo:
        return []

    lat, lon, display_name = geo
    print(
        f"[Directory] Searching '{niche}' near {display_name.split(',')[0]} "
        f"({lat:.4f}, {lon:.4f})"
    )

    leads = []
    query = build_overpass_query(niche, lat, lon, radius_km=radius_km)
    if query:
        elements = query_overpass(query)
        if elements:
            leads = parse_osm_elements(elements, max_results)

    if not leads:
        leads = nominatim_fallback_search(niche, city, max_results)

    for idx, lead in enumerate(leads, start=1):
        print(
            f"  [{idx}/{len(leads)}] {lead['name']} | "
            f"Phone: {lead['phone'] or 'N/A'} | "
            f"Email: {lead['email'] or 'N/A'} | "
            f"Web: {lead['website'] or 'N/A'}"
        )

    return leads


if __name__ == "__main__":
    sample_leads = scrape_directory(
        niche="dentists",
        city="Austin, TX",
        max_results=5,
    )
    print(f"\nTest complete! Total directory leads scraped: {len(sample_leads)}")
