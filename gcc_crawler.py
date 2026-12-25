#!/usr/bin/env python3
"""India internships straight from GCC career portals (Workday, Amazon, SmartRecruiters).

`--probe` finds which Workday boards answer and saves them to gcc_registry.json.
A normal run writes matching internships to jobs.json in the current directory, once an hour.
"""
import json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
REGISTRY = HERE / "gcc_registry.json"
INDIA_WID = "c4f78be1a8f14da0ab49ce1162348a5e"  # Workday's shared id for the country India
UA = {"User-Agent": "Mozilla/5.0 (compatible; UTOJobs/1.0; +https://github.com/Abhinavjustcode/uto-jobs)", "Accept": "application/json"}
INTERN_RX = re.compile(r"\b(intern|interns|internship|trainee|apprentice(ship)?)\b", re.I)
INDIA_RX = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|pune|chennai|mumbai|gurugram|gurgaon|noida|delhi|coimbatore|kochi|kolkata)\b", re.I)

# company: (tenant, data centre, site) guesses; the probe keeps only those that answer.
CANDIDATES = {
    "Nvidia": [("nvidia", 5, "NVIDIAExternalCareerSite")],
    "Salesforce": [("salesforce", 12, "External_Career_Site")],
    "Adobe": [("adobe", 5, "external_experienced"), ("adobe", 5, "external_university")],
    "Target": [("target", 5, "targetcareers")],
    "Walmart Global Tech": [("walmart", 5, "WalmartExternal")],
    "Mastercard": [("mastercard", 1, "CorporateCareers"), ("mastercard", 1, "Campus")],
    "PayPal": [("paypal", 1, "jobs")],
    "Intel": [("intel", 1, "External")],
    "Micron": [("micron", 1, "External")],
    "Broadcom": [("broadcom", 1, "External_Career")],
    "Applied Materials": [("amat", 1, "External")],
    "BlackRock": [("blackrock", 1, "BlackRock_Professional")],
    "AstraZeneca": [("astrazeneca", 3, "Careers")],
    "Pfizer": [("pfizer", 1, "PfizerCareers")],
    "GSK": [("gsk", 5, "GSKCareers")],
    "Novartis": [("novartis", 3, "Novartis_Careers")],
    "Sanofi": [("sanofi", 3, "SanofiCareers"), ("sanofi", 3, "StudentPrograms")],
    "Bristol Myers Squibb": [("bristolmyerssquibb", 5, "BMS")],
    "Boeing": [("boeing", 1, "EXTERNAL_CAREERS")],
    "Lowe's": [("lowes", 5, "LWS_External_CS")],
    "State Street": [("statestreet", 1, "Global")],
    "Morgan Stanley": [("ms", 5, "External")],
    "Wells Fargo": [("wf", 1, "WellsFargoJobs")],
    "Citi": [("citi", 5, "2")],
    "Dell": [("dell", 1, "External")],
    "Cisco": [("cisco", 5, "Cisco_Careers")],
    "Maersk": [("maersk", 3, "Maersk_Careers")],
    "Fiserv": [("fiserv", 5, "EXT")],
    "Chubb": [("chubb", 5, "ChubbCareers")],
    "Warner Bros Discovery": [("warnerbros", 5, "global")],
    "Marvell": [("marvell", 1, "MarvellCareers")],
    "Cadence": [("cadence", 1, "External_Careers")],
    "Shell": [("shell", 3, "ShellCareers")],
    "Unilever": [("unilever", 3, "Unilever_Experienced_Professionals"), ("unilever", 3, "Unilever_Early_Careers")],
    "Siemens Healthineers": [("onehealthineers", 3, "SHSJB")],
}


def wd_query(tenant, dc, site, offset=0):
    """-> (postings, india_facet_worked) or None if the board does not answer."""
    url = f"https://{tenant}.wd{dc}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    for facets, text in (({"locationCountry": [INDIA_WID]}, "intern"), ({}, "intern India")):
        r = requests.post(url, json={"appliedFacets": facets, "limit": 20, "offset": offset, "searchText": text}, headers=UA, timeout=12)
        if r.status_code == 200:
            return r.json().get("jobPostings", []), bool(facets)
    return None


def days_ago(text):
    t = (text or "").lower()
    if "today" in t:
        return 0
    if "yesterday" in t:
        return 1
    m = re.search(r"(\d+)\+? days? ago", t)
    return int(m.group(1)) if m and "+" not in t else None


def job(company, title, location, url, posted):
    return {"title": title.strip(), "company": company, "location": location, "country": "India",
            "url": url, "posted": posted, "level": "intern", "direct_ats": True,
            "category": "Engineering", "remote": "remote" in location.lower(),
            "source": "GCC Careers", "sources": ["GCC Careers"], "tags": ["GCC", "India", "Internship"]}


def from_workday(item):
    company, (tenant, dc, site) = item
    out = []
    for offset in (0, 20, 40):
        res = wd_query(tenant, dc, site, offset)
        if not res:
            break
        postings, by_country = res
        for p in postings:
            title, loc, path = p.get("title", ""), p.get("locationsText", ""), p.get("externalPath", "")
            age = days_ago(p.get("postedOn"))
            if not path or age is None or not INTERN_RX.search(title):
                continue
            if not (by_country or INDIA_RX.search(f"{loc} {path}")):
                continue
            if not INDIA_RX.search(loc):
                loc = "India"
            day = (datetime.now(timezone.utc) - timedelta(days=age)).strftime("%Y-%m-%dT00:00:00Z")
            out.append(job(company, title, loc, f"https://{tenant}.wd{dc}.myworkdayjobs.com/{site}{path}", day))
        if len(postings) < 20:
            break
    return out


def from_amazon(_):
    r = requests.get("https://www.amazon.jobs/en/search.json", params={"base_query": "intern", "normalized_country_code[]": "IND", "result_limit": 100, "sort": "recent"}, headers=UA, timeout=15)
    r.raise_for_status()
    out = []
    for p in r.json().get("jobs", []):
        # Check the country on every posting: a filter the site ignores must not let other countries in.
        if p.get("country_code") != "IND" or not INTERN_RX.search(p.get("title", "")):
            continue
        try:
            day = datetime.strptime(" ".join(p["posted_date"].split()), "%B %d, %Y").strftime("%Y-%m-%dT00:00:00Z")
        except (KeyError, ValueError):
            continue
        out.append(job("Amazon", p["title"], p.get("normalized_location") or "India", "https://www.amazon.jobs" + p.get("job_path", ""), day))
    return out


def from_smartrecruiters(item):
    company, slug = item
    r = requests.get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings", params={"q": "intern", "country": "in", "limit": 100}, headers=UA, timeout=15)
    r.raise_for_status()
    return [job(company, p["name"], f"{(p.get('location') or {}).get('city') or 'India'}, India",
                f"https://jobs.smartrecruiters.com/{slug}/{p['id']}", p.get("releasedDate", ""))
            for p in r.json().get("content", []) if INTERN_RX.search(p.get("name", ""))]


def safe(fn, item, label):
    try:
        found = fn(item)
        print(f"  {label}: {len(found)}")
        return found
    except Exception as exc:
        print(f"  {label}: {type(exc).__name__}")
        return []


def probe():
    def one(entry):
        company, guesses = entry
        for g in guesses:
            try:
                if wd_query(*g):
                    return company, list(g)
            except Exception:
                pass
        return company, None
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(one, CANDIDATES.items()))
    # A portal that skips one check is not dropped: keep what answered before.
    before = json.loads(REGISTRY.read_text())["workday"] if REGISTRY.exists() else {}
    ok = {**before, **{c: g for c, g in results if g}}
    REGISTRY.write_text(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(), "workday": ok, "no_answer": [c for c, _ in results if c not in ok]}, indent=2) + "\n")
    print(f"{len(ok)}/{len(CANDIDATES)} Workday boards answered")


def crawl():
    boards = json.loads(REGISTRY.read_text())["workday"] if REGISTRY.exists() else {}
    jobs = safe(from_amazon, None, "Amazon")
    jobs += safe(from_smartrecruiters, ("Bosch", "BoschGroup"), "Bosch")
    jobs += safe(from_smartrecruiters, ("Visa", "Visa"), "Visa")
    with ThreadPoolExecutor(8) as pool:
        for found in pool.map(lambda it: safe(from_workday, it, it[0]), boards.items()):
            jobs += found
    Path("jobs.json").write_text(json.dumps({"jobs": jobs}))
    print(f"GCC internships: {len(jobs)}")


if __name__ == "__main__":
    if "--probe" in sys.argv:
        probe()
        crawl()
        Path("gcc_found.json").write_text(Path("jobs.json").read_text())
    elif "--always" in sys.argv or datetime.now(timezone.utc).minute < 8:
        # Once an hour is enough for company career portals; earlier finds stay in jobs.json.
        crawl()
