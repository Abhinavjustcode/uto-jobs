import hashlib
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

STATE_FILE = "jobs_state.json"

OFFICIAL_ATS_DOMAINS = (
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "jobs.lever.co",
    "ashbyhq.com",
    "smartrecruiters.com",
    "workable.com",
)

STATE_CODE_MAP = {
    "MH": "Maharashtra", "KA": "Karnataka", "DL": "Delhi", "UP": "Uttar Pradesh",
    "TS": "Telangana", "TG": "Telangana", "TN": "Tamil Nadu", "WB": "West Bengal",
    "GJ": "Gujarat", "RJ": "Rajasthan", "HR": "Haryana", "KL": "Kerala",
    "PB": "Punjab", "MP": "Madhya Pradesh", "BR": "Bihar", "OR": "Odisha", "OD": "Odisha",
}

INDIA_CITIES = {
    "bengaluru": ("Bengaluru", "Karnataka"),
    "bangalore": ("Bengaluru", "Karnataka"),
    "hyderabad": ("Hyderabad", "Telangana"),
    "pune": ("Pune", "Maharashtra"),
    "mumbai": ("Mumbai", "Maharashtra"),
    "navi mumbai": ("Navi Mumbai", "Maharashtra"),
    "thane": ("Thane", "Maharashtra"),
    "noida": ("Noida", "Uttar Pradesh"),
    "greater noida": ("Greater Noida", "Uttar Pradesh"),
    "gurgaon": ("Gurugram", "Haryana"),
    "gurugram": ("Gurugram", "Haryana"),
    "delhi": ("Delhi NCR", "Delhi"),
    "new delhi": ("Delhi NCR", "Delhi"),
    "ncr": ("Delhi NCR", "Delhi"),
    "chennai": ("Chennai", "Tamil Nadu"),
    "kolkata": ("Kolkata", "West Bengal"),
    "lucknow": ("Lucknow", "Uttar Pradesh"),
    "kanpur": ("Kanpur", "Uttar Pradesh"),
    "jaipur": ("Jaipur", "Rajasthan"),
    "ahmedabad": ("Ahmedabad", "Gujarat"),
    "surat": ("Surat", "Gujarat"),
    "indore": ("Indore", "Madhya Pradesh"),
    "kochi": ("Kochi", "Kerala"),
    "thiruvananthapuram": ("Thiruvananthapuram", "Kerala"),
    "trivandrum": ("Thiruvananthapuram", "Kerala"),
    "coimbatore": ("Coimbatore", "Tamil Nadu"),
    "chandigarh": ("Chandigarh", "Chandigarh"),
    "mohali": ("Mohali", "Punjab"),
    "bhubaneswar": ("Bhubaneswar", "Odisha"),
}

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gh_src", "lever-source", "ashby_jid", "ref", "source"
}

def canonicalize_url(raw_url: str) -> str:
    if not raw_url:
        return ""
    parsed = urlparse(raw_url.strip())
    clean_query = [
        (k, v) for k, v in parse_qsl(parsed.query)
        if k.lower() not in TRACKING_PARAMS
    ]
    return urlunparse((
        parsed.scheme or "https",
        parsed.netloc.lower(),
        parsed.path.rstrip("/"),
        "",
        urlencode(clean_query),
        ""
    ))

def normalize_company(name: str) -> str:
    if not name:
        return "Unknown"
    cleaned = re.sub(
        r"\b(inc|llc|ltd|pvt|private|limited|gmbh|corp|technologies|technology|labs)\b\.?",
        "", name, flags=re.I
    )
    cleaned = re.sub(r"https?://|www\.|\.com|\.io|\.ai", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -|,.")
    return cleaned.title() if (cleaned.isupper() or cleaned.islower()) else cleaned

def normalize_location(raw_loc: str, raw_country: str = "") -> tuple[str, str]:
    loc = (raw_loc or "").strip()
    loc = re.sub(r"\s*//([A-Z]{2})\b", r", \1", loc)
    loc = re.sub(r"\s*,\s*,+", ", ", loc)
    loc = re.sub(r"\s+", " ", loc).strip(" ,/-")
    low = loc.lower()
    country = (raw_country or "").strip()

    for city_key, (clean_city, state_name) in INDIA_CITIES.items():
        if re.search(rf"\b{city_key}\b", low):
            return f"{clean_city}, {state_name}, India", "India"

    if re.search(r"\b(india|, in$)\b", low) or country.lower() in ("in", "india"):
        parts = [p.strip() for p in loc.split(",") if p.strip()]
        expanded = [STATE_CODE_MAP.get(p.upper(), p) for p in parts if p.upper() != "IN"]
        display = ", ".join(dict.fromkeys(expanded + ["India"])) if expanded else "India"
        return display, "India"

    if not loc or low in ("not specified", "unknown", "n/a", "null"):
        return "Unspecified", (country or "Other")

    return loc, (country or "Other")

def normalize_level_and_lang(title: str, raw_level: str = "") -> tuple[str, str]:
    t = (title or "").lower()
    is_german = bool(re.search(
        r"\b(werkstudent|werkstudium|praktikum|praktikant|m/w/d|w/m/d|d/m/w|entwickler|ingenieur|referent|teilzeit)\b",
        t
    ))
    lang = "de" if is_german else "en"

    if re.search(r"\b(intern|internship|werkstudent|werkstudium|praktikum|trainee|apprentice|co-op)\b", t):
        return "intern", lang
    if re.search(r"\b(new grad|fresher|graduate|junior|jr\.?|sde[- ]?1|entry[- ]?level|associate)\b", t):
        return "entry", lang
    if re.search(r"\b(staff|principal|distinguished|director|vp|head of|chief)\b", t):
        return "staff", lang
    if re.search(r"\b(senior|sr\.?|lead|manager|architect|sde[- ]?3)\b", t):
        return "senior", lang
    return (raw_level or "mid").lower(), lang

def normalize_category(title: str, raw_cat: str = "") -> str:
    t = (title or "").lower()
    rules = [
        ("Data & AI", r"\b(ai|ml|machine learning|deep learning|llm|nlp|computer vision|data scientist|data engineer|analytics|genai)\b"),
        ("Engineering", r"\b(engineer|developer|sde|swe|frontend|backend|full[- ]?stack|devops|sre|ios|android|platform|security|cloud|embedded|qa|sdet)\b"),
        ("Product", r"\b(product manager|apm|product owner|product lead)\b"),
        ("Design", r"\b(designer|ui/ux|ux|ui|brand design|product design)\b"),
        ("Sales & Growth", r"\b(sales|account executive|sdr|bdr|marketing|growth|partnerships|customer success)\b"),
        ("Ops & HR", r"\b(recruiter|talent|people|hr|operations|finance|legal)\b"),
    ]
    for label, pattern in rules:
        if re.search(pattern, t):
            return label
    return raw_cat if raw_cat and raw_cat != "Other" else "Engineering"

def fingerprint_job(company: str, title: str, url: str) -> str:
    norm_title = re.sub(r"\([^)]*\)", "", title.lower())
    norm_title = re.sub(r"[^a-z0-9]+", " ", norm_title).strip()
    norm_comp = re.sub(r"[^a-z0-9]+", "", company.lower())
    domain = urlparse(url).netloc.lower()
    return hashlib.sha256(f"{norm_comp}|{norm_title}|{domain}".encode()).hexdigest()[:16]


SCAM_TITLE_RX = re.compile(
    r"\b(registration fee|pay to apply|whatsapp only|earn daily|telegram group|telecaller|security guard|bodyguard|data entry work from home|part time typing)\b",
    re.I,
)

STATE_CITY_MAP = {
    "ka, india": ("Bengaluru", "bengaluru"),
    "ts, india": ("Hyderabad", "hyderabad"),
    "tg, india": ("Hyderabad", "hyderabad"),
    "hr, india": ("Gurugram / Delhi NCR", "noida"),
    "dl, india": ("Delhi NCR", "noida"),
    "up, india": ("Noida / Uttar Pradesh", "uttar pradesh"),
    "mh, india": ("Mumbai / Pune", "mumbai"),
    "tn, india": ("Chennai", "india"),
    "wb, india": ("Kolkata", "india"),
}

HUB_PATTERNS = [
    ("bengaluru", re.compile(r"\b(bengaluru|bangalore|karnataka)\b", re.I)),
    ("hyderabad", re.compile(r"\b(hyderabad|telangana|secunderabad)\b", re.I)),
    ("uttar pradesh", re.compile(r"\b(uttar pradesh|noida|lucknow|kanpur|varanasi|agra|ghaziabad|greater noida)\b", re.I)),
    ("noida", re.compile(r"\b(noida|delhi|ncr|gurugram|gurgaon|faridabad)\b", re.I)),
    ("mumbai", re.compile(r"\b(mumbai|pune|maharashtra|navi mumbai|thane)\b", re.I)),
]

def resolve_city_and_hub(location: str, country: str, tags: list) -> tuple[str, str]:
    loc_low = location.strip().lower()
    if loc_low in STATE_CITY_MAP:
        return STATE_CITY_MAP[loc_low]
    blob = f"{location} {' '.join(str(t) for t in (tags or []))}"
    for hub, rx in HUB_PATTERNS:
        if rx.search(blob):
            return location, hub
    return location, ("india" if country == "India" else "")

def clean_and_dedupe(jobs: list[dict], region: str = "india") -> list[dict]:
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()
    state = {}
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception:
            state = {}

    merged: dict[str, dict] = {}
    for j in jobs:
        title = re.sub(r"\s+", " ", (j.get("title") or "")).strip()
        url = canonicalize_url(j.get("url") or "")
        if not title or not url or not url.startswith("https://"):
            continue
        if SCAM_TITLE_RX.search(f"{title} {j.get('company') or ''}"):
            continue

        company = normalize_company(j.get("company") or "")
        location, country = normalize_location(j.get("location") or "", j.get("country") or "")
        is_remote = bool(j.get("remote")) or bool(re.search(r"\b(remote|wfh|work from home|anywhere)\b", f"{title} {location}".lower()))

        # Strict India-only enforcement when region == "india"
        if region == "india" and country != "India":
            continue
        if region == "india-remote" and not (country == "India" or (is_remote and country in ("Worldwide", "Global", "Other"))):
            continue

        level, lang = normalize_level_and_lang(title, j.get("level") or "")
        category = normalize_category(title, j.get("category") or "")
        fp = fingerprint_job(company, title, url)

        host = urlparse(url).netloc.lower()
        direct_ats = any(host == d or host.endswith("." + d) for d in OFFICIAL_ATS_DOMAINS)

        prev = state.get(fp, {})
        first_seen = prev.get("first_seen") or j.get("posted") or now_iso
        try:
            first_dt = datetime.fromisoformat(first_seen.replace("Z", "+00:00"))
        except ValueError:
            first_dt = now_dt
        age_days = (now_dt - first_dt).total_seconds() / 86400.0

        sources = sorted(set(prev.get("sources", []) + [j.get("source", "ATS")]))
        tags = list(dict.fromkeys((j.get("tags") or []) + (["Direct ATS"] if direct_ats else []) + (["21d+ Open"] if age_days > 21 else [])))

        if age_days > 7.0:
            continue
        clean_loc, norm_hub = resolve_city_and_hub(location, country, tags)
        record = {
            "id": fp,
            "title": title,
            "company": company,
            "location": clean_loc,
            "norm_city": clean_loc,
            "norm_hub": norm_hub,
            "country": country,
            "remote": is_remote,
            "level": level,
            "category": category,
            "source": sources[0],
            "sources": sources,
            "url": url,
            "posted": first_dt.isoformat(),
            "direct_ats": direct_ats,
            "lang": lang,
            "tags": tags,
        }

        if fp in merged:
            ex = merged[fp]
            ex["sources"] = sorted(set(ex["sources"] + record["sources"]))
            if record["direct_ats"]:
                ex["url"] = record["url"]
                ex["direct_ats"] = True
            if ex["location"] == "Unspecified" and record["location"] != "Unspecified":
                ex["location"] = record["location"]
                ex["country"] = record["country"]
        else:
            merged[fp] = record

        state[fp] = {"first_seen": record["posted"], "last_seen": now_iso, "sources": record["sources"]}

    pruned = {}
    for k, v in state.items():
        try:
            if (now_dt - datetime.fromisoformat(v["last_seen"].replace("Z", "+00:00"))).days <= 45:
                pruned[k] = v
        except Exception:
            pass
    tmp_state = f"{STATE_FILE}.tmp"
    with open(tmp_state, "w", encoding="utf-8") as f:
        json.dump(pruned, f)
    os.replace(tmp_state, STATE_FILE)

    return sorted(merged.values(), key=lambda x: x["posted"], reverse=True)

def enrich_experience_tags(jobs):
    import re
    for j in jobs:
        title = (j.get("title") or "").lower()
        tags = list(j.get("tags") or [])
        if re.search(r"\b(intern|internship|trainee|apprentice|graduate|grad|2025|2026|fresher|entry[- ]level|associate)\b", title):
            if "Fresher / Intern" not in tags:
                tags.append("Fresher / Intern")
        elif re.search(r"\b(staff|principal|director|head|vp|distinguished)\b", title):
            if "Staff / Leadership" not in tags:
                tags.append("Staff / Leadership")
        elif re.search(r"\b(senior|sr\.?|lead|iii|3)\b", title):
            if "Senior" not in tags:
                tags.append("Senior")
        else:
            if "Mid-Level" not in tags:
                tags.append("Mid-Level")
        j["tags"] = tags
    return jobs
