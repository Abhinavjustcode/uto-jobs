#!/usr/bin/env python3
"""UTO Jobs SEO generator — Google Jobs-ready static pages.

Generates, from jobs.json:
  * one page per job (jobs/<slug>-<hash>.html) with complete, valid
    JobPosting JSON-LD (this is what Google Jobs indexes — listing pages
    full of JobPosting markup are not eligible, single-job pages are),
  * programmatic landing pages (role x city/state, internships x city,
    mass hiring, remote, company) only above a job-count threshold,
  * sitemap index (sitemap.xml) + child sitemaps (<=50k URLs each),
  * robots.txt pointing at the sitemap index (no manual submission).

Rules baked in:
  * baseSalary is emitted ONLY when the listing carries real salary data.
    Approximate/estimated salary never goes into schema.
  * directApply is false: applying happens on the company site.
  * Expired jobs (validThrough in the past) get no page and no sitemap
    entry; stale generated pages are removed on every run, so a job that
    disappears from jobs.json disappears from the site on the next run.
  * Canonical domain comes from UTO_SITE_URL (default: the live site).

Usage:
  python3 generate_seo_pages.py                 # full build into repo root
  python3 generate_seo_pages.py --root /tmp/seo-sample --max-job-pages 25
"""
import argparse
import datetime
import hashlib
import html
import json
import os
import re
from collections import defaultdict
from pathlib import Path

SITE = os.environ.get("UTO_SITE_URL", "https://uto-jobs.pages.dev").rstrip("/")
NOW = datetime.datetime.now(datetime.timezone.utc)
TODAY = NOW.date().isoformat()
MAX_AGE_DAYS = 60          # jobs older than this are treated as expired
VALID_DAYS = 30            # validThrough = datePosted + 30 days
LANDING_MIN = 8            # no thin landing pages below this many jobs
COMPANY_MIN = 5

INDIA_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
    "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim",
    "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
    "West Bengal", "Delhi", "Jammu and Kashmir", "Ladakh", "Puducherry",
    "Chandigarh", "Andaman and Nicobar Islands",
]
STATE_SET = {s.lower(): s for s in INDIA_STATES}
COUNTRY_CODES = {
    "india": "IN", "united states": "US", "usa": "US", "united kingdom": "GB",
    "uk": "GB", "canada": "CA", "australia": "AU", "germany": "DE",
    "france": "FR", "netherlands": "NL", "singapore": "SG", "uae": "AE",
    "united arab emirates": "AE", "ireland": "IE", "spain": "ES",
    "portugal": "PT", "poland": "PL", "brazil": "BR", "mexico": "MX",
    "japan": "JP", "south korea": "KR", "israel": "IL", "switzerland": "CH",
    "sweden": "SE", "belgium": "BE", "italy": "IT", "greece": "GR",
    "myanmar": "MM", "philippines": "PH", "indonesia": "ID", "vietnam": "VN",
    "malaysia": "MY", "thailand": "TH", "south africa": "ZA", "nigeria": "NG",
    "kenya": "KE", "egypt": "EG", "turkey": "TR", "argentina": "AR",
    "colombia": "CO", "chile": "CL", "peru": "PE", "romania": "RO",
    "ukraine": "UA", "estonia": "EE", "lithuania": "LT", "latvia": "LV",
    "finland": "FI", "denmark": "DK", "norway": "NO", "austria": "AT",
    "czech republic": "CZ", "hungary": "HU", "bulgaria": "BG", "croatia": "HR",
    "serbia": "RS", "new zealand": "NZ", "hong kong": "HK", "taiwan": "TW",
    "china": "CN", "pakistan": "PK", "bangladesh": "BD", "sri lanka": "LK",
    "nepal": "NP", "qatar": "QA", "saudi arabia": "SA", "kuwait": "KW",
    "oman": "OM", "bahrain": "BH",
}

SKILL_WORDS = [
    "SQL", "Python", "Java", "JavaScript", "TypeScript", "React", "Angular",
    "Vue", "Node.js", "Django", "Flask", "FastAPI", "Spring Boot", "AWS",
    "Azure", "GCP", "Docker", "Kubernetes", "Excel", "Power BI", "Tableau",
    "SEO", "Google Ads", "Meta Ads", "Content Marketing", "Social Media",
    "Figma", "UI/UX", "Machine Learning", "Deep Learning", "NLP", "LLM",
    "Data Analysis", "Statistics", "Recruitment", "Talent Acquisition",
    "Salesforce", "HubSpot", "SAP", "Tally", "Accounting", "Financial Modeling",
    "Business Development", "Operations", "Supply Chain", "C++", "C#", ".NET",
    "Go", "Rust", "PHP", "Laravel", "WordPress", "Flutter", "React Native",
    "Android", "iOS", "Kotlin", "Swift", "MongoDB", "PostgreSQL", "MySQL",
    "Redis", "Kafka", "Spark", "Hadoop", "Airflow", "dbt", "Snowflake",
    "Git", "Linux", "Agile", "Scrum", "Product Management", "Market Research",
]

ROLES = [
    ("Software Engineer", ["software engineer", "sde", "software developer"]),
    ("Frontend Developer", ["frontend", "front-end", "front end", "ui developer"]),
    ("React Developer", ["react", "next.js", "nextjs"]),
    ("Backend Developer", ["backend", "back-end", "back end"]),
    ("Full Stack Developer", ["full stack", "full-stack", "fullstack", "mern"]),
    ("Python Developer", ["python"]),
    ("Java Developer", ["java"]),
    ("Data Analyst", ["data analyst", "business analyst", "analytics analyst", "mis analyst"]),
    ("Data Scientist", ["data scientist", "data science"]),
    ("AI ML Engineer", ["machine learning", "ai engineer", "ml engineer", "deep learning", "genai", "llm"]),
    ("DevOps Engineer", ["devops", "sre", "site reliability", "cloud engineer", "kubernetes"]),
    ("Product Manager", ["product manager", "associate product", "product owner", "apm"]),
    ("Digital Marketing", ["digital marketing", "seo", "performance marketing", "growth marketer", "social media", "content marketing", "marketing executive", "marketing manager"]),
    ("HR Executive", ["human resources", "hr executive", "hr manager", "hr generalist", "recruiter", "talent acquisition"]),
    ("MBA Jobs", ["mba", "management trainee"]),
    ("Business Development", ["business development", "bdm", "sales executive", "inside sales"]),
    ("UI UX Designer", ["ui/ux", "ux designer", "ui designer", "product designer", "graphic designer"]),
    ("Mobile App Developer", ["android", "ios developer", "flutter", "react native", "mobile developer"]),
    ("QA Engineer", ["qa engineer", "sdet", "quality assurance", "automation test", "test engineer"]),
    ("SQL Developer", ["sql developer", "database developer", "database engineer", "pl/sql"]),
]

CITIES = [
    ("Bengaluru", ["bengaluru", "bangalore"]),
    ("Hyderabad", ["hyderabad"]),
    ("Delhi NCR", ["delhi", "noida", "gurgaon", "gurugram", "ghaziabad", "faridabad"]),
    ("Mumbai", ["mumbai", "navi mumbai", "thane"]),
    ("Pune", ["pune"]),
    ("Chennai", ["chennai"]),
    ("Kolkata", ["kolkata"]),
    ("Ahmedabad", ["ahmedabad", "gandhinagar"]),
    ("Jaipur", ["jaipur"]),
    ("Lucknow", ["lucknow"]),
    ("Indore", ["indore"]),
    ("Kochi", ["kochi", "cochin", "ernakulam"]),
    ("Coimbatore", ["coimbatore"]),
    ("Chandigarh", ["chandigarh", "mohali"]),
    ("Bhubaneswar", ["bhubaneswar"]),
    ("Thiruvananthapuram", ["thiruvananthapuram", "trivandrum"]),
]

# Internal list only — public label is simply "Mass Hiring".
MASS_HIRING = {
    "tcs", "tata consultancy services", "infosys", "wipro", "hcltech", "hcl",
    "tech mahindra", "cognizant", "accenture", "capgemini", "ltimindtree",
    "mphasis", "coforge", "nagarro", "mindtree", "dxc technology",
    "genpact", "concentrix", "teleperformance", " Sutherland".strip().lower(),
    "firstsource", "wns", "exl", "hcl technologies", "persistent systems",
    "zensar", "hexaware", "cyient", "birlasoft", "mastek", "sonata software",
    "kpit", "tata elxsi", "l&t infotech", "virtusa", "globant", "epam",
}


def slugify(text, max_len=70):
    s = re.sub(r"[^a-z0-9]+", "-", html.unescape(text or "").lower()).strip("-")
    return s[:max_len].strip("-")


def parse_dt(value):
    if not value:
        return None
    try:
        dt = datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt
    except (ValueError, TypeError):
        return None


def job_hash(job):
    raw = job.get("id") or job.get("url") or f"{job.get('title')}|{job.get('company')}"
    return hashlib.sha1(str(raw).encode("utf-8", "ignore")).hexdigest()[:10]


def is_remote(job):
    loc = (job.get("location") or "").lower()
    return bool(job.get("remote")) or "remote" in loc or "work from home" in loc


def employment_type(job):
    blob = f"{job.get('title','')} {job.get('level','')} {' '.join(job.get('tags') or [])}".lower()
    if re.search(r"\b(intern|internship|trainee|apprentice)\b", blob) or job.get("level") == "intern":
        return "INTERN"
    if "part-time" in blob or "part time" in blob:
        return "PART_TIME"
    if "contract" in blob or "contractor" in blob or "freelance" in blob:
        return "CONTRACTOR"
    if "temporary" in blob:
        return "TEMPORARY"
    return "FULL_TIME"


def extract_skills(job):
    blob = f"{job.get('title','')} {job.get('category','')} {' '.join(job.get('tags') or [])}"
    found = []
    for skill in SKILL_WORDS:
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(skill) + r"(?![A-Za-z0-9])", blob, re.I):
            found.append(skill)
    return found[:8]


def parse_location(job):
    """Return (locality, region, country_name, country_code)."""
    loc = (job.get("location") or "").strip()
    country = (job.get("country") or "").strip()
    parts = [p.strip() for p in loc.split(",") if p.strip()]
    locality = region = ""
    country_name = ""
    for part in parts:
        low = part.lower()
        if low in STATE_SET:
            region = STATE_SET[low]
        elif low in COUNTRY_CODES:
            country_name = part
        elif not locality and low not in ("remote", "india", "global", "worldwide"):
            locality = re.sub(r"\s+Division$", "", part)
    if country.lower() == "india" or "india" in loc.lower():
        country_name = "India"
    elif not country_name and country.lower() in COUNTRY_CODES:
        country_name = country
    code = COUNTRY_CODES.get(country_name.lower(), "")
    if country_name == "India" and locality.lower() in STATE_SET:
        region, locality = STATE_SET[locality.lower()], ""
    return locality, region, country_name, code


def real_salary(job):
    """baseSalary only from real listing data — never estimates."""
    sal = job.get("salary") or job.get("baseSalary") or job.get("compensation")
    lo = job.get("salary_min") or job.get("salaryMin")
    hi = job.get("salary_max") or job.get("salaryMax")
    currency = job.get("salary_currency") or job.get("currency") or "INR"
    unit = (job.get("salary_unit") or "YEAR").upper()
    if unit not in ("HOUR", "DAY", "WEEK", "MONTH", "YEAR"):
        unit = "YEAR"
    try:
        if lo or hi:
            value = {"@type": "QuantitativeValue", "unitText": unit}
            if lo:
                value["minValue"] = float(lo)
            if hi:
                value["maxValue"] = float(hi)
            return {"@type": "MonetaryAmount", "currency": currency, "value": value}
        if isinstance(sal, (int, float)) and sal > 0:
            return {"@type": "MonetaryAmount", "currency": currency,
                    "value": {"@type": "QuantitativeValue", "value": float(sal), "unitText": unit}}
    except (TypeError, ValueError):
        return None
    return None


def description_text(job, skills, mode_label):
    title = (job.get("title") or "Open role").strip()
    company = (job.get("company") or "The hiring company").strip()
    loc = (job.get("location") or "").strip() or "India"
    level = (job.get("level") or "").strip()
    kind = {"INTERN": "internship", "PART_TIME": "part-time role",
            "CONTRACTOR": "contract role", "TEMPORARY": "temporary role"}.get(
                employment_type(job), "full-time role")
    lines = [
        f"{company} is hiring for the role of {title} ({kind}, {mode_label}) based in {loc}.",
    ]
    if level:
        lines.append(f"This opening is listed at {level} level.")
    if skills:
        lines.append("Skills and tools mentioned for this role include " + ", ".join(skills) + ".")
    tags = [t for t in (job.get("tags") or []) if t and len(t) < 40][:6]
    if tags:
        lines.append("Related areas: " + ", ".join(tags) + ".")
    lines.append(
        "This opening was found on the company's own careers channel and is listed on "
        "UTO Jobs with the newest openings first. Use the Apply button to read the full "
        "job description and submit your application directly on the company site. "
        "Apply early — fresh openings fill fast."
    )
    return " ".join(lines)


def job_posting_schema(job, page_url, posted_dt, valid_dt):
    title = (job.get("title") or "Open role").strip()
    company = (job.get("company") or "Hiring Company").strip()
    skills = extract_skills(job)
    remote = is_remote(job)
    locality, region, country_name, code = parse_location(job)
    mode_label = "remote" if remote else "on-site/hybrid as listed"
    org = {"@type": "Organization", "name": company}
    if job.get("company_url"):
        org["sameAs"] = job["company_url"]
    schema = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": title,
        "description": description_text(job, skills, mode_label),
        "datePosted": posted_dt.date().isoformat(),
        "validThrough": valid_dt.date().isoformat(),
        "employmentType": employment_type(job),
        "hiringOrganization": org,
        "identifier": {"@type": "PropertyValue", "name": company, "value": job_hash(job)},
        "directApply": False,
        "url": page_url,
    }
    if skills:
        schema["skills"] = ", ".join(skills)
    salary = real_salary(job)
    if salary:
        schema["baseSalary"] = salary
    if remote:
        schema["jobLocationType"] = "TELECOMMUTE"
        # Google requires applicantLocationRequirements for remote jobs.
        # Only claim a country we actually have evidence for.
        if code:
            schema["applicantLocationRequirements"] = {"@type": "Country", "name": country_name}
        elif (job.get("country") or "").lower() == "india":
            schema["applicantLocationRequirements"] = {"@type": "Country", "name": "India"}
    if locality or region or code:
        address = {"@type": "PostalAddress"}
        if locality:
            address["addressLocality"] = locality
        if region:
            address["addressRegion"] = region
        if code:
            address["addressCountry"] = code
        schema["jobLocation"] = {"@type": "Place", "address": address}
    return schema


PAGE_CSS = """
body{background:#131314;color:#e3e3e3;font-family:system-ui,-apple-system,sans-serif;max-width:900px;margin:0 auto;padding:1.75rem 1rem 3rem;line-height:1.55}
a{color:#8ab4f8;text-decoration:none}.nav{display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap;padding-bottom:1rem;border-bottom:1px solid #282a2c;margin-bottom:1.5rem}
.card{background:#1e1f20;border:1px solid #333537;border-radius:14px;padding:1rem 1.25rem;margin-bottom:.8rem;display:flex;justify-content:space-between;align-items:center;gap:1rem}
.card h3{margin:0 0 .3rem;font-size:1.02rem}.card p{margin:0;color:#9aa0a6;font-size:.85rem}
.apply{background:#a8c7fa;color:#062e6f;padding:.55rem 1.2rem;border-radius:999px;font-weight:700;font-size:.9rem;white-space:nowrap;display:inline-block}
.chip{display:inline-block;background:#1e1f20;border:1px solid #333537;color:#e3e3e3;padding:.35rem .75rem;border-radius:999px;font-size:.8rem;margin:.25rem}
.meta{color:#9aa0a6}.mesh{margin-top:2.5rem;padding-top:1.5rem;border-top:1px solid #282a2c}
""".strip()


def esc(s):
    return html.escape(str(s or ""), quote=True)


def render_job_page(job, slug, posted_dt, valid_dt, related):
    page_url = f"{SITE}/jobs/{slug}.html"
    schema = job_posting_schema(job, page_url, posted_dt, valid_dt)
    breadcrumb = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "UTO Jobs", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Jobs", "item": f"{SITE}/jobs/index.html"},
            {"@type": "ListItem", "position": 3, "name": job.get("title", "Job"), "item": page_url},
        ],
    }
    title = esc(job.get("title"))
    company = esc(job.get("company"))
    loc = esc(job.get("location") or "India")
    desc = esc(schema["description"])
    meta_desc = esc(f"{job.get('title')} at {job.get('company')} — {job.get('location')}. "
                    f"Fresh opening on UTO Jobs, apply directly on the company site.")[:300]
    rel_html = "".join(f'<a class="chip" href="{SITE}/jobs/{s}.html">{esc(t)}</a>' for t, s in related)
    skills_html = ""
    if schema.get("skills"):
        skills_html = "<p><strong>Skills:</strong> " + esc(schema["skills"]) + "</p>"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} at {company} — {loc} | UTO Jobs</title>
<meta name="description" content="{meta_desc}">
<link rel="canonical" href="{page_url}">
<meta property="og:site_name" content="UTO Jobs">
<meta property="og:type" content="website">
<meta property="og:title" content="{title} at {company} — UTO Jobs">
<meta property="og:description" content="{meta_desc}">
<meta property="og:url" content="{page_url}">
<meta name="twitter:card" content="summary">
<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>
<script type="application/ld+json">{json.dumps(breadcrumb, ensure_ascii=False)}</script>
<style>{PAGE_CSS}</style>
</head>
<body>
<nav class="nav"><a href="{SITE}/"><strong>UTO Jobs</strong> ← Latest jobs</a><a href="{SITE}/jobs/index.html">All job hubs</a></nav>
<main>
<h1>{title}</h1>
<p class="meta"><strong>{company}</strong> · {loc} · Posted {posted_dt.date().isoformat()} · Apply by {valid_dt.date().isoformat()}</p>
<p>{desc}</p>
{skills_html}
<p><a class="apply" href="{esc(job.get('url'))}" target="_blank" rel="noopener noreferrer">Apply on company site ↗</a></p>
</main>
<section class="mesh"><h2>Related job hubs</h2>{rel_html}</section>
</body>
</html>
"""


def render_landing(title, slug, items, job_slugs, related, intro):
    page_url = f"{SITE}/jobs/{slug}.html"
    top = items[:40]
    item_list = {
        "@context": "https://schema.org", "@type": "ItemList", "name": title,
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1,
             "url": f"{SITE}/jobs/{job_slugs[id(j)]}.html" if id(j) in job_slugs else j.get("url"),
             "name": j.get("title", "Job")}
            for i, j in enumerate(top[:20])
        ],
    }
    breadcrumb = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "UTO Jobs", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Job Hubs", "item": f"{SITE}/jobs/index.html"},
            {"@type": "ListItem", "position": 3, "name": title, "item": page_url},
        ],
    }
    cards = []
    for j in top:
        href = f"{SITE}/jobs/{job_slugs[id(j)]}.html" if id(j) in job_slugs else esc(j.get("url"))
        cards.append(
            f'<article class="card"><div><h3><a href="{href}">{esc(j.get("title"))}</a></h3>'
            f'<p><strong>{esc(j.get("company"))}</strong> · {esc(j.get("location"))}</p></div>'
            f'<a class="apply" href="{esc(j.get("url"))}" target="_blank" rel="noopener noreferrer">Apply ↗</a></article>'
        )
    rel_html = "".join(f'<a class="chip" href="{SITE}/jobs/{s}.html">{esc(t)} ({n})</a>' for t, s, n in related)
    meta_desc = esc(f"{len(items)} fresh {title} on UTO Jobs — newest first, direct company apply links, updated through the day.")[:300]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)} ({len(items)} openings) — UTO Jobs</title>
<meta name="description" content="{meta_desc}">
<link rel="canonical" href="{page_url}">
<meta property="og:site_name" content="UTO Jobs">
<meta property="og:title" content="{esc(title)} — UTO Jobs">
<meta property="og:description" content="{meta_desc}">
<meta property="og:url" content="{page_url}">
<meta name="twitter:card" content="summary">
<script type="application/ld+json">{json.dumps(item_list, ensure_ascii=False)}</script>
<script type="application/ld+json">{json.dumps(breadcrumb, ensure_ascii=False)}</script>
<style>{PAGE_CSS}</style>
</head>
<body>
<nav class="nav"><a href="{SITE}/"><strong>UTO Jobs</strong> ← Latest jobs</a><a href="{SITE}/jobs/index.html">All job hubs</a></nav>
<h1>{esc(title)}</h1>
<p class="meta">{esc(intro)} Showing {len(top)} of {len(items)} openings · Updated {TODAY}</p>
{''.join(cards)}
<section class="mesh"><h2>Related job hubs</h2>{rel_html}</section>
</body>
</html>
"""


def write_sitemaps(root, page_urls, job_urls):
    """Sitemap index + children (50k URL cap each). Returns child names."""
    def urlset(urls):
        rows = "\n".join(
            f"  <url><loc>{esc(u)}</loc><lastmod>{TODAY}</lastmod></url>" for u in urls)
        return ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                f"{rows}\n</urlset>\n")

    children = []
    (root / "sitemap-pages.xml").write_text(urlset(page_urls), encoding="utf-8")
    children.append("sitemap-pages.xml")
    for i in range(0, max(len(job_urls), 1), 50000):
        name = f"sitemap-jobs-{i // 50000 + 1}.xml"
        (root / name).write_text(urlset(job_urls[i:i + 50000]), encoding="utf-8")
        children.append(name)
    # Remove stale child sitemaps from earlier runs.
    for old in root.glob("sitemap-*.xml"):
        if old.name not in children:
            old.unlink()
    index_rows = "\n".join(
        f"  <sitemap><loc>{SITE}/{name}</loc><lastmod>{TODAY}</lastmod></sitemap>"
        for name in children)
    (root / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{index_rows}\n</sitemapindex>\n", encoding="utf-8")
    return children


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".", help="site root to write into")
    ap.add_argument("--jobs-file", default="jobs.json")
    ap.add_argument("--max-job-pages", type=int,
                    default=int(os.environ.get("UTO_MAX_JOB_PAGES", "4000")))
    ap.add_argument("--max-landing", type=int, default=0, help="0 = no cap")
    args = ap.parse_args()
    root = Path(args.root)
    out = root / "jobs"
    out.mkdir(parents=True, exist_ok=True)

    raw = json.loads(Path(args.jobs_file).read_text(encoding="utf-8"))
    jobs = raw if isinstance(raw, list) else raw.get("jobs", [])

    # Filter expired + dedupe, newest first.
    live, seen = [], set()
    for j in jobs:
        if not j.get("title") or not j.get("company") or not j.get("url"):
            continue
        posted = parse_dt(j.get("posted")) or parse_dt(j.get("first_seen")) or parse_dt(j.get("discovered_at"))
        if posted is None:
            posted = NOW
        valid = posted + datetime.timedelta(days=VALID_DAYS)
        if valid <= NOW or (NOW - posted).days > MAX_AGE_DAYS:
            continue  # expired: no page, no sitemap entry
        h = job_hash(j)
        if h in seen:
            continue
        seen.add(h)
        j["_posted_dt"], j["_valid_dt"], j["_hash"] = posted, valid, h
        live.append(j)
    live.sort(key=lambda j: j["_posted_dt"], reverse=True)

    # Individual job pages: India + internships + freshest first.
    def priority(j):
        india = 0 if (j.get("country") or "").lower() == "india" else 1
        intern = 0 if employment_type(j) == "INTERN" else 1
        return (india, intern, -j["_posted_dt"].timestamp())

    page_jobs = sorted(live, key=priority)[:args.max_job_pages]
    job_slugs = {}
    for j in page_jobs:
        slug = f"{slugify(j.get('title'))}-at-{slugify(j.get('company'), 30)}-{j['_hash']}"
        job_slugs[id(j)] = slug

    # Landing buckets (threshold-gated, no thin pages).
    buckets = defaultdict(list)
    intros = {}
    for j in live:
        title_blob = f"{j.get('title','')} {j.get('category','')} {j.get('level','')}".lower()
        loc_blob = f"{j.get('location','')} {j.get('country','')}".lower()
        roles = [r for r, kws in ROLES if any(k in title_blob for k in kws)]
        cities = [c for c, kws in CITIES if any(k in loc_blob for k in kws)]
        states = [s for s in INDIA_STATES if s.lower() in loc_blob]
        intern = employment_type(j) == "INTERN"
        for r in roles:
            buckets[f"{r} Jobs in India"].append(j) if (j.get("country") or "").lower() == "india" else None
            for c in cities:
                buckets[f"{r} Jobs in {c}"].append(j)
            for s in states[:1]:
                buckets[f"{r} Jobs in {s}"].append(j)
        if intern:
            buckets["Internships in India"].append(j)
            for c in cities:
                buckets[f"Internships in {c}"].append(j)
            for r in roles[:2]:
                buckets[f"{r} Internships"].append(j)
        if re.search(r"\b(fresher|entry[- ]level|graduate|junior)\b", title_blob) or j.get("level") == "entry":
            buckets["Fresher Jobs in India"].append(j)
        if is_remote(j):
            buckets["Remote Jobs"].append(j)
            if (j.get("country") or "").lower() == "india":
                buckets["Remote Jobs in India"].append(j)
        if (j.get("company") or "").strip().lower() in MASS_HIRING:
            buckets["Mass Hiring Jobs"].append(j)
        comp = (j.get("company") or "").strip()
        if len(comp) > 2:
            buckets[f"{comp} Careers"].append(j)

    landing = []
    for title, items in buckets.items():
        minimum = COMPANY_MIN if title.endswith(" Careers") else LANDING_MIN
        if len(items) >= minimum:
            landing.append((title, slugify(title), sorted(items, key=lambda j: j["_posted_dt"], reverse=True)))
    landing.sort(key=lambda x: -len(x[2]))
    if args.max_landing:
        landing = landing[:args.max_landing]
    landing_by_slug = {s: (t, items) for t, s, items in landing}
    top_related = [(t, s, len(items)) for t, s, items in landing[:18]]

    # Clean previously generated pages so expired jobs vanish.
    for old in out.glob("*.html"):
        old.unlink()

    # Write landing pages.
    page_urls = [f"{SITE}/", f"{SITE}/jobs/index.html", f"{SITE}/companies.html"]
    for title, slug, items in landing:
        related = [r for r in top_related if r[1] != slug][:12]
        intro = f"Fresh {title.lower()}, newest first, with direct company apply links."
        (out / f"{slug}.html").write_text(
            render_landing(title, slug, items, job_slugs, related, intro), encoding="utf-8")
        page_urls.append(f"{SITE}/jobs/{slug}.html")

    # Directory hub.
    links = "\n".join(
        f'<li><a href="{SITE}/jobs/{s}.html">{esc(t)}</a> <span class="meta">({len(items)})</span></li>'
        for t, s, items in landing)
    (out / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>All Job Hubs — Roles, Cities, Internships ({len(landing)}) | UTO Jobs</title>
<meta name="description" content="Browse {len(landing)} UTO Jobs hubs by role, Indian city and state, internships, remote work and hiring companies. Newest openings first.">
<link rel="canonical" href="{SITE}/jobs/index.html"><style>{PAGE_CSS}ul{{columns:2;line-height:1.9}}</style></head>
<body><nav class="nav"><a href="{SITE}/"><strong>UTO Jobs</strong> ← Latest jobs</a></nav>
<h1>UTO Jobs Directory — {len(landing)} job hubs</h1>
<p class="meta">Updated {TODAY} · {len(live):,} live openings</p><ul>{links}</ul></body></html>
""", encoding="utf-8")

    # Write individual job pages.
    job_urls = []
    related_for_job = [(t, s) for t, s, _ in top_related[:8]]
    for j in page_jobs:
        slug = job_slugs[id(j)]
        (out / f"{slug}.html").write_text(
            render_job_page(j, slug, j["_posted_dt"], j["_valid_dt"], related_for_job),
            encoding="utf-8")
        job_urls.append(f"{SITE}/jobs/{slug}.html")

    children = write_sitemaps(root, page_urls, job_urls)
    (root / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")

    print(f"SEO built: {len(page_jobs)} job pages, {len(landing)} landing pages, "
          f"sitemaps {children}, {len(live)} live jobs of {len(jobs)} total")


if __name__ == "__main__":
    main()
