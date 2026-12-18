import json, time, hashlib
from datetime import datetime, timezone
from pathlib import Path
from jobspy import scrape_jobs

SEARCHES = [
    ("software engineer", "Bengaluru"),
    ("developer", "Hyderabad"),
    ("software developer", "Noida"),
    ("executive developer analyst", "Lucknow"),
    ("software engineer", "Gurugram"),
    ("developer", "Delhi"),
    ("software engineer", "Mumbai"),
    ("developer", "Pune"),
    ("software engineer", "Chennai"),
    ("fresher intern", "India"),
    ("data analyst", "India"),
    ("remote", "India")
]

def map_level(title):
    t = title.lower()
    if any(k in t for k in ["intern", "internship", "trainee", "apprentice"]):
        return "intern"
    if any(k in t for k in ["fresher", "junior", "jr", "entry", "graduate", "associate", "0-1", "0-2"]):
        return "entry"
    if any(k in t for k in ["1-2", "2 yrs", "sde-2", "sde ii"]):
        return "1-2yrs"
    if any(k in t for k in ["staff", "principal", "director", "vp", "head"]):
        return "staff"
    if any(k in t for k in ["senior", "sr", "lead", "manager"]):
        return "senior"
    return "mid"

def map_cat(title):
    t = title.lower()
    if any(k in t for k in ["ai", "ml", "machine learning", "data", "analyst", "analytics"]):
        return "Data & AI"
    if any(k in t for k in ["design", "ux", "ui", "product"]):
        return "Design"
    if any(k in t for k in ["sales", "marketing", "growth", "bdm"]):
        return "Sales & Growth"
    if any(k in t for k in ["hr", "finance", "operations", "recruiter"]):
        return "Ops & HR"
    return "Engineering"

jobs_file = Path("jobs.json")
existing = json.loads(jobs_file.read_text(encoding="utf-8")) if jobs_file.exists() else {"jobs": []}
by_id = {j["id"]: j for j in existing.get("jobs", []) if "news.google" not in (j.get("url") or "")}

added = 0
for term, loc in SEARCHES:
    print(f"Fetching Indeed + Naukri India: '{term}' in {loc}...")
    try:
        df = scrape_jobs(
            site_name=["indeed", "naukri"],
            search_term=term,
            location=loc,
            results_wanted=30,
            hours_old=168,
            country_indeed="India",
            verbose=0
        )
        for _, row in df.iterrows():
            title = str(row.get("title") or "").strip()
            comp = str(row.get("company") or "").strip()
            url = str(row.get("job_url_direct") or row.get("job_url") or "").strip()
            raw_loc = str(row.get("location") or f"{loc}, India").strip()
            site = str(row.get("site") or "Indeed").capitalize()
            if not title or title == "nan" or not url or url == "nan":
                continue
            if not comp or comp == "nan":
                comp = "Hiring Company"
            if "india" not in raw_loc.lower():
                raw_loc = f"{raw_loc}, India"
            jid = hashlib.md5(f"{comp}::{title}::{raw_loc}".lower().encode()).hexdigest()[:16]
            if jid not in by_id:
                is_rem = bool(row.get("is_remote")) or ("remote" in f"{title} {raw_loc}".lower())
                by_id[jid] = {
                    "id": jid,
                    "title": title,
                    "company": comp,
                    "location": raw_loc,
                    "country": "India",
                    "remote": is_rem,
                    "level": map_level(title),
                    "category": map_cat(title),
                    "source": site,
                    "sources": [site],
                    "url": url,
                    "posted": datetime.now(timezone.utc).isoformat(),
                    "direct_ats": bool(row.get("job_url_direct")),
                    "lang": "en",
                    "tags": [loc, "India", site]
                }
                added += 1
    except Exception as e:
        print(f"Skipped [{loc}]: {e}")
    time.sleep(2)

merged = sorted(by_id.values(), key=lambda x: x.get("posted", ""), reverse=True)
jobs_file.write_text(json.dumps({
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "total": len(merged),
    "jobs": merged
}, indent=2), encoding="utf-8")
print(f"\n✅ ZERO-PROXY INDIA SYNC DONE: +{added} real Indian jobs added | Total live jobs: {len(merged)}")
