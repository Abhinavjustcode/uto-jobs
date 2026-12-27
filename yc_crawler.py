#!/usr/bin/env python3
"""Openings from the own career boards (Greenhouse, Lever, Ashby) of YC's top companies.

`--probe` finds each company's board and saves it to yc_registry.json.
A normal run writes openings from the last 48 hours to jobs.json, once an hour.
"""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

REGISTRY = Path(__file__).resolve().parent / "yc_registry.json"
# Boards linked from the licensed GitHub lists. From these only India openings and early-career roles are kept.
HARVESTED = Path(__file__).resolve().parent / "ats_boards.json"
EARLY_RX = re.compile(r"\b(intern|internship|trainee|apprentice|new grad|graduate|entry[- ]level|fresher)\b", re.I)
# Junior-engineer / data-analyst roles are also wanted; from harvested boards
# they are kept when India-based or remote, so global senior noise stays out.
JUNIOR_DA_RX = re.compile(r"\b(junior|jr\.?|associate software|associate engineer|data analyst|business analyst)\b", re.I)
UA = {"User-Agent": "Mozilla/5.0 (compatible; UTOJobs/1.0; +https://github.com/Abhinavjustcode/uto-jobs)"}
INDIA_RX = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|pune|chennai|mumbai|gurugram|gurgaon|noida|delhi|lucknow)\b", re.I)
# Short everyday names (Atlas, Zip, Giga, Slash...) are left out: their board address could belong to someone else.
COMPANIES = """OpenAI Stripe Kalshi Whatnot Rippling Deel Helion_Energy Supabase Stoke_Space Replit Gusto Legora Flock_Safety Flexport
Benchling Faire Zepto Vanta AfterQuery Checkr Astranis Hightouch Angle_Health Podium Starcloud Solugen Onebrief TRM_Labs
Hubble_Network Eight_Sleep Model_ML May_Mobility PostHog Tractian Deepgram HappyRobot Alpaca Substack Reducto OneChronos
Firecrawl BioRender Juicebox Candid_Health Taktile Rescale Tennr AssemblyAI Infisical Canary_Technologies Encord Greptile
Astro_Mechanica Ollama Aspora David_AI RevenueCat Nabla_Bio Stepful Vapi Bland_AI Heart_Aerospace Mintlify Sygaldry_Technologies
Diode_Computers Solve_Intelligence Atum_Works""".split()


def get(url):
    r = requests.get(url, headers=UA, timeout=12)
    return r.json() if r.status_code == 200 else None


def iso(value):
    try:
        if isinstance(value, (int, float)):
            d = datetime.fromtimestamp(value / 1000, timezone.utc)
        else:
            d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, OverflowError, OSError):
        return ""


def listings(kind, slug):
    """-> [(title, location, url, posted)] or None if there is no such board."""
    if kind == "ashby":
        d = get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
        return None if d is None else [(j.get("title"), j.get("location"), j.get("jobUrl"), iso(j.get("publishedAt"))) for j in d.get("jobs", [])]
    if kind == "greenhouse":
        d = get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
        return None if d is None else [(j.get("title"), (j.get("location") or {}).get("name"), j.get("absolute_url"), iso(j.get("first_published"))) for j in d.get("jobs", [])]
    if kind == "workable":
        d = get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true")
        return None if d is None else [(j.get("title"),
                                         " ".join(x for x in [(j.get("location") or {}).get("city"),
                                                              (j.get("location") or {}).get("country")] if x),
                                         j.get("url"), iso(j.get("published_on") or j.get("created_at")))
                                        for j in d.get("jobs", [])]
    if kind == "smartrecruiters":
        d = get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100")
        return None if d is None else [(j.get("name"),
                                         " ".join(x for x in [(j.get("location") or {}).get("city"),
                                                              (j.get("location") or {}).get("country")] if x),
                                         f"https://jobs.smartrecruiters.com/{slug}/{j.get('id')}",
                                         iso(j.get("releasedDate")))
                                        for j in d.get("content", [])]
    d = get(f"https://api.lever.co/v0/postings/{slug}?mode=json")
    return None if not isinstance(d, list) else [(j.get("text"), (j.get("categories") or {}).get("location"), j.get("hostedUrl"), iso(j.get("createdAt"))) for j in d]


def probe():
    def one(raw):
        name = raw.replace("_", " ")
        slugs = dict.fromkeys([raw.replace("_", "").lower(), raw.replace("_", "-").lower()])
        for kind in ("ashby", "greenhouse", "lever"):
            for slug in slugs:
                try:
                    if listings(kind, slug):
                        return name, [kind, slug]
                except Exception:
                    pass
        return name, None
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(one, COMPANIES))
    before = json.loads(REGISTRY.read_text())["boards"] if REGISTRY.exists() else {}
    boards = {**before, **{n: b for n, b in results if b}}
    REGISTRY.write_text(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(), "boards": boards,
                                    "no_board_found": [n for n, _ in results if n not in boards]}, indent=1) + "\n")
    print(f"{len(boards)}/{len(COMPANIES)} company boards found")


def crawl():
    boards = json.loads(REGISTRY.read_text())["boards"] if REGISTRY.exists() else {}
    # Same retention windows as run_pipeline.py: intern/early-career and
    # junior/data-analyst roles stay 10 days, other jobs 3 days. The old
    # flat 48h gate here threw away most board internships before the
    # pipeline ever saw them (measured: 6 kept at 48h vs 232 at 10d/3d).
    now = datetime.now(timezone.utc)
    since_early = (now - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    since_other = (now - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def fresh(title, posted):
        if EARLY_RX.search(title) or JUNIOR_DA_RX.search(title):
            return posted >= since_early
        return posted >= since_other

    def one(entry):
        company, (kind, slug) = entry
        try:
            rows = listings(kind, slug) or []
        except Exception:
            return []
        return [{"title": t.strip(), "company": company, "location": loc or "Not stated",
                 "country": "India" if INDIA_RX.search(loc or "") else "Global", "url": url, "posted": posted,
                 "direct_ats": True, "category": "Engineering", "remote": "remote" in (loc or "").lower(),
                 "source": "Company Careers", "sources": ["Company Careers"], "tags": ["YC list"]}
                for t, loc, url, posted in rows if t and url and posted and fresh(t, posted)]

    with ThreadPoolExecutor(6) as pool:
        jobs = [j for found in pool.map(one, boards.items()) for j in found]
    harvested = json.loads(HARVESTED.read_text())["boards"] if HARVESTED.exists() else []
    known = {slug.lower() for _, slug in boards.values()}
    extra = [(slug.replace("-", " ").title(), (kind, slug)) for kind, slug in harvested if slug not in known]
    with ThreadPoolExecutor(24) as pool:
        for found in pool.map(one, extra):
            jobs += [dict(j, tags=["GitHub list"]) for j in found
                     if j["country"] == "India" or EARLY_RX.search(j["title"])
                     or (JUNIOR_DA_RX.search(j["title"]) and j["remote"])]
    Path("jobs.json").write_text(json.dumps({"jobs": jobs}))
    print(f"company boards: {len(jobs)} openings (intern/early 10d, other 3d)")


if __name__ == "__main__":
    if "--probe" in sys.argv:
        probe()
    elif datetime.now(timezone.utc).minute < 8:
        crawl()
