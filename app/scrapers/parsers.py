"""HTML parsers for Mountain Project pages.

Mirrors the parsing logic from the C# MountainProjectAPI/Parsers.cs.
"""

import logging
import re
from html import unescape

from bs4 import BeautifulSoup, Tag

from app.models.database import GradeSystem, RouteType

logger = logging.getLogger(__name__)

# CSS class -> GradeSystem mapping from MP's HTML
GRADE_CLASS_MAP = {
    "rateYDS": GradeSystem.yds,
    "rateFrench": GradeSystem.french,
    "rateEwbanks": GradeSystem.ewbanks,
    "rateUIAA": GradeSystem.uiaa,
    "rateSouthAfrica": GradeSystem.south_africa,
    "rateBritish": GradeSystem.british,
    "rateHueco": GradeSystem.hueco,
    "rateFont": GradeSystem.fontainebleau,
}

# Route type keywords from the "Type:" row
TYPE_KEYWORDS = {
    "BOULDER": RouteType.boulder,
    "TR": RouteType.toprope,
    "TOP ROPE": RouteType.toprope,
    "TOPROPE": RouteType.toprope,
    "SPORT": RouteType.sport,
    "TRAD": RouteType.trad,
    "AID": RouteType.aid,
    "ICE": RouteType.ice,
    "MIXED": RouteType.mixed,
    "ALPINE": RouteType.alpine,
    "SNOW": RouteType.snow,
}


def _extract_mp_id(url: str) -> str | None:
    """Extract the numeric MP ID from a URL like /route/105748391/the-nose."""
    match = re.search(r"/(route|area)/(\d+)", url)
    return match.group(2) if match else None


def _normalize_name(name: str) -> str:
    """Normalize a name for matching: lowercase, strip special chars."""
    name = unescape(name).strip()
    # Remove content in parentheses/brackets
    name = re.sub(r"[\(\[\{].*?[\)\]\}]", "", name)
    # Remove special characters except spaces and hyphens
    name = re.sub(r"[^a-zA-Z0-9\s\-]", "", name)
    return name.lower().strip()


def parse_area_page(html: str, url: str) -> dict:
    """Parse an area page and return structured data.

    Returns a dict with: name, mp_id, popularity, stats, sub_area_urls,
    route_urls, popular_route_ids, latitude, longitude.
    """
    soup = BeautifulSoup(html, "lxml")
    result = {
        "url": url,
        "mp_id": _extract_mp_id(url),
        "name": "",
        "name_for_match": "",
        "is_name_redacted": False,
        "popularity": 0,
        "boulder_count": 0,
        "toprope_count": 0,
        "sport_count": 0,
        "trad_count": 0,
        "sub_area_urls": [],
        "route_urls": [],
        "popular_route_ids": [],
        "parent_id": None,
        "latitude": None,
        "longitude": None,
    }

    # --- Name ---
    h1 = soup.select_one("h1")
    if h1:
        # Remove the hidden "Climbing" / "Rock Climbing" span before extracting text
        for hidden_span in h1.select("span.hidden-md-down"):
            hidden_span.decompose()
        name = h1.get_text(strip=True)
        # Also strip trailing "Rock Climbing" / "Climbing" if still present
        name = re.sub(r"\s*(Rock\s+)?Climbing\s*$", "", name, flags=re.IGNORECASE)
        result["name"] = unescape(name.strip())
        result["name_for_match"] = _normalize_name(name)

    # Check for redacted name
    redacted_link = soup.select_one('a[href*="/redacted"]')
    if redacted_link:
        result["is_name_redacted"] = True

    # --- GPS coordinates ---
    gps_table = soup.select_one("table.description-details")
    if gps_table:
        gps_text = gps_table.get_text()
        gps_match = re.search(r"(-?\d+\.\d+),\s*(-?\d+\.\d+)", gps_text)
        if gps_match:
            result["latitude"] = float(gps_match.group(1))
            result["longitude"] = float(gps_match.group(2))

    # --- Popularity (page views) ---
    views_el = soup.find(string=re.compile(r"Page Views", re.IGNORECASE))
    if views_el:
        parent = views_el.find_parent("tr") or views_el.parent
        if parent:
            text = parent.get_text()
            num_match = re.search(r"([\d,]+)\s*total", text, re.IGNORECASE)
            if num_match:
                result["popularity"] = int(num_match.group(1).replace(",", ""))

    # --- Statistics (route counts from inline JS) ---
    for script in soup.find_all("script"):
        script_text = script.string or ""
        for match in re.finditer(r'\["(\w+)",\s*(\d+)\]', script_text):
            type_name = match.group(1).lower()
            count = int(match.group(2))
            if "boulder" in type_name:
                result["boulder_count"] = count
            elif "toprope" in type_name or "top rope" in type_name:
                result["toprope_count"] = count
            elif "sport" in type_name:
                result["sport_count"] = count
            elif "trad" in type_name:
                result["trad_count"] = count

    # --- Breadcrumb / parent ---
    breadcrumb_div = soup.select_one("div.mb-half.small.text-warm")
    if breadcrumb_div:
        links = breadcrumb_div.select("a")
        parent_ids = []
        for link in links:
            href = link.get("href", "")
            pid = _extract_mp_id(href)
            if pid:
                parent_ids.append(pid)
        if parent_ids:
            result["parent_id"] = parent_ids[-1]

    # --- Sub-areas ---
    sidebar = soup.select_one("div.mp-sidebar")
    if sidebar:
        for link in sidebar.select("a[href*='/area/']"):
            href = link.get("href", "")
            if "/area/" in href and href not in result["sub_area_urls"]:
                if not href.startswith("http"):
                    href = f"https://www.mountainproject.com{href}"
                result["sub_area_urls"].append(href)

    # Also check the main content for left-nav area links
    left_nav = soup.select("div.lef-nav-row a[href*='/area/']")
    for link in left_nav:
        href = link.get("href", "")
        if href and href not in result["sub_area_urls"]:
            if not href.startswith("http"):
                href = f"https://www.mountainproject.com{href}"
            result["sub_area_urls"].append(href)

    # --- Routes in this area ---
    route_table = soup.select_one("table#left-nav-route-table")
    if route_table:
        for link in route_table.select("a[href*='/route/']"):
            href = link.get("href", "")
            if href:
                if not href.startswith("http"):
                    href = f"https://www.mountainproject.com{href}"
                result["route_urls"].append(href)

    # Also check the main body for route links
    route_rows = soup.select("tr.route-row a[href*='/route/']")
    for link in route_rows:
        href = link.get("href", "")
        if href and href not in result["route_urls"]:
            if not href.startswith("http"):
                href = f"https://www.mountainproject.com{href}"
            result["route_urls"].append(href)

    # --- Popular routes (classic climbs) ---
    classics_table = soup.select_one("table#classics-table")
    if classics_table:
        for link in classics_table.select("a[href*='/route/']"):
            rid = _extract_mp_id(link.get("href", ""))
            if rid:
                result["popular_route_ids"].append(rid)

    return result


def parse_route_page(html: str, url: str) -> dict:
    """Parse a route page and return structured data.

    Returns a dict with: name, mp_id, rating, grades, types,
    additional_info, height_value, height_unit, latitude, longitude.
    """
    soup = BeautifulSoup(html, "lxml")
    result = {
        "url": url,
        "mp_id": _extract_mp_id(url),
        "name": "",
        "name_for_match": "",
        "is_name_redacted": False,
        "popularity": 0,
        "rating": 0.0,
        "grades": [],  # list of (system, value)
        "types": [],   # list of RouteType
        "description": None,
        "additional_info": "",
        "height_value": None,
        "height_unit": None,
        "area_id": None,
        "latitude": None,
        "longitude": None,
    }

    # --- Name ---
    h1 = soup.select_one("h1")
    if h1:
        name = h1.get_text(strip=True)
        result["name"] = unescape(name)
        result["name_for_match"] = _normalize_name(name)

    # --- Redacted ---
    redacted_link = soup.select_one('a[href*="/redacted"]')
    if redacted_link:
        result["is_name_redacted"] = True

    # --- GPS ---
    gps_table = soup.select_one("table.description-details")
    if gps_table:
        gps_text = gps_table.get_text()
        gps_match = re.search(r"(-?\d+\.\d+),\s*(-?\d+\.\d+)", gps_text)
        if gps_match:
            result["latitude"] = float(gps_match.group(1))
            result["longitude"] = float(gps_match.group(2))

    # --- Grades ---
    # The route's grade is in: <h2 class="inline-block mr-2">
    #   <span class='rateYDS'>5.7 <a ...><span class="small">YDS</span></a></span>
    #   <span class='rateFrench'>5a <a ...>...</a></span> ...
    # We find each span.rate* inside that h2 and strip the nested <a> label.
    grade_h2 = soup.select_one("h2.inline-block.mr-2")
    if grade_h2:
        for cls_name, system in GRADE_CLASS_MAP.items():
            span = grade_h2.select_one(f"span.{cls_name}")
            if not span:
                continue
            # Clone and remove nested <a> (the "YDS" / "French" label link)
            clone = BeautifulSoup(str(span), "lxml").select_one("span")
            for a in clone.find_all("a"):
                a.decompose()
            grade_text = clone.get_text(strip=True)
            # Strip any leftover system label (YDS, French, Ewbanks, etc.)
            grade_text = re.sub(
                r"\s*(YDS|French|Ewbanks|UIAA|ZA|British|Hueco|Font(?:ainebleau)?)\s*$",
                "", grade_text, flags=re.IGNORECASE,
            ).strip()
            if grade_text:
                result["grades"].append((system, grade_text))

        # Ice/Aid/Mixed grades from plain text (not in rate* spans)
        h2_text = grade_h2.get_text(" ", strip=True)
        ice_match = re.search(r"(WI|AI)\s*\d+[\+\-]?", h2_text)
        if ice_match:
            result["grades"].append((GradeSystem.ice, ice_match.group(0).strip()))

        aid_match = re.search(r"\b(A|C)\d[\+\-]?", h2_text)
        if aid_match:
            result["grades"].append((GradeSystem.aid, aid_match.group(0).strip()))

        mixed_match = re.search(r"M\d+[\+\-]?", h2_text)
        if mixed_match:
            result["grades"].append((GradeSystem.mixed, mixed_match.group(0).strip()))

    # --- Rating (stars) ---
    # MP uses id="starsWithAvgText-{routeId}" so match with CSS starts-with
    rating_span = soup.select_one("span[id^='starsWithAvgText']")
    if rating_span:
        text = rating_span.get_text()
        avg_match = re.search(r"Avg:\s*([\d.]+)", text)
        if avg_match:
            result["rating"] = float(avg_match.group(1))

    # --- Type and additional info ---
    type_row = soup.find("td", string=re.compile(r"^Type:", re.IGNORECASE))
    if type_row:
        type_cell = type_row.find_next_sibling("td")
        if type_cell:
            type_text = type_cell.get_text(strip=True).upper()

            for keyword, route_type in TYPE_KEYWORDS.items():
                if keyword in type_text and route_type not in result["types"]:
                    result["types"].append(route_type)

            # Additional info: everything after stripping type keywords
            info = type_cell.get_text(strip=True)
            for keyword in TYPE_KEYWORDS:
                info = re.sub(re.escape(keyword), "", info, flags=re.IGNORECASE)
            info = re.sub(r"[,\s]+", " ", info).strip(" ,")
            result["additional_info"] = info

    # --- Height ---
    if result["additional_info"]:
        ft_match = re.search(r"(\d+)\s*ft", result["additional_info"], re.IGNORECASE)
        m_match = re.search(r"(\d+)\s*m\b", result["additional_info"], re.IGNORECASE)
        if ft_match:
            result["height_value"] = float(ft_match.group(1))
            result["height_unit"] = "ft"
        elif m_match:
            result["height_value"] = float(m_match.group(1))
            result["height_unit"] = "m"

    # --- Popularity ---
    views_el = soup.find(string=re.compile(r"Page Views", re.IGNORECASE))
    if views_el:
        parent = views_el.find_parent("tr") or views_el.parent
        if parent:
            text = parent.get_text()
            num_match = re.search(r"([\d,]+)\s*total", text, re.IGNORECASE)
            if num_match:
                result["popularity"] = int(num_match.group(1).replace(",", ""))

    # --- Description ---
    # MP renders route descriptions inside a Froala-editor div
    desc_div = soup.select_one("div.fr-view")
    if desc_div:
        description = desc_div.get_text(separator="\n", strip=True)
        if description:
            result["description"] = description

    # --- Parent area (breadcrumb) ---
    breadcrumb_div = soup.select_one("div.mb-half.small.text-warm")
    if breadcrumb_div:
        links = breadcrumb_div.select("a[href*='/area/']")
        if links:
            last_area = links[-1]
            result["area_id"] = _extract_mp_id(last_area.get("href", ""))

    return result


def parse_all_locations_page(html: str) -> list[str]:
    """Parse the 'All Locations' page to get top-level area URLs."""
    soup = BeautifulSoup(html, "lxml")
    urls = []
    # The main content links to state/country areas
    for link in soup.select("a[href*='/area/']"):
        href = link.get("href", "")
        if href:
            if not href.startswith("http"):
                href = f"https://www.mountainproject.com{href}"
            if href not in urls:
                urls.append(href)
    return urls


def parse_rss_feed(xml_text: str) -> list[dict]:
    """Parse an MP RSS feed to find newly added items."""
    soup = BeautifulSoup(xml_text, "lxml-xml")
    items = []
    for item in soup.find_all("item"):
        link = item.find("link")
        title = item.find("title")
        if link:
            items.append({
                "url": link.get_text(strip=True),
                "title": title.get_text(strip=True) if title else "",
            })
    return items
