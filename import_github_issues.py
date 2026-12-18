import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = os.getenv("GITHUB_REPOSITORY", "Abhinavjustcode/uto-jobs")
TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
JOBS_FILE = Path("jobs.json")

def fetch_approved_issues():
    url = f"https://github.com{REPO}/issues?state=open&labels=approved&per_page=50"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "uto-jobs-bot"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

def parse_field(body, label):
    m = re.search(rf"\*\*{re.escape(label)}:\*\*\s*(.+)", body or "", re.IGNORECASE)
    return m.group(1).strip() if m else ""

def main():
    if not JOBS_FILE.exists():
        return
    try:
        issues = fetch_approved_issues()
    except Exception as e:
        print("Issue fetch skipped:", e)
        return

    raw = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
    is_wrapped = isinstance(raw, dict) and "jobs" in raw
    jobs = raw["jobs"] if is_wrapped else (raw if isinstance(raw, list) else [])
    existing_urls = {j.get("url") for j in jobs if j.get("url")}

    added = 0
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for iss in issues:
        if "pull_request" in iss:
            continue
        body = iss.get("body") or ""
        company = parse_field(body, "Company")
        role = parse_field(body, "Role")
        loc = parse_field(body, "Location") or "India / Remote"
        apply_url = parse_field(body, "Direct Apply URL")
        if not (company and role and apply_url.startswith("http")):
            continue
        if apply_url in existing_urls:
            continue

        jobs.insert(0, {
            "title": role,
            "company": company,
            "location": loc,
            "country": "India" if "india" in loc.lower() else "Global",
            "url": apply_url,
            "posted": now_iso,
            "direct_ats": True,
            "sources": ["Community Verified"],
            "tags": ["Verified Direct", "Community Submitted"]
        })
        existing_urls.add(apply_url)
        added += 1

    if added:
        if is_wrapped:
            raw["jobs"] = jobs
            JOBS_FILE.write_text(json.dumps(raw, indent=2), encoding="utf-8")
        else:
            JOBS_FILE.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
        print(f"Imported {added} community-submitted jobs into jobs.json")
    else:
        print("No new approved community job issues to import.")

if __name__ == "__main__":
    main()
