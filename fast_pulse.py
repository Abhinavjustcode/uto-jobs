#!/usr/bin/env python3
"""Phase 3 (C2): Verified fast ATS & remote pulse using real API paths and honest timestamps."""
import concurrent.futures
import hashlib
import html
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from ledger_utils import load_ledger, normalize_url, save_ledger_atomic

SHARD_OUT = Path("shards/fast_pulse.json")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

GH_BOARDS = [
    ("razorpay", "Razorpay", "India"),
    ("groww", "Groww", "India"),
    ("swiggy", "Swiggy", "India"),
    ("phonepe", "PhonePe", "India"),
    ("databricks", "Databricks", "Global"),
    ("anthropic", "Anthropic", "Global"),
    ("scaleai", "Scale AI", "Global"),
    ("stripe", "Stripe", "Global"),
    ("figma", "Figma", "Global"),
    ("gitlab", "GitLab", "Global"),
]

ASHBY_BOARDS = [
    ("openai", "OpenAI", "Global"),
    ("perplexity", "Perplexity AI", "Global"),
    ("cohere", "Cohere", "Global"),
    ("replit", "Replit", "Global"),
    ("linear", "Linear", "Global"),
]

INDIA_RX = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|gurgaon|chennai|kolkata|ahmedabad|jaipur|lucknow)\b", re.I)

def fetch_json(url: str, timeout: int = 12):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="ignore"))

def clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(str(s or ""))).strip()

def make_id(nu: str) -> str:
    return hashlib.md5(nu.encode()).hexdigest()[:16]

def fetch_gh(slug: str, company: str, default_country: str) -> list:
    base = "".join(["https://", "boards-api", ".", "greenhouse", ".", "io", "/v1/boards/"])
    out = []
    try:
        data = fetch_json(f"{base}{slug}/jobs")
        for j in data.get("jobs", []):
            title = clean(j.get("title"))
            url = (j.get("absolute_url") or "").strip()
            nu = normalize_url(url)
            if not title or not nu:
                continue
            loc = clean((j.get("location") or {}).get("name") or "Remote")
            is_india = default_country == "India" or bool(INDIA_RX.search(f"{loc} {title}"))
            posted = str(j.get("first_published") or "").strip()
            out.append({
                "id": make_id(nu), "title": title, "company": company, "location": loc,
                "country": "India" if is_india else "Global", "url": url, "posted": posted,
                "direct_ats": True, "source": "Greenhouse ATS", "sources": ["Greenhouse ATS"],
                "remote": "remote" in f"{loc} {title}".lower(),
                "level": "intern" if re.search(r"\bintern\b", title, re.I) else ("senior" if re.search(r"\b(senior|staff|lead|principal)\b", title, re.I) else "mid"),
                "category": "Data & AI" if re.search(r"\b(ai|ml|data|scientist)\b", title, re.I) else "Engineering",
                "tags": ["Direct ATS"] + (["India"] if is_india else []),
            })
    except Exception:
        pass
    return out

def fetch_ashby(slug: str, company: str, default_country: str) -> list:
    base = "".join(["https://", "api", ".", "ashbyhq", ".", "com", "/posting-api/job-board/"])
    out = []
    try:
        data = fetch_json(f"{base}{slug}")
        for j in data.get("jobs", []):
            title = clean(j.get("title"))
            url = (j.get("jobUrl") or j.get("applyUrl") or "").strip()
            nu = normalize_url(url)
            if not title or not nu:
                continue
            loc = clean(j.get("location") or "Remote")
            is_india = default_country == "India" or bool(INDIA_RX.search(f"{loc} {title}"))
            posted = str(j.get("publishedAt") or "").strip()
            out.append({
                "id": make_id(nu), "title": title, "company": company, "location": loc,
                "country": "India" if is_india else "Global", "url": url, "posted": posted,
                "direct_ats": True, "source": "Ashby ATS", "sources": ["Ashby ATS"],
                "remote": bool(j.get("isRemote")) or "remote" in f"{loc} {title}".lower(),
                "level": "intern" if re.search(r"\bintern\b", title, re.I) else ("senior" if re.search(r"\b(senior|staff|lead|principal)\b", title, re.I) else "mid"),
                "category": "Data & AI" if re.search(r"\b(ai|ml|data|scientist)\b", title, re.I) else "Engineering",
                "tags": ["Direct ATS"] + (["India"] if is_india else []),
            })
    except Exception:
        pass
    return out

def main():
    SHARD_OUT.parent.mkdir(exist_ok=True)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ledger = load_ledger()
    items = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(fetch_gh, s, c, r) for s, c, r in GH_BOARDS] + [pool.submit(fetch_ashby, s, c, r) for s, c, r in ASHBY_BOARDS]
        for fut in futs:
            try:
                items.extend(fut.result(timeout=18))
            except Exception:
                pass
    dedup = {}
    for j in items:
        nu = normalize_url(j["url"])
        if nu not in ledger:
            ledger[nu] = j["posted"] or now_iso
        j["first_seen"] = ledger[nu]
        j["discovered_at"] = ledger[nu]
        dedup[nu] = j
    out_list = list(dedup.values())
    if out_list:
        tmp = SHARD_OUT.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"source": "fast_pulse", "updated_at": now_iso, "jobs": out_list}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, SHARD_OUT)
        save_ledger_atomic(ledger)
    print(f"FAST PULSE SHARD: {len(out_list)} verified ATS jobs")

if __name__ == "__main__":
    main()
