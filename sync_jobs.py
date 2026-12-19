
# --- AUTO-OPTIMIZED VERIFIED SLUG CACHE ---
def _apply_verified_slug_cache(cfg):
    import json
    from pathlib import Path
    cache_p = Path("verified_slugs.json")
    if cache_p.exists():
        try:
            cached = json.loads(cache_p.read_text(encoding="utf-8"))
            for board, slugs in cached.items():
                if board in cfg and isinstance(slugs, list) and slugs:
                    cfg[board] = sorted(set(slugs))
        except Exception:
            pass
    return cfg

#!/usr/bin/env python3
"""
UTO Jobs sync worker: pulls fresh jobs (default: last 24h) from open, public
sources for all countries and writes jobs.json for the static frontend.

Sources (no API keys, no logins):
  ATS public boards : Greenhouse, Lever, Ashby, SmartRecruiters, Workable
  Open job APIs     : Remotive, Arbeitnow, Jobicy, Himalayas, RemoteOK, The Muse
  Optional crawler  : Crawl4AI + local LLM (Ollama) for any careers page you list
                      in careers_pages.txt  ("Company | https://...")  -- robots.txt respected

Usage:
  pip install -r requirements.txt
  python3 sync_jobs.py                  # one run
  python3 sync_jobs.py --loop 30        # re-sync every 30 seconds
  python3 sync_jobs.py --crawl          # also crawl careers_pages.txt via Crawl4AI + Ollama

Optional companies.json to add boards:
  {"greenhouse": ["slug"], "lever": ["slug"], "ashby": ["slug"],
   "smartrecruiters": ["Slug"], "workable": ["slug"]}
"""
import argparse
import asyncio
import hashlib
import json
import re
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx

OUT = Path("jobs.json")
UA = "UTOJobsBot/1.0 (+public job aggregator; respects robots.txt)"

GREENHOUSE = [
    "stripe", "figma", "airbnb", "databricks", "cloudflare", "coinbase", "discord", "dropbox",
    "instacart", "lyft", "pinterest", "reddit", "robinhood", "twilio", "vercel", "postman",
    "groww", "phonepe", "myntra", "gitlab", "mongodb", "elastic", "okta", "datadog", "asana",
    "brex", "anthropic", "airtable", "webflow", "duolingo", "samsara", "toast", "gusto",
    "carta", "chime", "affirm", "squarespace", "hubspotjobs", "intercom", "monzo", "wise",
    "razorpaysoftwareprivatelimited", "sharechat", "swiggy", "browserstack", "freshworks",
]
LEVER = [
    "cred", "meesho", "palantir", "spotify", "plaid", "zeta", "upgrad", "paytm",
    "dream11", "mindtickle", "cleartax", "slice", "rapido", "jar", "lenskart",
]
ASHBY = [
    "notion", "ramp", "linear", "openai", "supabase", "cohere", "deel", "replit", "zapier",
    "posthog", "vanta", "retool", "mercury", "watershed", "sierra", "perplexity",
]
SMARTRECRUITERS = ["Visa", "Bosch", "Ubisoft", "Freshworks", "Siemens", "McDonalds"]
WORKABLE = ["workable", "hotjar", "remote-com", "bitpanda", "getyourguide"]

GREENHOUSE += [
    "juspay", "cars24", "urbancompany", "pinelabs", "bharatpe", "khatabook", "unacademy", "vedantu",
    "coindcx", "zetwerk", "delhivery", "pharmeasy", "smallcase", "navi", "kreditbee", "moneyview",
    "policybazaar", "sprinklr", "chargebee", "clevertap", "druva", "hasura", "innovaccer", "moengage",
    "nutanix", "thoughtspot", "uniphore", "whatfix", "yellowai", "zenoti", "zscaler", "automattic",
    "doist", "buffer", "toggl", "hashicorp", "sourcegraph", "netlify", "flyio", "render", "grafanalabs",
    "cockroachlabs", "timescale", "planetscale", "clickhouse", "confluent", "snowflake", "fivetran",
    "dbtlabs", "airbyte", "singlestore", "starburst", "dremio", "motherduck", "yugabyte", "couchbase",
    "redis", "pingcap", "cloudera", "mixpanel", "amplitude", "segment", "braze", "gitlab", "zapier",
    "sumologic", "newrelic", "pagerduty", "fastly", "digitalocean", "linode", "contentful", "sanity",
    "hubspot", "zendesk", "freshdesk", "mural", "miro", "calendly", "typeform", "gumroad", "remote",
    "oyster", "papayaglobal", "multiplier", "toptal", "andela", "turing", "crossover", "x-team",
]
LEVER += [
    "swiggy", "zomato", "sharechat", "urbancompany", "cars24", "spinny", "bharatpe", "uni", "fampay",
    "cashfree", "groww", "slice", "navi", "jupiter", "zepto", "dunzo", "licious", "innovaccer",
    "freshworks", "zoho", "unacademy", "toptal", "kuku", "scaler", "newtonschool", "coding-ninjas",
    "geeksforgeeks", "hackerearth", "hackerrank", "leadsquared", "darwinbox", "keka", "razorpay",
    "pocketfm", "dailyhunt", "inmobi", "glance", "mpl", "winzo", "games24x7", "nazara",
]
ASHBY += [
    "clay", "hex", "mercor", "decagon", "harvey", "glean", "modal", "baseten", "temporal", "airtable",
    "benchling", "turing", "remote", "oyster", "rippling", "lattice", "gong", "neon", "motherduck",
    "vercel", "railway", "render", "fly", "resend", "cursor", "elevenlabs", "runway", "synthesia",
    "mistral", "huggingface", "weights-and-biases", "labelbox", "scale", "snorkel", "pinecone",
    "weaviate", "qdrant", "chroma", "langchain", "llamaindex", "crewai", "n8n", "zapier", "make",
]
SMARTRECRUITERS += ["Infosys", "WiproLimited", "Sapient", "Publicis", "Capgemini", "Accenture", "Cognizant"]
WORKABLE += ["turing", "toptal", "remote", "andela", "dataiku", "talend", "matillion", "hevo", "airbyte", "fivetran"]

COUNTRIES = [
    (r"india|bengaluru|bangalore|mumbai|delhi|gurgaon|gurugram|noida|hyderabad|pune|chennai|kolkata|ahmedabad|jaipur|kochi|cochin|chandigarh|indore|coimbatore|lucknow|nagpur|visakhapatnam|vizag|bhubaneswar|thiruvananthapuram|trivandrum|vadodara|baroda|surat|mysuru|mysore|mangaluru|mangalore|patna|bhopal|ranchi|guwahati|dehradun|nashik|vijayawada|madurai|goa|faridabad|ghaziabad|kanpur|raipur|jodhpur|udaipur|mohali|karnataka|maharashtra|tamil nadu|telangana|kerala|gujarat|rajasthan|uttar pradesh|west bengal|haryana|punjab|madhya pradesh|andhra pradesh|odisha|bihar|jharkhand|assam|uttarakhand|,\s*in$", "India"),
    (r"united states|\busa\b|\bu\.s\.|\bus\b|new york|san francisco|seattle|austin|boston|chicago|los angeles|california|texas|, ?(ny|ca|wa|tx|ma|il)\b", "United States"),
    (r"united kingdom|\buk\b|london|manchester|england|scotland|edinburgh", "United Kingdom"),
    (r"canada|toronto|vancouver|montreal|ottawa", "Canada"),
    (r"germany|berlin|munich|hamburg|frankfurt|deutschland", "Germany"),
    (r"france|paris", "France"),
    (r"netherlands|amsterdam", "Netherlands"),
    (r"spain|madrid|barcelona", "Spain"),
    (r"portugal|lisbon", "Portugal"),
    (r"ireland|dublin", "Ireland"),
    (r"poland|warsaw|krakow", "Poland"),
    (r"sweden|stockholm", "Sweden"),
    (r"switzerland|zurich", "Switzerland"),
    (r"italy|milan|rome", "Italy"),
    (r"singapore", "Singapore"),
    (r"australia|sydney|melbourne", "Australia"),
    (r"japan|tokyo", "Japan"),
    (r"china|beijing|shanghai", "China"),
    (r"united arab emirates|\buae\b|dubai|abu dhabi", "UAE"),
    (r"israel|tel aviv", "Israel"),
    (r"brazil|sao paulo|são paulo", "Brazil"),
    (r"mexico", "Mexico"),
    (r"nigeria|lagos", "Nigeria"),
    (r"kenya|nairobi", "Kenya"),
    (r"south africa|cape town", "South Africa"),
    (r"philippines|manila", "Philippines"),
    (r"indonesia|jakarta", "Indonesia"),
    (r"vietnam", "Vietnam"),
    (r"pakistan", "Pakistan"),
    (r"bangladesh|dhaka", "Bangladesh"),
    (r"sri lanka|colombo", "Sri Lanka"),
    (r"argentina", "Argentina"),
    (r"colombia|bogota", "Colombia"),
    (r"turkey|istanbul", "Turkey"),
    (r"egypt|cairo", "Egypt"),
    (r"romania|bucharest", "Romania"),
    (r"ukraine|kyiv", "Ukraine"),
    (r"south korea|seoul", "South Korea"),
]
COUNTRIES = [(re.compile(p, re.I), n) for p, n in COUNTRIES]

CATEGORIES = [
    ("Data & AI", r"\b(data|ml|machine learning|ai|analyst|analytics|scientist|nlp|llm)\b"),
    ("Design", r"\b(design|designer|ux|ui|creative|illustrat)\w*"),
    ("Product", r"\b(product manager|product owner|product ops|\bpm\b)"),
    ("Marketing", r"\b(marketing|seo|growth|content|brand|social media)\b"),
    ("Sales", r"\b(sales|account executive|business development|bdr|sdr|customer success)\b"),
    ("Finance", r"\b(finance|accountant|accounting|audit|tax|payroll)\b"),
    ("HR", r"\b(recruit\w*|talent|hr|people ops|human resources)\b"),
    ("Support", r"\b(support|helpdesk|customer service|technical support)\b"),
    ("Operations", r"\b(operations|ops|supply chain|logistics|admin|program manager)\b"),
    ("Engineering", r"\b(engineer\w*|developer|sde|swe|backend|frontend|front-end|back-end|full[- ]?stack|devops|sre|qa|software|programmer|android|ios|mobile)\b"),
]
CATEGORIES = [(n, re.compile(p, re.I)) for n, p in CATEGORIES]

RE_INTERN = re.compile(r"\b(intern|internship|interns|trainee|apprentice|co-?op|working student)\b", re.I)
RE_SENIOR = re.compile(r"\b(senior|sr\.?|lead|staff|principal|manager|head|director|vp|architect|distinguished)\b", re.I)
RE_ENTRY = re.compile(r"\b(fresher|freshers|entry[- ]level|junior|jr\.?|graduate|new grad|campus|early career|sde[- ]?1|sde i|software engineer i|engineer i|associate|level 1|0[- ]?1 ?years?|0 to 1)\b", re.I)
RE_ONETWO = re.compile(r"\b(1[- ]?2 ?years?|1 to 2 years?|2 years?|1\+ ?years?|sde[- ]?2|sde ii|engineer ii|software engineer ii|level 2)\b", re.I)

SEM: asyncio.Semaphore = None  # set in main


def now():
    return datetime.now(timezone.utc)


def parse_dt(v):
    if v in (None, "", 0):
        return None
    try:
        if isinstance(v, (int, float)):
            v = float(v)
            if v > 1e12:
                v /= 1000.0
            return datetime.fromtimestamp(v, tz=timezone.utc)
        s = str(v).strip()
        if s.isdigit():
            return parse_dt(int(s))
        s = s.replace("Z", "+00:00")
        if " " in s and "T" not in s:
            s = s.replace(" ", "T", 1)
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def level_of(title: str) -> str:
    t = title or ""
    if RE_INTERN.search(t):
        return "intern"
    if RE_SENIOR.search(t):
        return "senior"
    if RE_ENTRY.search(t):
        return "entry"
    if RE_ONETWO.search(t):
        return "1-2yrs"
    return "mid"


def category_of(title: str, tags=None) -> str:
    text = f"{title} {' '.join(tags or [])}"
    for name, rx in CATEGORIES:
        if rx.search(text):
            return name
    return "Other"


def country_of(loc: str, remote: bool) -> str:
    for rx, name in COUNTRIES:
        if rx.search(loc or ""):
            return name
    if remote or re.search(r"remote|worldwide|anywhere|global|emea|apac|latam", loc or "", re.I):
        return "Worldwide"
    return "Other"


NAMES = {}


def pretty(slug: str) -> str:
    if slug in NAMES:
        return NAMES[slug]
    return re.sub(r"[-_]+", " ", slug).strip().title()


def make_job(source, company, title, location, url, posted, remote=None, tags=None):
    title = (title or "").strip()
    url = (url or "").strip()
    posted_dt = parse_dt(posted)
    if not title or not url.startswith("http") or posted_dt is None:
        return None
    location = (location or "").strip() or "Not specified"
    is_remote = bool(remote) or bool(re.search(r"remote|wfh|work from home|anywhere", location + " " + title, re.I))
    tags = [str(t) for t in (tags or []) if t][:6]
    return {
        "id": hashlib.sha1(url.encode()).hexdigest()[:16],
        "title": title,
        "company": (company or "Unknown").strip(),
        "location": location,
        "country": country_of(location, is_remote),
        "remote": is_remote,
        "level": level_of(title),
        "category": category_of(title, tags),
        "source": source,
        "url": url,
        "posted": posted_dt.isoformat(),
        "tags": tags,
    }


async def get_json(client, url, params=None):
    async with SEM:
        for _ in range(2):
            try:
                r = await client.get(url, params=params)
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (404, 410):
                    return None
            except Exception:
                pass
            await asyncio.sleep(0.4)
    raise RuntimeError(f"failed: {url}")


# ---------------------------------------------------------------- ATS boards
async def greenhouse(client, slug):
    d = await get_json(client, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
    out = []
    for j in (d or {}).get("jobs", []):
        out.append(make_job("Greenhouse", pretty(slug), j.get("title"), (j.get("location") or {}).get("name"),
                            j.get("absolute_url"), j.get("updated_at") or j.get("first_published")))
    return out


async def lever(client, slug):
    d = await get_json(client, f"https://api.lever.co/v0/postings/{slug}", {"mode": "json"})
    out = []
    for j in d or []:
        cat = j.get("categories") or {}
        out.append(make_job("Lever", pretty(slug), j.get("text"), cat.get("location"),
                            j.get("applyUrl") or j.get("hostedUrl"), j.get("createdAt"),
                            remote=(j.get("workplaceType") == "remote"), tags=[cat.get("team")]))
    return out


async def ashby(client, slug):
    d = await get_json(client, f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    out = []
    for j in (d or {}).get("jobs", []):
        if j.get("isListed") is False:
            continue
        out.append(make_job("Ashby", pretty(slug), j.get("title"), j.get("location"),
                            j.get("applyUrl") or j.get("jobUrl"), j.get("publishedAt"),
                            remote=j.get("isRemote"), tags=[j.get("department"), j.get("team")]))
    return out


async def smartrecruiters(client, slug):
    d = await get_json(client, f"https://api.smartrecruiters.com/v1/companies/{slug}/postings", {"limit": 100})
    out = []
    for j in (d or {}).get("content", []):
        loc = j.get("location") or {}
        place = ", ".join(x for x in [loc.get("city"), loc.get("region"), (loc.get("country") or "").upper()] if x)
        out.append(make_job("SmartRecruiters", (j.get("company") or {}).get("name") or pretty(slug), j.get("name"), place,
                            f"https://jobs.smartrecruiters.com/{slug}/{j.get('id')}", j.get("releasedDate"),
                            remote=loc.get("remote")))
    return out


async def workable(client, slug):
    d = await get_json(client, f"https://apply.workable.com/api/v1/widget/accounts/{slug}", {"details": "true"})
    out = []
    for j in (d or {}).get("jobs", []):
        place = ", ".join(x for x in [j.get("city"), j.get("state"), j.get("country")] if x)
        out.append(make_job("Workable", (d or {}).get("name") or pretty(slug), j.get("title"), place,
                            j.get("url") or j.get("application_url"), j.get("published_on") or j.get("created_at"),
                            remote=j.get("telecommuting")))
    return out


# ---------------------------------------------------------------- open APIs
async def remotive(client):
    d = await get_json(client, "https://remotive.com/api/remote-jobs", {"limit": 300})
    return [make_job("Remotive", j.get("company_name"), j.get("title"), j.get("candidate_required_location") or "Remote",
                     j.get("url"), j.get("publication_date"), remote=True, tags=j.get("tags"))
            for j in (d or {}).get("jobs", [])]


async def arbeitnow(client):
    out = []
    for page in (1, 2, 3):
        d = await get_json(client, "https://www.arbeitnow.com/api/job-board-api", {"page": page})
        for j in (d or {}).get("data", []):
            out.append(make_job("Arbeitnow", j.get("company_name"), j.get("title"), j.get("location"),
                                j.get("url"), j.get("created_at"), remote=j.get("remote"), tags=j.get("tags")))
    return out


async def jobicy(client):
    d = await get_json(client, "https://jobicy.com/api/v2/remote-jobs", {"count": 100})
    return [make_job("Jobicy", j.get("companyName"), j.get("jobTitle"), j.get("jobGeo") or "Remote",
                     j.get("url"), j.get("pubDate"), remote=True, tags=j.get("jobIndustry"))
            for j in (d or {}).get("jobs", [])]


async def himalayas(client):
    out = []
    for offset in (0, 100, 200):
        d = await get_json(client, "https://himalayas.app/jobs/api", {"limit": 100, "offset": offset})
        for j in (d or {}).get("jobs", []):
            loc = ", ".join(j.get("locationRestrictions") or []) or "Remote"
            out.append(make_job("Himalayas", j.get("companyName"), j.get("title"), loc,
                                j.get("applicationLink") or j.get("guid"), j.get("pubDate"), remote=True,
                                tags=j.get("categories")))
    return out


async def remoteok(client):
    d = await get_json(client, "https://remoteok.com/api")
    out = []
    for j in (d or [])[1:]:
        if isinstance(j, dict):
            out.append(make_job("RemoteOK", j.get("company"), j.get("position"), j.get("location") or "Remote",
                                j.get("apply_url") or j.get("url"), j.get("epoch") or j.get("date"), remote=True,
                                tags=j.get("tags")))
    return out


async def themuse(client):
    out = []
    for page in (0, 1, 2, 3):
        d = await get_json(client, "https://www.themuse.com/api/public/jobs", {"page": page, "descending": "true"})
        for j in (d or {}).get("results", []):
            locs = ", ".join(l.get("name", "") for l in j.get("locations", []))
            out.append(make_job("The Muse", (j.get("company") or {}).get("name"), j.get("name"), locs,
                                (j.get("refs") or {}).get("landing_page"), j.get("publication_date"),
                                tags=[c.get("name") for c in j.get("categories", [])]))
    return out


# ---------------------------------------------------------------- optional crawler (Crawl4AI + Ollama)
def robots_ok(url: str) -> bool:
    try:
        base = re.match(r"(https?://[^/]+)", url).group(1)
        rp = RobotFileParser()
        rp.set_url(base + "/robots.txt")
        rp.read()
        return rp.can_fetch(UA, url)
    except Exception:
        return True


async def crawl_pages(client, pages, ollama_url, model):
    try:
        from crawl4ai import AsyncWebCrawler
    except ImportError:
        print("  crawl: crawl4ai not installed (pip install crawl4ai && crawl4ai-setup)")
        return []
    out = []
    async with AsyncWebCrawler() as crawler:
        for company, url in pages:
            if not await asyncio.to_thread(robots_ok, url):
                print(f"  crawl: robots.txt disallows {url}, skipped")
                continue
            try:
                res = await crawler.arun(url=url)
                md = (res.markdown or "")[:12000]
                if len(md) < 400 and re.search(r"sign in|log in|login", md, re.I):
                    print(f"  crawl: {url} needs login, skipped")
                    continue
                prompt = (
                    "Extract the job postings from this careers page. Return JSON only: "
                    '{"jobs":[{"title":"","location":"","url":"","posted":""}]}. '
                    "Use absolute or relative URLs exactly as in the page. Leave posted empty if unknown.\n\n" + md
                )
                r = await client.post(f"{ollama_url}/api/generate",
                                      json={"model": model, "prompt": prompt, "format": "json", "stream": False},
                                      timeout=180)
                data = json.loads(r.json().get("response", "{}"))
                for j in data.get("jobs", []):
                    out.append(make_job("Crawled", company, j.get("title"), j.get("location"),
                                        urljoin(url, j.get("url") or ""), j.get("posted") or now()))
            except Exception as e:
                print(f"  crawl: {url} failed: {e}")
    return out


# ---------------------------------------------------------------- orchestration
async def run_group(name, coros, labels=None):
    res = await asyncio.gather(*coros, return_exceptions=True)
    jobs, ok, counts = [], 0, {}
    for i, r in enumerate(res):
        label = labels[i] if labels else name
        if isinstance(r, Exception):
            counts[label] = -1
            continue
        ok += 1
        good = [j for j in r if j]
        counts[label] = len(good)
        jobs += good
    return name, jobs, (ok > 0 or not coros), counts


SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
  id TEXT PRIMARY KEY, title TEXT, company TEXT, location TEXT, country TEXT, remote INTEGER,
  level TEXT, category TEXT, source TEXT, url TEXT, posted TEXT, tags TEXT, first_seen TEXT);
CREATE INDEX IF NOT EXISTS ix_posted ON jobs(posted DESC);
CREATE INDEX IF NOT EXISTS ix_level ON jobs(level);
CREATE INDEX IF NOT EXISTS ix_country ON jobs(country, remote);
CREATE INDEX IF NOT EXISTS ix_company ON jobs(company);
"""


def save_sql(jobs, path="jobs.db"):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    stamp = now().isoformat()
    rows = [(j["id"], j["title"], j["company"], j["location"], j["country"], int(j["remote"]), j["level"],
             j["category"], j["source"], j["url"], j["posted"], json.dumps(j["tags"]), stamp) for j in jobs]
    db.executemany(
        """INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET title=excluded.title, company=excluded.company,
             location=excluded.location, country=excluded.country, remote=excluded.remote,
             level=excluded.level, category=excluded.category, source=excluded.source,
             url=excluded.url, posted=excluded.posted, tags=excluded.tags""", rows)
    db.execute("CREATE TEMP TABLE cur(id TEXT PRIMARY KEY)")
    db.executemany("INSERT OR IGNORE INTO cur VALUES(?)", [(j["id"],) for j in jobs])
    db.execute("DELETE FROM jobs WHERE id NOT IN (SELECT id FROM cur)")
    try:
        db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS jobs_fts USING fts5(title, company, location, content='jobs', content_rowid='rowid')")
        db.execute("INSERT INTO jobs_fts(jobs_fts) VALUES('rebuild')")
    except sqlite3.OperationalError:
        pass
    db.commit()
    db.close()


def run_sql(query):
    db = sqlite3.connect("file:jobs.db?mode=ro", uri=True)
    cur = db.execute(query)
    print(" | ".join(d[0] for d in cur.description or []))
    for row in cur.fetchmany(200):
        print(" | ".join(str(x)[:70] for x in row))


def load_companies():
    cfg = {"greenhouse": list(GREENHOUSE), "lever": list(LEVER), "ashby": list(ASHBY),
           "smartrecruiters": list(SMARTRECRUITERS), "workable": list(WORKABLE)}
    p = Path("companies.json")
    if p.exists():
        try:
            extra = json.loads(p.read_text())
            for k, v in extra.items():
                if k in cfg:
                    cfg[k] = sorted(set(cfg[k]) | set(v))
        except Exception as e:
            print("companies.json ignored:", e)
    return {k: list(dict.fromkeys(v)) for k, v in cfg.items()}


def load_pages():
    p = Path("careers_pages.txt")
    if not p.exists():
        return []
    rows = []
    for line in p.read_text().splitlines():
        if "|" in line and not line.strip().startswith("#"):
            c, u = [x.strip() for x in line.split("|", 1)]
            rows.append((c, u))
    return rows


async def sync_once(args):
    global SEM
    SEM = asyncio.Semaphore(args.concurrency)
    cfg = load_companies()
    started = time.time()
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": UA}, follow_redirects=True) as client:
        extra = []
        if not args.no_india:
            try:
                import india_sources
                fetchers = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby,
                            "smartrecruiters": smartrecruiters, "workable": workable}
                cfg = await india_sources.enrich(client, cfg, fetchers, NAMES, args)
                try:
                    import india_discovery_boost
                    yc_slugs = await india_discovery_boost.fetch_yc_india_slugs(client)
                    for board in ("greenhouse", "lever", "ashby", "smartrecruiters", "workable"):
                        merged_slugs = india_discovery_boost.expand_india_slugs(set(cfg.get(board, [])) | yc_slugs)
                        cfg[board] = sorted(merged_slugs)
                except Exception as e:
                    print("  india_discovery_boost warning:", e)
                extra = india_sources.api_groups(client, args, make_job)
            except ImportError:
                print("  india_sources.py not found, skipping India boost")
        groups = [
            run_group("Greenhouse", [greenhouse(client, s) for s in cfg["greenhouse"]], cfg["greenhouse"]),
            run_group("Lever", [lever(client, s) for s in cfg["lever"]], cfg["lever"]),
            run_group("Ashby", [ashby(client, s) for s in cfg["ashby"]], cfg["ashby"]),
            run_group("SmartRecruiters", [smartrecruiters(client, s) for s in cfg["smartrecruiters"]], cfg["smartrecruiters"]),
            run_group("Workable", [workable(client, s) for s in cfg["workable"]], cfg["workable"]),
            run_group("Remotive", [remotive(client)]),
            run_group("Arbeitnow", [arbeitnow(client)]),
            run_group("Jobicy", [jobicy(client)]),
            run_group("Himalayas", [himalayas(client)]),
            run_group("RemoteOK", [remoteok(client)]),
            run_group("The Muse", [themuse(client)]),
        ]
        if args.crawl:
            pages = load_pages()
            groups.append(run_group("Crawled", [crawl_pages(client, pages, args.ollama, args.model)] if pages else []))
        groups += [run_group(n, [c]) for n, c in extra]
        results = await asyncio.gather(*groups)

    cutoff = now() - timedelta(hours=args.hours)
    previous = {}
    if OUT.exists():
        try:
            for j in json.loads(OUT.read_text()).get("jobs", []):
                previous.setdefault(j["source"], []).append(j)
        except Exception:
            pass

    all_jobs, stats, slug_report = [], {}, {}
    for name, jobs, ok, counts in results:
        if not ok:  # source down: keep its previous jobs instead of wiping them
            jobs = previous.get(name, [])
        all_jobs += jobs
        stats[name] = len(jobs)
        slug_report[name] = counts

    ran = {r[0] for r in results}
    for keep in ("Adzuna", "Jooble", "JSearch"):
        if keep not in ran:
            all_jobs += previous.get(keep, [])
    from pipeline_cleaner import clean_and_dedupe
    fresh_raw = []
    for j in all_jobs:
        d = parse_dt(j["posted"])
        if d is None or d < cutoff or d > now() + timedelta(minutes=10):
            continue
        fresh_raw.append(j)
    unique = clean_and_dedupe(fresh_raw, region=args.region)

    payload = {"generated_at": now().isoformat(), "window_hours": args.hours, "count": len(unique),
               "sources": stats, "jobs": unique}
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    tmp.replace(OUT)
    save_sql(unique)
    dead = sorted(f"{g}:{b}" for g, c in slug_report.items() if len(c) > 1 for b, n in c.items() if n == 0)
    errs = sorted(f"{g}:{b}" for g, c in slug_report.items() if len(c) > 1 for b, n in c.items() if n < 0)
    Path("slug_report.json").write_text(json.dumps({"empty_or_dead": dead, "errors": errs, "counts": slug_report}, indent=1))
    print(f"  boards checked: {sum(len(c) for c in slug_report.values())}  empty/dead: {len(dead)}  errors: {len(errs)}  (see slug_report.json)")

    print(f"[{now().strftime('%H:%M:%S')}] {len(unique)} jobs in last {args.hours}h "
          f"({time.time() - started:.1f}s)  " + "  ".join(f"{k}:{v}" for k, v in stats.items() if v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=int, default=24, help="freshness window (default 24)")
    ap.add_argument("--loop", type=int, default=0, help="repeat every N seconds (0 = once)")
    ap.add_argument("--concurrency", type=int, default=40)
    ap.add_argument("--crawl", action="store_true", help="crawl careers_pages.txt with Crawl4AI + Ollama")
    ap.add_argument("--ollama", default="http://localhost:11434")
    ap.add_argument("--model", default="llama3.2")
    ap.add_argument("--region", choices=["india", "india-remote", "all"], default="all",
                    help="india-remote (default): India + worldwide-remote only; all: every country")
    ap.add_argument("--discover-batch", type=int, default=500, help="new companies to probe per run (default 500)")
    ap.add_argument("--no-india", action="store_true", help="skip company discovery + aggregator APIs")
    ap.add_argument("--api-interval", type=int, default=180, help="minutes between Adzuna/Jooble runs (default 180)")
    ap.add_argument("--sql", help="run a read-only SQL query against jobs.db and exit")
    args = ap.parse_args()
    if args.sql:
        run_sql(args.sql)
        return

    if not args.loop:
        asyncio.run(sync_once(args))
        return
    while True:
        try:
            asyncio.run(sync_once(args))
        except Exception as e:
            print("sync error:", e, file=sys.stderr)
        time.sleep(args.loop)


if __name__ == "__main__":
    main()


def _send_webhook_alerts(jobs):
    import os, json, urllib.request
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    discord_url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if not ((tg_token and tg_chat) or discord_url) or not jobs:
        return
    top = jobs[:8]
    lines = ["⚡ *UTO Jobs — Fresh Direct-ATS Roles*"]
    for j in top:
        lines.append(f"• {j.get('title','Role')} @ {j.get('company','Company')} ({j.get('location','Remote')}) -> {j.get('url','')}")
    msg = "\n".join(lines)
    try:
        if tg_token and tg_chat:
            req = urllib.request.Request(
                f"https://telegram.org{tg_token}/sendMessage",
                data=json.dumps({"chat_id": tg_chat, "text": msg}).encode(),
                headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(req, timeout=10)
        if discord_url:
            req = urllib.request.Request(
                discord_url,
                data=json.dumps({"content": msg[:1900]}).encode(),
                headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        print("Webhook alert warning:", e)

if __name__ == "__main__":
    try:
        import json; from pathlib import Path
        if Path("jobs.json").exists():
            _d = json.loads(Path("jobs.json").read_text(encoding="utf-8"))
            _send_webhook_alerts(_d if isinstance(_d, list) else _d.get("jobs", []))
    except Exception:
        pass

# --- MERGE EXTRA HIGH-SIGNAL FEEDS ---
try:
    import extra_feeds
    _extra = extra_feeds.fetch_extra_jobs()
    if _extra and Path("jobs.json").exists():
        import json
        _raw = json.loads(Path("jobs.json").read_text(encoding="utf-8"))
        _list = _raw["jobs"] if isinstance(_raw, dict) and "jobs" in _raw else (_raw if isinstance(_raw, list) else [])
        _seen = {j.get("url") for j in _list if j.get("url")}
        _added = 0
        for ej in _extra:
            if ej["url"] not in _seen:
                _list.append(ej)
                _seen.add(ej["url"])
                _added += 1
        if isinstance(_raw, dict) and "jobs" in _raw:
            _raw["jobs"] = _list
            Path("jobs.json").write_text(json.dumps(_raw, separators=(',', ':')), encoding="utf-8")
        else:
            Path("jobs.json").write_text(json.dumps(_list, separators=(',', ':')), encoding="utf-8")
        print(f"Merged {_added} extra jobs from WeWorkRemotely & WorkingNomads (Total: {len(_list)})")
except Exception as _e:
    print("extra_feeds hook warning:", _e)
