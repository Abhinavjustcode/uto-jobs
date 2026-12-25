#!/usr/bin/env python3
"""Remote-job feeds that publish salary figures (Himalayas, Jobicy, RemoteOK).

Writes only listings that state a salary; run_pipeline.py attaches it to the matching job.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; UTOJobs/1.0; +https://github.com/Abhinavjustcode/uto-jobs)"}
PERIODS = {"yearly": "yearly", "annual": "yearly", "annually": "yearly", "monthly": "monthly",
           "weekly": "weekly", "daily": "daily", "hourly": "hourly"}


def iso(value):
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, OverflowError, OSError):
        return ""


def make(source, title, company, location, url, posted, lo, hi, currency, period):
    try:
        lo, hi = round(float(lo or 0)), round(float(hi or 0))
    except (TypeError, ValueError):
        return None
    period = PERIODS.get(str(period or "").lower())
    if not (title and url and posted and period and currency and (lo > 0 or hi > 0)):
        return None
    location = location or "Remote"
    return {"title": str(title), "company": str(company or "Hiring Company"), "location": location,
            "country": "India" if "india" in location.lower() else "Global", "url": url, "posted": posted,
            "remote": True, "category": "Engineering", "source": source, "sources": [source], "tags": ["Remote"],
            "pay": "paid", "salary": {"min": lo or hi, "max": hi or lo, "period": period, "currency": str(currency)}}


def get(url, **params):
    r = requests.get(url, params=params, headers=UA, timeout=12)
    r.raise_for_status()
    return r.json()


def himalayas():
    out = []
    for offset in range(0, 200, 20):
        rows = get("https://himalayas.app/jobs/api", limit=20, offset=offset).get("jobs", [])
        out += [make("Himalayas", j.get("title"), j.get("companyName"), ", ".join(j.get("locationRestrictions") or []),
                     j.get("applicationLink") or j.get("guid"), iso(j.get("pubDate")), j.get("minSalary"),
                     j.get("maxSalary"), j.get("currency"), j.get("salaryPeriod")) for j in rows]
    return out


def jobicy():
    return [make("Jobicy", j.get("jobTitle"), j.get("companyName"), j.get("jobGeo"), j.get("url"), iso(j.get("pubDate")),
                 j.get("salaryMin"), j.get("salaryMax"), j.get("salaryCurrency"), j.get("salaryPeriod"))
            for j in get("https://jobicy.com/api/v2/remote-jobs", count=100).get("jobs", [])]


def remoteok():
    return [make("RemoteOK", j.get("position"), j.get("company"), j.get("location"), j.get("url"), iso(j.get("date")),
                 j.get("salary_min"), j.get("salary_max"), "USD", "yearly")
            for j in get("https://remoteok.com/api")[1:]]


def main():
    jobs = []
    for fn in (himalayas, jobicy, remoteok):
        try:
            found = [j for j in fn() if j]
            print(f"  {fn.__name__}: {len(found)}")
            jobs += found
        except Exception as exc:
            print(f"  {fn.__name__}: {type(exc).__name__}")
    Path("jobs.json").write_text(json.dumps({"jobs": jobs}))


if __name__ == "__main__":
    main()
