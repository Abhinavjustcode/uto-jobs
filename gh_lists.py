#!/usr/bin/env python3
"""Recent India and remote openings from MIT-licensed GitHub lists, credited on each card.

- SuryaHarikrishnan/2027-internship-tracker (which credits vanshb03 and SimplifyJobs)
- dreamworkhq/AI-ML-Jobs
Writes jobs.json, once an hour.
"""
import json, re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

UA = {"User-Agent": "UTOJobs/1.0 (+https://github.com/Abhinavjustcode/uto-jobs)"}
RAW = "https://raw.githubusercontent.com/"
INDIA_RX = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|pune|chennai|mumbai|gurugram|gurgaon|noida|delhi|lucknow)\b", re.I)


def keep(location, remote):
    """India, or remote with no other country named."""
    return bool(INDIA_RX.search(location)) or location.strip().lower() in ("remote", "worldwide", "anywhere") or (remote and not location.strip())


def job(source, title, company, location, url, when, level=""):
    out = {"title": title.strip(), "company": company.strip(), "location": location or "Remote",
           "country": "India" if INDIA_RX.search(location) else "Global", "url": url,
           "posted": when.strftime("%Y-%m-%dT%H:%M:%SZ"), "remote": "remote" in location.lower(),
           "category": "Engineering", "source": source, "sources": [source], "tags": ["GitHub list"]}
    if level:
        out["level"] = level
    return out


def main():
    # Internships stay 10 days, other jobs 3 days (same windows as run_pipeline.py).
    since_intern = datetime.now(timezone.utc) - timedelta(days=10)
    since = datetime.now(timezone.utc) - timedelta(days=3)
    jobs = []
    try:
        rows = requests.get(RAW + "SuryaHarikrishnan/2027-internship-tracker/master/data/listings.json", headers=UA, timeout=40).json()
        for r in rows:
            when = datetime.fromtimestamp(r.get("date_posted") or 0, timezone.utc)
            place = ", ".join(r.get("locations") or [])
            if r.get("active") and r.get("is_visible", True) and when >= since_intern and keep(place, False) and str(r.get("url", "")).startswith("http"):
                jobs.append(job("vanshb03 list", r.get("title", ""), r.get("company_name", ""), place, r["url"], when, "intern"))
    except Exception as exc:
        print("internship list:", type(exc).__name__)
    print("internships:", len(jobs))
    try:
        rows = requests.get(RAW + "dreamworkhq/AI-ML-Jobs/main/data/listings.json", headers=UA, timeout=20).json()["listings"]
        for r in rows:
            when = datetime.fromisoformat(r["postedAt"].replace("Z", "+00:00"))
            place = r.get("location") or ""
            if when >= since and keep(place, r.get("remoteType") == "remote"):
                jobs.append(job("Dreamwork", r.get("title", ""), r.get("company", ""), place, r["url"], when))
    except Exception as exc:
        print("dreamwork list:", type(exc).__name__)
    print("total:", len(jobs))
    Path("jobs.json").write_text(json.dumps({"jobs": [j for j in jobs if j["title"] and j["company"]]}))


if __name__ == "__main__":
    if datetime.now(timezone.utc).minute < 8:
        main()
