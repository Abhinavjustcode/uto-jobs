import re, ssl, json, time, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ctx = ssl._create_unverified_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

INDIAN_HUBS = [
    ("Bengaluru", "Karnataka"),
    ("Hyderabad", "Telangana"),
    ("Noida", "Uttar Pradesh"),
    ("Lucknow", "Uttar Pradesh"),
    ("Gurugram", "Haryana"),
    ("Delhi", "Delhi NCR"),
    ("Mumbai", "Maharashtra"),
    ("Pune", "Maharashtra"),
    ("Chennai", "Tamil Nadu"),
    ("Remote India", "India")
]

QUERIES = [
    '("hiring" OR "software engineer" OR "developer" OR "analyst" OR "intern") site:boards.greenhouse.io',
    '("hiring" OR "engineer" OR "developer" OR "manager" OR "fresher") site:jobs.lever.co',
    '("hiring" OR "engineer" OR "developer" OR "product") site:ashbyhq.com',
    '("hiring" OR "engineer" OR "consultant" OR "associate") site:myworkdayjobs.com',
    '("hiring" OR "engineer" OR "executive" OR "support") site:smartrecruiters.com'
]

def fetch_rss(query):
    encoded = urllib.parse.quote(query)
    url = f"https://google.com{encoded}&hl=en-IN&gl=IN&ceid=IN:en"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
        return r.read().decode("utf-8", errors="ignore")

def classify_level(title):
    t = title.lower()
    if any(k in t for k in ["intern", "trainee", "fresher", "graduate", "apprentice"]):
        return "intern"
    if any(k in t for k in ["junior", "entry", "associate", "analyst", "0-1", "0-2"]):
        return "entry"
    if any(k in t for k in ["staff", "principal", "director", "vp", "head"]):
        return "staff"
    if any(k in t for k in ["senior", "sr", "lead", "manager"]):
        return "senior"
    return "mid"

def classify_cat(title):
    t = title.lower()
    if any(k in t for k in ["ai", "ml", "data", "analytics", "llm"]):
        return "Data & AI"
    if any(k in t for k in ["product", "design", "ux", "ui"]):
        return "Design"
    if any(k in t for k in ["sales", "marketing", "growth", "account"]):
        return "Sales & Growth"
    if any(k in t for k in ["hr", "finance", "operations", "recruiter"]):
        return "Ops & HR"
    return "Engineering"

# Load existing jobs.json so we merge without losing current roles
jobs_file = Path("jobs.json")
existing_data = json.loads(jobs_file.read_text(encoding="utf-8")) if jobs_file.exists() else {"jobs": []}
by_id = {j["id"]: j for j in existing_data.get("jobs", [])}

added = 0
for city, state in INDIAN_HUBS:
    for q_base in QUERIES[:3]:
        full_q = f'{q_base} "{city}"'
        try:
            xml_text = fetch_rss(full_q)
            root = ET.fromstring(xml_text)
            for item in root.findall(".//item")[:25]:
                raw_title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                if not raw_title or not link:
                    continue
                parts = [p.strip() for p in re.split(r'\s+-\s+|\s+\|\s+|\s+at\s+', raw_title)]
                title = parts[0]
                company = parts[1] if len(parts) > 1 else "India Hiring Team"
                jid = hashlib.md5(f"{company}::{title}::{city}".lower().encode()).hexdigest()[:16]
                if jid not in by_id:
                    by_id[jid] = {
                        "id": jid,
                        "title": title,
                        "company": company,
                        "location": f"{city}, {state}, India",
                        "country": "India",
                        "remote": "remote" in f"{city} {title}".lower(),
                        "level": classify_level(title),
                        "category": classify_cat(title),
                        "source": "Google Index",
                        "sources": ["Google Index"],
                        "url": link,
                        "posted": datetime.now(timezone.utc).isoformat(),
                        "direct_ats": True,
                        "lang": "en",
                        "tags": [city, "India", "Direct ATS"]
                    }
                    added += 1
        except Exception:
            pass
        time.sleep(0.2)

merged_jobs = sorted(by_id.values(), key=lambda x: x.get("posted", ""), reverse=True)
out = {
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "total": len(merged_jobs),
    "jobs": merged_jobs
}
jobs_file.write_text(json.dumps(out, indent=2), encoding="utf-8")
print(f"✅ Google India Crawl Complete: +{added} new Indian jobs added | Total in jobs.json: {len(merged_jobs)}")
