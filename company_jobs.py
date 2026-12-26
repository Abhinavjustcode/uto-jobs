#!/usr/bin/env python3
"""Every open India and remote job of the companies listed in companies.json.

1. Finds each company's hiring board (Greenhouse, Lever, Ashby, SmartRecruiters, Workday) from its
   career link and page; the result is cached in company_boards.json and re-checked daily.
2. Reads all open roles from those boards into company_jobs.json.
Companies with their own custom portal cannot be read this way; they keep only the career link.
"""
import json, re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

from yc_crawler import INDIA_RX, UA, listings

HERE = Path(__file__).resolve().parent
CACHE = Path("company_boards.json")
ELSEWHERE_OK = re.compile(r"^\W*(remote|fully remote|worldwide|anywhere|global|apac|asia)(\W+(remote|global|worldwide|anywhere|apac|asia))*\W*$", re.I)
PATTERNS = [
    ("greenhouse", r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?([A-Za-z0-9_-]+)"),
    ("greenhouse", r"boards-api\.greenhouse\.io/v1/boards/([A-Za-z0-9_-]+)"),
    ("lever", r"jobs\.lever\.co/([A-Za-z0-9_-]+)"),
    ("ashby", r"jobs\.ashbyhq\.com/([A-Za-z0-9_.-]+)"),
    ("smartrecruiters", r"(?:careers|jobs)\.smartrecruiters\.com/([A-Za-z0-9_-]+)"),
    ("workday", r"([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([A-Za-z0-9_-]+)"),
]
NOT_SLUGS = {"embed", "js", "v1", "wday", "api", "static", "assets", "favicon"}


def norm(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def find_in(text):
    for kind, pattern in PATTERNS:
        for m in re.finditer(pattern, text):
            if m.group(1).lower() in NOT_SLUGS:
                continue
            return [kind, "|".join(m.groups()) if kind == "workday" else m.group(1)]
    return None


def fetch(url):
    r = requests.get(url, headers=UA, timeout=10)
    return (r.url + "\n" + r.text[:600_000], r.url) if r.status_code == 200 else ("", url)


def resolve(company):
    name, url = company["name"], company["url"]
    board = find_in(url)
    if board:
        return board
    host = (urlparse(url).hostname or "").lower()
    if host.endswith(("linkedin.com", "github.com", "google.com", "notion.site")):
        return None
    try:
        page, final = fetch(url)
        board = find_in(page)
        if board:
            return board
        # One step further: the page's own "careers" or "jobs" link.
        for href in re.findall(r'href=["\']([^"\']*(?:career|jobs|join-us|openings)[^"\']*)["\']', page, re.I)[:3]:
            board = find_in(urljoin(final, href)) or find_in(fetch(urljoin(final, href))[0])
            if board:
                return board
    except requests.RequestException:
        pass
    # Guess a board address only when the company name and its web domain agree, to avoid namesakes.
    parts = host.split(".")
    label = parts[-3] if len(parts) > 2 and parts[-2] in ("co", "com") else parts[-2] if len(parts) > 1 else ""
    if len(label) >= 4 and norm(label) == norm(name):
        for kind in ("greenhouse", "ashby", "lever"):
            try:
                if listings(kind, label):
                    return [kind, label]
            except Exception:
                pass
    return None


def smartrecruiters(slug):
    out = []
    for offset in range(0, 500, 100):
        r = requests.get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings", params={"limit": 100, "offset": offset, "country": "in"}, headers=UA, timeout=15)
        r.raise_for_status()
        rows = r.json().get("content", [])
        out += [(p.get("name"), f"{(p.get('location') or {}).get('city') or ''}, India", f"https://jobs.smartrecruiters.com/{slug}/{p['id']}", p.get("releasedDate", "")) for p in rows]
        if len(rows) < 100:
            break
    return out


def workday(slug):
    tenant, dc, site = slug.split("|")
    base = f"https://{tenant}.{dc}.myworkdayjobs.com"
    out = []
    for offset in range(0, 200, 20):
        r = requests.post(f"{base}/wday/cxs/{tenant}/{site}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": "India"}, headers=UA, timeout=15)
        r.raise_for_status()
        rows = r.json().get("jobPostings", [])
        for p in rows:
            path, place = p.get("externalPath", ""), p.get("locationsText", "")
            # The text search also matches descriptions, so the place itself must be in India.
            if path and INDIA_RX.search(f"{place} {path}"):
                age = re.search(r"(\d+)(\+?) days? ago", p.get("postedOn", ""), re.I)
                days = int(age.group(1)) if age and not age.group(2) else 1 if "yesterday" in p.get("postedOn", "").lower() else 0 if "today" in p.get("postedOn", "").lower() else None
                day = "" if days is None else (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
                out.append((p.get("title"), place if INDIA_RX.search(place) else "India", f"{base}/{site}{path}", day))
        if len(rows) < 20:
            break
    return out


def openings(item):
    name, (kind, slug) = item
    try:
        rows = workday(slug) if kind == "workday" else smartrecruiters(slug) if kind == "smartrecruiters" else listings(kind, slug) or []
    except Exception:
        return []
    return [{"c": name, "t": t.strip(), "l": (loc or "").strip(), "u": url, "p": (posted or "")[:10]}
            for t, loc, url, posted in rows if t and url and (INDIA_RX.search(loc or "") or ELSEWHERE_OK.match(loc or ""))]


def main():
    companies = json.loads((HERE / "companies.json").read_text())["companies"]
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    stale = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    boards = cache.get("boards", {}) if cache.get("checked_at", "") > stale else {}
    if not boards:
        with ThreadPoolExecutor(32) as pool:
            found = pool.map(lambda c: (c["name"], resolve(c)), companies)
            boards = {n: b for n, b in found if b}
        # Boards already confirmed elsewhere in this repo.
        for file, key in (("yc_registry.json", "boards"), ("gcc_registry.json", "workday")):
            for name, b in json.loads((HERE / file).read_text()).get(key, {}).items():
                boards.setdefault(name, b if key == "boards" else ["workday", f"{b[0]}|wd{b[1]}|{b[2]}"])
        CACHE.write_text(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(), "boards": boards}, indent=1))
    # Two list entries can point at one board; read each board once.
    unique = {}
    for name, board in boards.items():
        unique.setdefault((board[0], board[1].lower()), (name, board))
    with ThreadPoolExecutor(16) as pool:
        jobs = [j for found in pool.map(openings, unique.values()) for j in found]
    jobs.sort(key=lambda j: j["p"], reverse=True)
    print(f"companies {len(companies)} | boards found {len(unique)} | companies with openings {len({j['c'] for j in jobs})} | openings {len(jobs)}")
    assert jobs, "no openings at all: keeping the published file"
    Path("company_jobs.json").write_text(json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(), "boards": len(unique), "jobs": jobs}, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
