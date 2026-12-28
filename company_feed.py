#!/usr/bin/env python3
"""Puts the company-board openings posted in the last three days into the main feed."""
import json, re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

URL = "https://raw.githubusercontent.com/Abhinavjustcode/uto-jobs/company-data/company_jobs.json"
INDIA_RX = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|pune|chennai|mumbai|gurugram|gurgaon|noida|delhi|lucknow|kolkata|ahmedabad)\b", re.I)
CATEGORIES = [("Data & AI", r"data|analyst|analytics|machine learning|\bai\b|\bml\b|scientist"),
              ("Design", r"design|\bux\b|\bui\b"),
              ("Sales & Growth", r"sales|marketing|account|business development|growth|customer success"),
              ("Ops & HR", r"\bhr\b|human resources|recruit|talent|operations|finance|legal|payroll|admin")]


def main():
    since = str(datetime.now(timezone.utc).date() - timedelta(days=3))
    since_intern = str(datetime.now(timezone.utc).date() - timedelta(days=10))
    rows = requests.get(URL, timeout=30).json()["jobs"]
    jobs = []
    for r in rows:
        if not r.get("p") or r["p"] < (since_intern if re.search(r"\b(intern|internship|trainee|apprentice)\b", r["t"], re.I) else since):
            continue
        source = r.get("v") or "Company Careers"
        jobs.append({"title": r["t"], "company": r["c"], "location": r["l"] or "Remote", "url": r["u"],
                     "country": "India" if INDIA_RX.search(r["l"]) else "Global", "posted": r["p"] + "T00:00:00",
                     "remote": "remote" in r["l"].lower(), "source": source, "sources": [source],
                     "category": next((c for c, rx in CATEGORIES if re.search(rx, r["t"], re.I)), "Engineering")})
    print("company feed:", len(jobs))
    Path("jobs.json").write_text(json.dumps({"jobs": jobs}))


if __name__ == "__main__":
    main()
