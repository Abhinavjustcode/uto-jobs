"""
India boost for sync_jobs.py

1. Discovery: for each company in india_companies.txt, try likely board names on Greenhouse,
   Lever, Ashby, SmartRecruiters and Workable. Boards that exist are cached in discovered.json,
   so only the first run is slow. Misses are retried weekly.
2. Licensed aggregator APIs (free keys, set as environment variables) that carry listings from
   Naukri / LinkedIn / Indeed / company sites for every Indian city:
     ADZUNA_APP_ID + ADZUNA_APP_KEY   https://developer.adzuna.com   (India endpoint)
     JOOBLE_KEY                       https://jooble.org/api/about
     RAPIDAPI_KEY                     JSearch on RapidAPI (free tier is small, runs once a day)
"""
import asyncio
import csv
import io
import json
import os
import re
import time
from pathlib import Path

CITIES = [
    "Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune", "Kolkata", "Gurugram", "Noida",
    "Ahmedabad", "Jaipur", "Kochi", "Chandigarh", "Indore", "Coimbatore", "Lucknow", "Nagpur",
    "Visakhapatnam", "Bhubaneswar", "Thiruvananthapuram", "Vadodara", "Surat", "Mysuru", "Mangaluru",
    "Patna", "Bhopal", "Ranchi", "Guwahati", "Dehradun", "Nashik", "Vijayawada", "Madurai", "Goa",
    "Faridabad", "Ghaziabad", "Kanpur", "Raipur", "Jodhpur", "Udaipur", "Mohali",
]

SUFFIX = re.compile(r"\b(pvt|private|ltd|limited|india|technologies|technology|tech|solutions|services|systems|labs|inc)\b")


def slug_variants(name):
    n = re.sub(r"[^a-z0-9 &.-]", "", name.lower()).replace("&", "and").replace(".", "")
    words = n.split()
    core = [w for w in SUFFIX.sub("", n).split() if w] or words
    out = []
    for s in ("".join(core), "-".join(core), "".join(words)):
        if len(s) >= 3 and s not in out:
            out.append(s)
    return out


def load_names(path="india_companies.txt"):
    p = Path(path)
    if not p.exists():
        return []
    names = []
    for line in p.read_text().splitlines():
        if line.strip().startswith("#"):
            continue
        names += [x.strip() for x in line.split(",") if x.strip()]
    return list(dict.fromkeys(names))


async def listed_names(client):
    """~2,000 NSE-listed companies (cached 7 days in nse_listed.csv) + your own extra_companies.txt."""
    p = Path("nse_listed.csv")
    text = None
    if p.exists() and time.time() - p.stat().st_mtime < 7 * 86400:
        text = p.read_text()
    elif client is not None:
        try:
            r = await client.get("https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
                                 headers={"User-Agent": "Mozilla/5.0", "Accept": "text/csv,*/*"}, timeout=30)
            if r.status_code == 200 and "SYMBOL" in r.text[:300]:
                text = r.text
                p.write_text(text)
        except Exception:
            pass
    if text is None and p.exists():
        text = p.read_text()
    names = []
    if text:
        for row in csv.DictReader(io.StringIO(text)):
            row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
            if row.get("NAME OF COMPANY"):
                names.append(row["NAME OF COMPANY"])
    names += load_names("extra_companies.txt")
    names += await crawl_startup_directories(client)
    return list(dict.fromkeys(names))


async def enrich(client, cfg, fetchers, names_out, args):
    """Add discovered Indian-company boards to cfg; names_out maps slug -> real company name."""
    names = list(dict.fromkeys(load_names() + await listed_names(client)))
    if not names:
        return cfg
    cache_path = Path("discovered.json")
    cache = {"live": {}, "miss": {}}
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text())
        except Exception:
            pass
    now = time.time()
    for ats, found in cache["live"].items():
        for slug, nm in found.items():
            names_out[slug] = nm
            if ats in cfg and slug not in cfg[ats]:
                cfg[ats].append(slug)

    known = {nm for found in cache["live"].values() for nm in found.values()}
    todo = [n for n in names if n not in known and now - cache["miss"].get(n, 0) > 7 * 86400]
    if not todo:
        return cfg
    batch = getattr(args, "discover_batch", 500)
    left = len(todo) - min(batch, len(todo))
    todo = todo[:batch]
    print(f"  discovery: probing {len(todo)} companies, {left} more queued for later runs...")

    async def probe(name, ats, slug):
        try:
            jobs = await fetchers[ats](client, slug)
        except Exception:
            return name, None            # network error: unknown, do not mark as miss
        return name, ((ats, slug) if any(jobs) else False)

    tasks = [probe(n, ats, slug) for n in todo for slug in slug_variants(n)[:2] for ats in fetchers]
    results = await asyncio.gather(*tasks)
    hit_names, errored = set(), set()
    for name, res in results:
        if res is None:
            errored.add(name)
        elif res:
            ats, slug = res
            cache["live"].setdefault(ats, {})[slug] = name
            names_out[slug] = name
            if slug not in cfg[ats]:
                cfg[ats].append(slug)
            hit_names.add(name)
    for n in todo:
        if n not in hit_names and n not in errored:
            cache["miss"][n] = now
    cache_path.write_text(json.dumps(cache, indent=1))
    print(f"  discovery: {len(hit_names)} companies have a readable board "
          f"({sum(len(v) for v in cache['live'].values())} boards cached)")
    return cfg


# ---------------------------------------------------------------- aggregator APIs
async def _http(client, method, url, **kw):
    for _ in range(2):
        try:
            r = await client.request(method, url, timeout=20, **kw)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (401, 403, 404, 429):
                return None
        except Exception:
            pass
        await asyncio.sleep(0.5)
    return None


async def _many(coros, limit=5):
    sem = asyncio.Semaphore(limit)

    async def run(c):
        async with sem:
            return await c

    out = []
    for r in await asyncio.gather(*(run(c) for c in coros)):
        out += r
    return out


async def adzuna(client, make_job):
    app, key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")

    async def one(city):
        d = await _http(client, "GET", "https://api.adzuna.com/v1/api/jobs/in/search/1",
                        params={"app_id": app, "app_key": key, "results_per_page": 50, "where": city,
                                "max_days_old": 1, "sort_by": "date", "content-type": "application/json"})
        return [make_job("Adzuna", (j.get("company") or {}).get("display_name"), j.get("title"),
                         ((j.get("location") or {}).get("display_name") or city) + ", India",
                         j.get("redirect_url"), j.get("created")) for j in (d or {}).get("results", [])]
    return await _many([one(c) for c in CITIES])


async def jooble(client, make_job):
    key = os.getenv("JOOBLE_KEY")

    async def one(city):
        d = await _http(client, "POST", f"https://jooble.org/api/{key}", json={"keywords": "", "location": city, "page": 1})
        return [make_job("Jooble", j.get("company"), j.get("title"), (j.get("location") or city) + ", India",
                         j.get("link"), j.get("updated")) for j in (d or {}).get("jobs", [])]
    return await _many([one(c) for c in CITIES])


async def jsearch(client, make_job):
    key = os.getenv("RAPIDAPI_KEY")
    hdr = {"X-RapidAPI-Key": key, "X-RapidAPI-Host": "jsearch.p.rapidapi.com"}

    async def one(city):
        d = await _http(client, "GET", "https://jsearch.p.rapidapi.com/search", headers=hdr,
                        params={"query": f"jobs in {city}, India", "page": 1, "num_pages": 1, "date_posted": "today"})
        out = []
        for j in (d or {}).get("data", []):
            loc = ", ".join(x for x in [j.get("job_city"), j.get("job_state"), "India"] if x)
            out.append(make_job("JSearch", j.get("employer_name"), j.get("job_title"), loc,
                                j.get("job_apply_link"), j.get("job_posted_at_datetime_utc"),
                                remote=j.get("job_is_remote")))
        return out
    return await _many([one(c) for c in CITIES[:6]], limit=2)


def _due(name, minutes):
    p = Path("api_state.json")
    try:
        st = json.loads(p.read_text())
    except Exception:
        st = {}
    if time.time() - st.get(name, 0) < minutes * 60:
        return False
    st[name] = time.time()
    p.write_text(json.dumps(st))
    return True


def api_groups(client, args, make_job):
    """Aggregator sources that have a key set and are due to run (rate-limit friendly)."""
    interval = getattr(args, "api_interval", 180)
    out = [("HasGeek", hasgeek_india(client, make_job))]
    if os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY") and _due("adzuna", interval):
        out.append(("Adzuna", adzuna(client, make_job)))
    if os.getenv("JOOBLE_KEY") and _due("jooble", interval):
        out.append(("Jooble", jooble(client, make_job)))
    if os.getenv("RAPIDAPI_KEY") and _due("jsearch", 1440):
        out.append(("JSearch", jsearch(client, make_job)))
    return out


# --- India Startup Directories & Live Feeds Booster ---
STARTUP_DIR_URLS = [
    "https://topstartups.io",
    "https://leadmagic.io",
    "https://worldstartupmap.com",
]

async def crawl_startup_directories(client):
    """Extract startup names from TopStartups, LeadMagic & WorldStartupMap (cached 24h)."""
    cache_p = Path("startup_dirs_cache.json")
    if cache_p.exists() and time.time() - cache_p.stat().st_mtime < 86400:
        try:
            return json.loads(cache_p.read_text())
        except Exception:
            pass
    found = []
    if client is not None:
        for url in STARTUP_DIR_URLS:
            try:
                r = await client.get(url, timeout=15)
                if r.status_code == 200:
                    # Extract headings/card titles likely to be startup names
                    for m in re.findall(r"<h[234][^>]*>([^<]{2,45})</h[234]>", r.text):
                        clean = re.sub(r"\s+", " ", m).strip()
                        if clean and not any(w in clean.lower() for w in ("startup", "filter", "subscribe", "jobs", "location", "funding", "investors", "menu", "search")):
                            found.append(clean)
            except Exception:
                pass
    found = list(dict.fromkeys(found))[:250]
    if found:
        cache_p.write_text(json.dumps(found, indent=1))
    return found

async def hasgeek_india(client, make_job):
    """Fetch fresh startup tech/AI roles from HasGeek HasJob (Bengaluru/India)."""
    out = []
    try:
        r = await client.get("https://hasjob.co", timeout=15)
        if r.status_code == 200:
            items = re.findall(r"<item>(.*?)</item>", r.text, re.S)
            for it in items[:40]:
                t = re.search(r"<title><!\[CDATA\[(.*?)\]\]></title>|<title>(.*?)</title>", it)
                u = re.search(r"<link>(.*?)</link>", it)
                d = re.search(r"<pubDate>(.*?)</pubDate>", it)
                title_raw = (t.group(1) or t.group(2) or "").strip() if t else ""
                link = (u.group(1) or "").strip() if u else ""
                pub = (d.group(1) or "").strip() if d else ""
                if title_raw and link:
                    parts = title_raw.split(" at ", 1)
                    role = parts[0].strip()
                    comp = parts[1].strip() if len(parts) > 1 else "India Startup"
                    out.append(make_job("HasGeek", comp, role, "Bengaluru, India", link, pub))
    except Exception:
        pass
    return out
