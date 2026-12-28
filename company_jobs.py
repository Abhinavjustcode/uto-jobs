#!/usr/bin/env python3
"""Every open India and remote job of the companies listed in companies.json.

1. Finds each company's hiring board (Greenhouse, Lever, Ashby, SmartRecruiters, Workday) from its
   career link and page; the result is cached in company_boards.json and re-checked daily.
2. Reads all open roles from those boards into company_jobs.json.
Companies with their own custom portal cannot be read this way; they keep only the career link.
"""
import json, random, re, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

from yc_crawler import INDIA_RX, UA, iso, listings

HERE = Path(__file__).resolve().parent
CACHE = Path("company_boards.json")
INDEED = Path("company_indeed.json")
# Portals whose address is known but not visible in a career page's HTML.
KNOWN = {"Amazon": ["amazon", "IND"], "Walmart Global Tech": ["workday", "walmart|wd5|WalmartExternal"], "Northern Trust": ["workday", "ntrs|wd1|northerntrust"],
         "TransUnion": ["workday", "transunion|wd5|TransUnion"], "Mastercard": ["workday", "mastercard|wd1|CorporateCareers"],
         "Synchrony": ["workday", "synchronyfinancial|wd5|careers"], "Levi Strauss & Co.": ["workday", "levistraussandco|wd5|External"],
         "JP Morgan": ["oracle", "jpmc.fa.oraclecloud.com|CX_1001"], "Oracle": ["oracle", "eeho.fa.us2.oraclecloud.com|CX_45001"]}
SUFFIX_RX = re.compile(r"\b(inc|llc|ltd|limited|pvt|private|corp|corporation|co|india|technologies|technology|labs|software)\b")
ELSEWHERE_OK = re.compile(r"^\W*(remote|fully remote|worldwide|anywhere|global|apac|asia)(\W+(remote|global|worldwide|anywhere|apac|asia))*\W*$", re.I)
PATTERNS = [
    ("greenhouse", r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?([A-Za-z0-9_-]+)"),
    ("greenhouse", r"boards-api\.greenhouse\.io/v1/boards/([A-Za-z0-9_-]+)"),
    ("lever", r"jobs\.lever\.co/([A-Za-z0-9_-]+)"),
    ("ashby", r"jobs\.ashbyhq\.com/([A-Za-z0-9_.-]+)"),
    ("smartrecruiters", r"(?:careers|jobs)\.smartrecruiters\.com/([A-Za-z0-9_-]+)"),
    ("workable", r"apply\.workable\.com/([A-Za-z0-9_-]+)"),
    ("recruitee", r"([a-z0-9-]+)\.recruitee\.com"),
    ("oracle", r"([a-z0-9.-]+\.oraclecloud\.com)/hcmUI/CandidateExperience/[A-Za-z-]+/sites/([A-Za-z0-9_-]+)"),
    ("workday", r"([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([A-Za-z0-9_-]+)"),
]
NOT_SLUGS = {"embed", "js", "v1", "wday", "api", "static", "assets", "favicon", "www", "blog", "app", "help", "support"}


def norm(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def find_in(text):
    for kind, pattern in PATTERNS:
        for m in re.finditer(pattern, text):
            if m.group(1).lower() in NOT_SLUGS:
                continue
            return [kind, "|".join(m.groups())]
    return None


def fetch(url):
    r = requests.get(url, headers=UA, timeout=10)
    return (r.url + "\n" + r.text[:600_000], r.url) if r.status_code == 200 else ("", url)


def by_name(name):
    """For a company with no website here: accept a board only if the board states the same company name."""
    slug, want = norm(name), norm(name)
    if len(slug) < 4:
        return None
    try:
        r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}", headers=UA, timeout=8)
        if r.status_code == 200 and norm(r.json().get("name", "")) == want:
            return ["greenhouse", slug]
        r = requests.get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=1", headers=UA, timeout=8)
        rows = r.json().get("content", []) if r.status_code == 200 else []
        if rows and norm((rows[0].get("company") or {}).get("name", "")) == want:
            return ["smartrecruiters", slug]
    except (requests.RequestException, ValueError):
        pass
    return None


def resolve(company):
    name, url = company["name"], company["url"]
    if name in KNOWN:
        return KNOWN[name]
    if not url:
        return by_name(name)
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
    for offset in range(0, 1500, 100):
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
    for offset in range(0, 100, 20):
        for attempt in range(2):
            time.sleep(1.2)  # Workday refuses bursts, so ask slowly
            r = requests.post(f"{base}/wday/cxs/{tenant}/{site}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": "India"}, headers=UA, timeout=15)
            if r.status_code != 429:
                break
            wait = r.headers.get("Retry-After", "")
            time.sleep(min(int(wait) if wait.isdigit() else 15, 30))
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


def workable(slug):
    r = requests.get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}", headers=UA, timeout=15)
    r.raise_for_status()
    return [(j.get("title"), ", ".join(x for x in (j.get("city"), j.get("country")) if x), j.get("url"), j.get("published_on", "")) for j in r.json().get("jobs", [])]


def recruitee(slug):
    r = requests.get(f"https://{slug}.recruitee.com/api/offers/", headers=UA, timeout=15)
    r.raise_for_status()
    return [(j.get("title"), j.get("location"), j.get("careers_url"), (j.get("published_at") or "")[:10]) for j in r.json().get("offers", [])]


def oracle(slug):
    host, site = slug.split("|")
    out = []
    for offset in range(0, 1000, 100):
        r = requests.get(f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations"
                         f"&finder=findReqs;siteNumber={site},limit=100,offset={offset},keyword=India,sortBy=POSTING_DATES_DESC", headers=UA, timeout=25)
        r.raise_for_status()
        rows = (r.json().get("items") or [{}])[0].get("requisitionList", [])
        out += [(p.get("Title"), p.get("PrimaryLocation"), f"https://{host}/hcmUI/CandidateExperience/en/sites/{site}/job/{p.get('Id')}", p.get("PostedDate", "")) for p in rows]
        if len(rows) < 100:
            break
    return out


def amazon(_):
    out = []
    for offset in range(0, 2000, 100):
        r = requests.get("https://www.amazon.jobs/en/search.json", params={"normalized_country_code[]": "IND", "result_limit": 100, "offset": offset, "sort": "recent"}, headers=UA, timeout=20)
        r.raise_for_status()
        rows = r.json().get("jobs", [])
        for p in rows:
            if p.get("country_code") != "IND":
                continue
            try:
                day = datetime.strptime(" ".join(p["posted_date"].split()), "%B %d, %Y").strftime("%Y-%m-%d")
            except (KeyError, ValueError):
                day = ""
            out.append((p.get("title"), p.get("normalized_location") or "India", "https://www.amazon.jobs" + p.get("job_path", ""), day))
        if len(rows) < 100:
            break
    return out


READERS = {"workday": workday, "smartrecruiters": smartrecruiters, "workable": workable, "recruitee": recruitee, "oracle": oracle, "amazon": amazon}


ALIASES = {}  # company name -> other names job sites use for it


def plain_name(text):
    return norm(SUFFIX_RX.sub(" ", text.lower()))


def from_indeed(name, extra=""):
    """India openings of the last two weeks that Indeed lists under exactly this company."""
    try:
        from jobspy import scrape_jobs
        df = scrape_jobs(site_name=["indeed"], search_term=f'"{name}"{extra}', location="India", country_indeed="India", results_wanted=50, hours_old=336)
        want = {plain_name(n) for n in [name] + ALIASES.get(name, [])} - {""}
        return [{"c": name, "t": str(r["title"]).strip(), "l": str(r.get("location") or "India"), "u": str(r["job_url"]),
                 "p": str(r.get("date_posted") or "")[:10].replace("nan", "").replace("None", ""), "v": "Indeed"}
                for r in df.to_dict("records") if plain_name(str(r.get("company"))) in want]
    except Exception:
        return []


def indeed_jobs(names, intern_names):
    """Searches for a few minutes each run, longest-unsearched first, so the whole list is covered over several runs."""
    old = json.loads(INDEED.read_text()) if INDEED.exists() else {}
    done = old.get("done", {})
    wanted = [(n, "") for n in names] + [(n, " intern") for n in intern_names]
    wanted.sort(key=lambda w: done.get(w[0] + w[1], ""))
    deadline = time.time() + 8 * 60

    def one(w):
        if time.time() > deadline:
            return None
        return w, from_indeed(*w)

    with ThreadPoolExecutor(12) as pool:
        results = [r for r in pool.map(one, wanted) if r]
    now = datetime.now(timezone.utc)
    done.update({n + x: now.isoformat() for (n, x), _ in results})
    since = str(now.date() - timedelta(days=14))
    found = [j for _, rows in results for j in rows]
    jobs = list({j["u"]: j for j in old.get("jobs", []) + found if not j["p"] or j["p"] >= since}.values())
    print(f"indeed: {len(results)} of {len(wanted)} searches this run, {len(found)} found, {len(jobs)} kept")
    INDEED.write_text(json.dumps({"done": done, "jobs": jobs}, ensure_ascii=False))
    return jobs


FAILED = set()


WORKDAY_UNTIL = [0.0]


def openings(item):
    name, (kind, slug) = item
    if kind == "workday" and time.time() > WORKDAY_UNTIL[0]:
        FAILED.add(name)  # not reached this run: the earlier result is kept
        return []
    try:
        rows = READERS[kind](slug) if kind in READERS else listings(kind, slug) or []
    except Exception as exc:
        status = getattr(getattr(exc, "response", None), "status_code", "")
        print(f"  {name} ({kind} {slug}): {type(exc).__name__} {status}")
        FAILED.add(name)
        return []
    return [{"c": name, "t": t.strip(), "l": (loc or "").strip(), "u": url, "p": (posted or "")[:10]}
            for t, loc, url, posted in rows if t and url and (INDIA_RX.search(loc or "") or ELSEWHERE_OK.match(loc or ""))]


def main():
    companies = json.loads((HERE / "companies.json").read_text())["companies"]
    ALIASES.update({c["name"]: c["aka"] for c in companies if c.get("aka")})
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    stale = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    boards = cache.get("boards", {}) if cache.get("checked_at", "") > stale and cache.get("listed") == len(companies) else {}
    if not boards:
        with ThreadPoolExecutor(32) as pool:
            found = pool.map(lambda c: (c["name"], resolve(c)), companies)
            boards = {n: b for n, b in found if b}
        # Boards already confirmed elsewhere in this repo.
        for file, key in (("yc_registry.json", "boards"), ("gcc_registry.json", "workday")):
            for name, b in json.loads((HERE / file).read_text()).get(key, {}).items():
                boards.setdefault(name, b if key == "boards" else ["workday", f"{b[0]}|wd{b[1]}|{b[2]}"])
        boards.update(KNOWN)
        CACHE.write_text(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(), "listed": len(companies), "boards": boards}, indent=1))
    # Two list entries can point at one board; read each board once.
    unique = {}
    for name, board in boards.items():
        unique.setdefault((board[0], board[1].lower()), (name, board))
    slow = [v for v in unique.values() if v[1][0] == "workday"]
    random.shuffle(slow)  # a different set gets read first each time
    with ThreadPoolExecutor(16) as pool:
        fast = pool.map(openings, [v for v in unique.values() if v[1][0] != "workday"])
        jobs = [j for found in fast for j in found]
    WORKDAY_UNTIL[0] = time.time() + 8 * 60
    jobs += [j for v in slow for j in openings(v)]
    # A board that did not answer this time keeps the openings read last time.
    previous = Path("company_jobs.json")
    if previous.exists():
        recent = str(datetime.now(timezone.utc).date() - timedelta(days=30))
        jobs += [j for j in json.loads(previous.read_text())["jobs"] if j["c"] in FAILED and "v" not in j and (not j["p"] or j["p"] >= recent)]
    covered = {j["c"] for j in jobs}
    big = [c["name"] for c in companies if {"Top recruiters", "cmusam/fortune500", "India tech list"} & set(c["lists"])]
    seen = {j["u"] for j in jobs}
    jobs += [j for j in indeed_jobs([c["name"] for c in companies if c["name"] not in covered], big) if j["u"] not in seen]
    print({k: sum(1 for j in jobs if boards.get(j["c"], [""])[0] == k and "v" not in j) for k in {b[0] for b in boards.values()}})
    jobs.sort(key=lambda j: j["p"], reverse=True)
    print(f"companies {len(companies)} | boards found {len(unique)} | companies with openings {len({j['c'] for j in jobs})} | openings {len(jobs)}")
    assert jobs, "no openings at all: keeping the published file"
    Path("company_jobs.json").write_text(json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(), "boards": len(unique), "jobs": jobs}, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
