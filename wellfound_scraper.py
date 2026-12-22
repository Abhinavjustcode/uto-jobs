import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

NOW_ISO = datetime.now(timezone.utc).isoformat()
WF_BASE = "https://" + "wellfound.com"
VALID_JOB_RX = re.compile(r"/jobs/(\d+-[a-z0-9-]+)", re.I)

TARGET_PATHS = [
    "/role/l/software-engineer/india",
    "/role/l/frontend-engineer/india",
    "/role/l/backend-engineer/india",
    "/role/l/full-stack-engineer/india",
    "/role/r/software-engineer",
]

def make_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]

def build_wf_url(job_id, slug):
    s = str(slug or "").strip().strip("/")
    jid = str(job_id or "").strip()
    if s.startswith("jobs/"):
        s = s[5:]
    if re.match(r"^\d+-", s):
        return f"{WF_BASE}/jobs/{s}"
    if jid.isdigit() and s:
        return f"{WF_BASE}/jobs/{jid}-{s}"
    return ""

def walk_jobs(obj, found):
    if isinstance(obj, dict):
        if obj.get("title") and obj.get("id") and obj.get("slug") and (
            "compensation" in obj or "remote" in obj or "locationNames" in obj
        ):
            found.append(obj)
        for v in obj.values():
            walk_jobs(v, found)
    elif isinstance(obj, list):
        for item in obj:
            walk_jobs(item, found)

def scrape_wellfound():
    collected = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
        )
        page = context.new_page()

        for path in TARGET_PATHS:
            url = WF_BASE + path
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(3500)
                soup = BeautifulSoup(page.content(), "html.parser")

                dom_url_by_title = {}
                for a in soup.select('a[href*="/jobs/"]'):
                    href = a.get("href", "").split("?")[0]
                    m = VALID_JOB_RX.search(href)
                    if not m:
                        continue
                    full_url = f"{WF_BASE}/jobs/{m.group(1)}"
                    title = a.get_text(" ", strip=True)
                    if len(title) >= 5:
                        dom_url_by_title[title.lower()] = full_url
                        card = a.find_parent(["div", "li", "article"])
                        comp_el = card.select_one('a[href*="/company/"] h2, a[href*="/company/"]') if card else None
                        comp = comp_el.get_text(" ", strip=True) if comp_el else "Wellfound Startup"
                        collected.append({
                            "id": make_id(full_url),
                            "title": title[:120],
                            "company": comp[:80] or "Wellfound Startup",
                            "location": "India" if "india" in path else "Remote",
                            "country": "India" if "india" in path else "Global",
                            "remote": "remote" in path or "remote" in title.lower(),
                            "source": "Wellfound",
                            "sources": ["Wellfound"],
                            "url": full_url,
                            "posted": NOW_ISO,
                            "tags": ["Startup", "Wellfound"],
                        })

                next_tag = soup.find("script", id="__NEXT_DATA__")
                if next_tag and next_tag.string:
                    data = json.loads(next_tag.string)
                    raw_jobs = []
                    walk_jobs(data, raw_jobs)
                    for j in raw_jobs:
                        title = str(j.get("title", "")).strip()
                        job_url = build_wf_url(j.get("id"), j.get("slug")) or dom_url_by_title.get(title.lower(), "")
                        if not job_url:
                            continue
                        locs = j.get("locationNames") or []
                        loc_str = (
                            ", ".join(locs)
                            if isinstance(locs, list) and locs
                            else ("India" if "india" in path else "Remote")
                        )
                        is_remote = bool(j.get("remote")) or "remote" in loc_str.lower()
                        collected.append({
                            "id": make_id(job_url),
                            "title": title,
                            "company": str(
                                j.get("companyName") or j.get("startupName") or "Wellfound Startup"
                            ).strip(),
                            "location": loc_str,
                            "country": "India" if "india" in loc_str.lower() else "Global",
                            "remote": is_remote,
                            "source": "Wellfound",
                            "sources": ["Wellfound"],
                            "url": job_url,
                            "posted": NOW_ISO,
                            "tags": ["Startup", "Wellfound"]
                            + (["India"] if "india" in loc_str.lower() else ["Remote"]),
                        })

                print(f"[OK] {path} -> running total {len(collected)}")
            except Exception as e:
                print(f"[WARN] {path}: {e}")

        browser.close()

    jp = Path("jobs.json")
    d = json.loads(jp.read_text(encoding="utf-8")) if jp.exists() else {"jobs": []}
    existing = d["jobs"] if isinstance(d, dict) else d

    existing = [
        x for x in existing
        if not (x.get("source") == "Wellfound" and not VALID_JOB_RX.search(x.get("url", "")))
    ]

    def norm(u: str) -> str:
        return (u or "").split("?")[0].rstrip("/").lower()

    seen = {norm(x.get("url")) for x in existing if x.get("url")}
    added = []
    for x in collected:
        nu = norm(x.get("url"))
        if nu and nu not in seen:
            seen.add(nu)
            added.append(x)

    merged = existing + added
    if isinstance(d, dict):
        d["jobs"] = merged
    else:
        d = {"jobs": merged}

    jp.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"WELLFOUND SCRAPER: +{len(added)} valid ID-slug roles merged (Total raw: {len(merged)})")

if __name__ == "__main__":
    scrape_wellfound()
