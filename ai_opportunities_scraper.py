#!/usr/bin/env python3
"""Phase 3: Verified AI Opportunities Scraper (strictly isolated to ai_jobs.json)."""
import concurrent.futures
import hashlib
import html
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from ledger_utils import is_recent, load_ledger, normalize_url, save_ledger_atomic

OUT_FILE = Path("ai_jobs.json")
LAST_GOOD_AI = Path("last_good/ai_jobs.json")
MIN_AI_JOBS = 50
MAX_AGE_DAYS = 30
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

# Verified ATS boards (checked against live endpoints)
GH_AI_BOARDS = [
    ("anthropic", "Anthropic", "Global"),
    ("scaleai", "Scale AI", "Global"),
    ("databricks", "Databricks", "Global"),
    ("togetherai", "Together AI", "Global"),
    ("gleanwork", "Glean", "Global"),
    ("snorkelai", "Snorkel AI", "Global"),
    ("invisible", "Invisible Technologies", "Global"),
    ("observeai", "Observe.AI", "India"),
]

LEVER_AI_BOARDS = [
]

ASHBY_AI_BOARDS = [
    ("openai", "OpenAI", "Global"),
    ("cognition", "Cognition (Devin)", "Global"),
    ("harvey", "Harvey AI", "Global"),
    ("replit", "Replit", "Global"),
    ("perplexity", "Perplexity AI", "Global"),
]

# A1: Standing Platforms shown in a dedicated Platforms section (no fake posted time, no unverified pay rates)
AI_PLATFORMS = [
    {"name": "Outlier (Scale AI)", "category": "Hourly RLHF & AI Training", "region": "India & Global", "url": "https://outlier.ai"},
    {"name": "Mercor", "category": "Hourly AI Evaluation & Domain Experts", "region": "India & Global", "url": "https://mercor.com"},
    {"name": "DataAnnotation", "category": "Coding, STEM & AI Response Rating", "region": "Global", "url": "https://dataannotation.tech"},
    {"name": "Turing", "category": "LLM Training & Remote AI Engineering", "region": "India & Global", "url": "https://turing.com"},
    {"name": "Alignerr (Labelbox)", "category": "Subject-Matter Expert RLHF", "region": "India & Global", "url": "https://alignerr.com"},
    {"name": "Stellar AI", "category": "Prompt & Reasoning Model Evaluation", "region": "Global", "url": "https://joinstellar.ai"},
    {"name": "Mindrift (Toloka)", "category": "Multilingual AI Tutoring & Evaluation", "region": "India & Global", "url": "https://mindrift.ai"},
    {"name": "TELUS Digital AI", "category": "Search Relevance & AI Data Collection", "region": "India & Global", "url": "https://telusdigital.com"},
    {"name": "Appen", "category": "Multilingual Voice & LLM Evaluation", "region": "India & Global", "url": "https://appen.com"},
    {"name": "Welocalize", "category": "Search Quality & AI Data Annotation", "region": "India & Global", "url": "https://welocalize.com"},
    {"name": "RWS TrainAI", "category": "Linguistic Testing & Data Validation", "region": "India & Global", "url": "https://rws.com"},
    {"name": "OneForma (Centific)", "category": "Indian Language & AI Data Projects", "region": "India & Global", "url": "https://oneforma.com"},
    {"name": "Soul AI", "category": "Indian & Global RLHF & Domain Training", "region": "India", "url": "https://soulhq.ai"},
    {"name": "Babel Audio", "category": "Conversational Voice Data (Hindi & English)", "region": "India & Global", "url": "https://babel.audio"},
    {"name": "Surge AI", "category": "Coding & Reasoning RLHF Evaluation", "region": "Global", "url": "https://surgehq.ai"},
    {"name": "Pareto.AI", "category": "Research Ops & AI Evaluation", "region": "Global", "url": "https://pareto.ai"},
    {"name": "Krutrim (Ola AI)", "category": "Indian Foundational Models & Cloud AI", "region": "India", "url": "https://olakrutrim.com"},
    {"name": "Sarvam AI", "category": "Sovereign Indian LLMs & Voice AI", "region": "India", "url": "https://sarvam.ai"},
    {"name": "BharatGen (IIT Bombay)", "category": "Multimodal Indic LLM Research", "region": "India", "url": "https://bharatgen.tech"},
    {"name": "Gnani.ai", "category": "Conversational Voice & Indic Speech AI", "region": "India", "url": "https://gnani.ai"},
    {"name": "CoRover.ai (BharatGPT)", "category": "Enterprise Conversational AI", "region": "India", "url": "https://corover.ai"},
    {"name": "Haptik (Jio)", "category": "Agentic Customer Support AI", "region": "India", "url": "https://haptik.ai"},
    {"name": "Qure.ai", "category": "Medical Imaging Deep Learning AI", "region": "India", "url": "https://qure.ai"},
    {"name": "iMerit", "category": "Enterprise Data Annotation & RLHF", "region": "India", "url": "https://imerit.net"},
    {"name": "TaskUs India", "category": "AI Operations & Safety Specialists", "region": "India", "url": "https://taskus.com"},
]

INDIA_RX = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|gurgaon|chennai|kolkata|ahmedabad|jaipur|indore|mohali|lucknow)\b", re.I)

def fetch_json(url: str, timeout: int = 12):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="ignore"))

def clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(str(s or ""))).strip()

def make_id(nu: str) -> str:
    return "ai_" + hashlib.md5(nu.encode()).hexdigest()[:14]

def classify_job(title: str, company: str, loc: str, default_region: str, source: str) -> dict:
    is_india = default_region == "India" or bool(INDIA_RX.search(f"{loc} {title}"))
    is_hourly = bool(re.search(r"\b(hourly|trainer|rlhf|annotat|evaluat|tutor|rater|data label)\b", title, re.I))
    track = "Hourly RLHF" if is_hourly else ("India AI Lab" if is_india else "Frontier AI & MLOps")
    return {
        "country": "India" if is_india else "Global",
        "ai_track": track,
        "remote": "remote" in f"{loc} {title}".lower(),
        "level": "intern" if re.search(r"\bintern\b", title, re.I) else ("senior" if re.search(r"\b(senior|staff|lead|principal)\b", title, re.I) else "mid"),
        "tags": ["AI", track] + (["India"] if is_india else []),
        "source": source,
    }

def probe_board(ats: str, slug: str, company: str, region: str) -> tuple:
    out = []
    if ats == "Greenhouse":
        api_url = "https://boards-api.greenhouse.io/v1/boards/" + slug + "/jobs"
        try:
            data = fetch_json(api_url)
            for j in data.get("jobs", []):
                title = clean(j.get("title"))
                url = (j.get("absolute_url") or "").strip()
                nu = normalize_url(url)
                if not title or not nu:
                    continue
                loc = clean((j.get("location") or {}).get("name") or "Remote")
                # T3: use first_published when available, never fake now when missing
                posted = str(j.get("first_published") or "").strip()
                meta = classify_job(title, company, loc, region, "Greenhouse ATS")
                out.append({"id": make_id(nu), "title": title, "company": company, "location": loc, "url": url, "posted": posted, "direct_ats": True, **meta})
            return (company, ats, api_url, len(out), "OK", out)
        except Exception as e:
            return (company, ats, api_url, 0, f"ERR:{type(e).__name__}", [])

    if ats == "Lever":
        api_url = "https://api.lever.co/v0/postings/" + slug + "?mode=json"
        try:
            data = fetch_json(api_url)
            for j in (data if isinstance(data, list) else []):
                title = clean(j.get("text"))
                url = (j.get("hostedUrl") or "").strip()
                nu = normalize_url(url)
                if not title or not nu:
                    continue
                loc = clean((j.get("categories") or {}).get("location") or "Remote")
                ts_ms = j.get("createdAt")
                posted = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts_ms else ""
                meta = classify_job(title, company, loc, region, "Lever ATS")
                out.append({"id": make_id(nu), "title": title, "company": company, "location": loc, "url": url, "posted": posted, "direct_ats": True, **meta})
            return (company, ats, api_url, len(out), "OK", out)
        except Exception as e:
            return (company, ats, api_url, 0, f"ERR:{type(e).__name__}", [])

    if ats == "Ashby":
        api_url = "https://api.ashbyhq.com/posting-api/job-board/" + slug
        try:
            data = fetch_json(api_url)
            for j in data.get("jobs", []):
                title = clean(j.get("title"))
                url = (j.get("jobUrl") or j.get("applyUrl") or "").strip()
                nu = normalize_url(url)
                if not title or not nu:
                    continue
                loc = clean(j.get("location") or "Remote")
                posted = str(j.get("publishedAt") or "").strip()
                meta = classify_job(title, company, loc, region, "Ashby ATS")
                meta["remote"] = bool(j.get("isRemote")) or meta["remote"]
                out.append({"id": make_id(nu), "title": title, "company": company, "location": loc, "url": url, "posted": posted, "direct_ats": True, **meta})
            return (company, ats, api_url, len(out), "OK", out)
        except Exception as e:
            return (company, ats, api_url, 0, f"ERR:{type(e).__name__}", [])

    return (company, ats, "", 0, "SKIP", [])

def main():
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ledger = load_ledger()
    tasks = [("Greenhouse", s, c, r) for s, c, r in GH_AI_BOARDS] + [("Lever", s, c, r) for s, c, r in LEVER_AI_BOARDS] + [("Ashby", s, c, r) for s, c, r in ASHBY_AI_BOARDS]

    table_rows = []
    dedup = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        futs = [pool.submit(probe_board, ats, s, c, r) for ats, s, c, r in tasks]
        for fut in futs:
            try:
                company, ats, api_url, cnt, status, jobs = fut.result(timeout=20)
                table_rows.append((company, ats, api_url, cnt, status))
                for j in jobs:
                    nu = normalize_url(j["url"])
                    if nu not in ledger:
                        ledger[nu] = j["posted"] or now_iso
                    j["first_seen"] = ledger[nu]
                    j["discovered_at"] = ledger[nu]
                    dedup[nu] = j
            except Exception as exc:
                table_rows.append(("unknown", "unknown", "", 0, f"TIMEOUT:{type(exc).__name__}"))

    items = sorted((j for j in dedup.values() if is_recent(j, MAX_AGE_DAYS * 24)), key=lambda x: str(x.get("posted") or x.get("first_seen") or ""), reverse=True)

    print("\n| Company | ATS | Verified API URL | Jobs | Status |")
    print("|---|---|---|---|---|")
    for row in sorted(table_rows, key=lambda r: r[3], reverse=True):
        print(f"| {row[0]} | {row[1]} | {row[2]} | {row[3]} | {row[4]} |")

    if len(items) < MIN_AI_JOBS:
        raise SystemExit(f"GUARD BLOCKED: Only {len(items)} AI jobs (< {MIN_AI_JOBS}). Keeping previous ai_jobs.json.")

    payload = {
        "updated_at": now_iso,
        "total": len(items),
        "hourly_count": sum(1 for x in items if x.get("ai_track") == "Hourly RLHF"),
        "india_ai_count": sum(1 for x in items if x.get("country") == "India"),
        "platforms": AI_PLATFORMS,
        "jobs": items,
    }
    tmp = OUT_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, OUT_FILE)
    LAST_GOOD_AI.parent.mkdir(exist_ok=True)
    LAST_GOOD_AI.write_bytes(OUT_FILE.read_bytes())
    save_ledger_atomic(ledger)
    print(f"\nAI_JOBS SAVED: {len(items)} real jobs + {len(AI_PLATFORMS)} verified platforms")

if __name__ == "__main__":
    main()
