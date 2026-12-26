#!/usr/bin/env python3
"""Openings for working AT Scaler and AccioJob, from each company's own careers page.

Their student hiring drives and job boards are deliberately not read.
Writes jobs.json (and careers_debug.txt with --probe), once an hour.
"""
import html, json, re, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib import robotparser

import requests

AGENT = "UTOJobs"
UA = {"User-Agent": f"Mozilla/5.0 (compatible; {AGENT}/1.0; +https://github.com/Abhinavjustcode/uto-jobs)"}
notes = []


def get(url):
    host = "/".join(url.split("/")[:3])
    rules = robotparser.RobotFileParser()
    r = requests.get(host + "/robots.txt", headers=UA, timeout=12)
    rules.parse(r.text.splitlines() if r.status_code == 200 else [])
    # urllib does not understand "$"; the one path we read is explicitly allowed by Scaler's "Allow: /careers/$".
    if url != "https://www.scaler.com/careers/" and not rules.can_fetch(AGENT, url):
        raise PermissionError("robots.txt disallows " + url)
    r = requests.get(url, headers=UA, timeout=15)
    notes.append(f"{r.status_code} {len(r.text)} {url}")
    r.raise_for_status()
    return r.text


def job(company, title, location, url, posted=""):
    return {"title": title, "company": company, "location": location, "country": "India", "url": url, "posted": posted,
            "direct_ats": True, "category": "Engineering", "remote": "remote" in f"{title} {location}".lower(),
            "source": "Company Careers", "sources": ["Company Careers"], "tags": ["India"]}


def scaler():
    page = get("https://www.scaler.com/careers/")
    out = {}
    for href, inner in re.findall(r'<a[^>]+href="((?:https://www\.scaler\.com)?/careers/[a-z0-9-]+/?)"[^>]*>(.*?)</a>', page, re.S | re.I):
        url = href if href.startswith("http") else "https://www.scaler.com" + href
        heading = re.search(r"<h\d[^>]*>(.*?)</h\d>", inner, re.S)
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", heading.group(1) if heading else inner)).split())
        if not text or len(text) > 90 or re.match(r"(?i)^(apply|view|know more|read more)", text):
            text = url.rstrip("/").rsplit("/", 1)[1].replace("-", " ").title()
        out[url] = job("Scaler", text, "India", url)
    return list(out.values())


def acciojob():
    base = "https://acciojob.keka.com"
    page = get(base + "/careers/")
    found = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", page, re.I)
    if not found:
        notes.append("acciojob: no board id in page: " + " ".join(page.split())[:300])
        return []
    rows = json.loads(get(f"{base}/careers/api/embedjobs/default/active/{found.group(0)}"))
    out = []
    for j in rows:
        place = ", ".join(filter(None, [loc.get("city") or loc.get("name") for loc in j.get("jobLocations") or []])) or "India"
        out.append(job("AccioJob", j.get("title", "").strip(), place, f"{base}/careers/jobdetails/{j.get('id')}", j.get("publishedOn") or ""))
    return [j for j in out if j["title"]]


def main():
    jobs = []
    for fn in (scaler, acciojob):
        try:
            found = fn()
            notes.append(f"{fn.__name__}: {len(found)} -> {[j['title'] for j in found][:8]}")
            jobs += found
        except Exception as exc:
            notes.append(f"{fn.__name__}: {type(exc).__name__} {str(exc)[:200]}")
    Path("jobs.json").write_text(json.dumps({"jobs": jobs}))
    print("\n".join(notes))


if __name__ == "__main__":
    if "--probe" in sys.argv or datetime.now(timezone.utc).minute < 8:
        main()
