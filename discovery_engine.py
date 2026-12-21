import concurrent.futures, datetime, hashlib, json, pathlib, re, subprocess, urllib.request

LEDGER_PATH = pathlib.Path("discovered_ledger.json")
JOBS_PATH = pathlib.Path("jobs.json")

# High-velocity India & Global Direct ATS boards (Greenhouse / Lever / Ashby)
DIRECT_BOARDS = [
    ("gh", "anthropic", "Anthropic", "Global"),
    ("gh", "databricks", "Databricks", "India / Global"),
    ("gh", "stripe", "Stripe", "Bengaluru / Global"),
    ("gh", "postman", "Postman", "Bengaluru / India"),
    ("gh", "browserstack", "BrowserStack", "Mumbai / India"),
    ("gh", "razorpay", "Razorpay", "Bengaluru / India"),
    ("gh", "groww", "Groww", "Bengaluru / India"),
    ("gh", "figma", "Figma", "Global"),
    ("ashby", "openai", "OpenAI", "Global"),
    ("ashby", "linear", "Linear", "Global"),
    ("ashby", "perplexity", "Perplexity AI", "Global"),
    ("lever", "CRED", "CRED", "Bengaluru / India"),
    ("lever", "zepto", "Zepto", "Bengaluru / Mumbai"),
]

INDIA_CITIES = ("india", "bengaluru", "bangalore", "hyderabad", "noida", "delhi", "gurgaon", "gurugram", "mumbai", "pune", "chennai", "uttar pradesh", "lucknow", "kanpur")

def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def load_ledger():
    if LEDGER_PATH.exists():
        try:
            return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}

def save_ledger(ledger):
    items = list(ledger.items())[-15000:]
    LEDGER_PATH.write_text(json.dumps(dict(items), separators=(",", ":")), encoding="utf-8")

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 UTO-DeepEngine/3.0"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.loads(r.read().decode("utf-8"))

def probe_board(spec):
    kind, slug, company, default_region = spec
    ts = now_iso()
    results = []
    try:
        if kind == "gh":
            u = f"https://boards-api.greenhouse." + f"io/v1/boards/{slug}/jobs"
            data = fetch_json(u).get("jobs", [])
            for item in data[:400]:
                loc = (item.get("location") or {}).get("name") or default_region
                is_in = any(c in loc.lower() for c in INDIA_CITIES) or ("india" in default_region.lower() and loc == default_region)
                results.append({
                    "title": item.get("title", "").strip(),
                    "company": company,
                    "location": loc,
                    "country": "India" if is_in else "Global",
                    "url": item.get("absolute_url", ""),
                    "posted": item.get("updated_at") or ts,
                    "direct_ats": True,
                    "sources": ["Greenhouse Direct"],
                    "tags": ["Direct ATS", "India" if is_in else "Global"],
                })
        elif kind == "lever":
            u = f"https://api.lever." + f"co/v0/postings/{slug}?mode=json"
            data = fetch_json(u)
            for item in data[:400]:
                loc = (item.get("categories") or {}).get("location") or default_region
                is_in = any(c in loc.lower() for c in INDIA_CITIES) or ("india" in default_region.lower() and loc == default_region)
                results.append({
                    "title": item.get("text", "").strip(),
                    "company": company,
                    "location": loc,
                    "country": "India" if is_in else "Global",
                    "url": item.get("hostedUrl", ""),
                    "posted": ts,
                    "direct_ats": True,
                    "sources": ["Lever Direct"],
                    "tags": ["Direct ATS", "India" if is_in else "Global"],
                })
        elif kind == "ashby":
            u = f"https://api.ashbyhq." + f"com/posting-api/job-board/{slug}"
            data = fetch_json(u).get("jobs", [])
            for item in data[:400]:
                loc = item.get("location") or default_region
                is_in = any(c in loc.lower() for c in INDIA_CITIES) or ("india" in default_region.lower() and loc == default_region)
                results.append({
                    "title": item.get("title", "").strip(),
                    "company": company,
                    "location": loc,
                    "country": "India" if is_in else "Global",
                    "url": item.get("jobUrl", ""),
                    "posted": item.get("publishedAt") or ts,
                    "direct_ats": True,
                    "sources": ["Ashby Direct"],
                    "tags": ["Direct ATS", "India" if is_in else "Global"],
                })
    except Exception:
        pass
    india = [r for r in results if r["country"] == "India"]
    other = [r for r in results if r["country"] != "India"][:40]
    return india + other

def enrich_job(j):
    if not j.get("id") and j.get("url"):
        j["id"] = hashlib.sha1(j["url"].strip().encode()).hexdigest()[:16]
    if not j.get("source") and j.get("sources"):
        j["source"] = j["sources"][0]
    title_l = (j.get("title") or "").lower()
    loc_l = (j.get("location") or "").lower()
    tags = list(dict.fromkeys(j.get("tags") or []))

    # Level classification
    if any(k in title_l for k in ("intern", "internship", "trainee", "graduate", "new grad", "fresher")):
        j["level"] = "Intern / Entry"
        if "Intern" not in tags: tags.append("Intern")
    elif any(k in title_l for k in ("staff", "principal", "director", "head of", "vp ", "lead")):
        j["level"] = "Lead / Staff"
    elif any(k in title_l for k in ("senior", "sr.", "sr ", "iii")):
        j["level"] = "Senior"
    else:
        j["level"] = "Mid-Level"

    # Domain classification
    if any(k in title_l for k in ("ai", "ml", "machine learning", "llm", "data scientist", "genai")):
        if "AI / ML" not in tags: tags.append("AI / ML")
    if any(k in title_l for k in ("frontend", "react", "next.js", "ui", "ios", "android", "mobile")):
        if "Frontend / Mobile" not in tags: tags.append("Frontend / Mobile")
    if any(k in title_l for k in ("backend", "distributed", "golang", "python", "java", "node", "systems")):
        if "Backend" not in tags: tags.append("Backend")
    if "remote" in loc_l or "remote" in title_l:
        if "Remote" not in tags: tags.append("Remote")
    if any(c in loc_l for c in INDIA_CITIES):
        j["country"] = "India"
        if "India" not in tags: tags.append("India")

    j["tags"] = tags[:6]
    return j

def run_script(name):
    if pathlib.Path(name).exists():
        subprocess.run(["python3", name], check=False)

def main():
    ts = now_iso()
    ledger = load_ledger()

    # 1. Run existing scrapers (53-board fast_sync + anti-429 LinkedIn + RemoteOK/Remotive)
    run_script("fast_sync.py")
    run_script("linkedin_safe.py")
    run_script("turbo_feeds.py")

    # 2. Concurrently probe high-velocity Direct ATS boards
    direct_hits = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for batch in ex.map(probe_board, DIRECT_BOARDS):
            direct_hits.extend(batch)

    existing = []
    if JOBS_PATH.exists():
        raw = json.loads(JOBS_PATH.read_text(encoding="utf-8"))
        existing = raw.get("jobs", []) if isinstance(raw, dict) else raw

    # Prioritize Direct ATS first so fuzzy deduplication keeps direct company links over aggregators
    combined = direct_hits + existing

    seen_urls = set()
    seen_sig = set()
    deduped = []
    new_discoveries = 0

    for j in combined:
        url = (j.get("url") or "").strip()
        title = (j.get("title") or "").strip()
        comp = (j.get("company") or "").strip()
        if not url or not title or url in seen_urls:
            continue

        sig = re.sub(r"[^a-z0-9]", "", (comp + title).lower())
        if sig and sig in seen_sig:
            continue

        seen_urls.add(url)
        if sig:
            seen_sig.add(sig)

        if url not in ledger:
            ledger[url] = ts
            new_discoveries += 1

        j["discovered_at"] = ledger[url]
        deduped.append(enrich_job(j))

    # Sort strictly by discovered_at descending so every new batch appears immediately at #1
    deduped.sort(key=lambda x: (1 if x.get("country") == "India" else 0, x.get("discovered_at") or x.get("posted") or "", 1 if x.get("direct_ats") else 0), reverse=True)
    deduped = deduped[:5500]

    save_ledger(ledger)
    out = {
        "generated_at": ts,
        "updated_at": ts,
        "new_in_last_run": new_discoveries,
        "direct_ats_count": sum(1 for x in deduped if x.get("direct_ats")),
        "india_count": sum(1 for x in deduped if x.get("country") == "India"),
        "total": len(deduped),
        "count": len(deduped),
        "window_hours": 24,
        "jobs": deduped,
    }
    JOBS_PATH.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"DEEP DISCOVERY ENGINE | +{new_discoveries} brand-new jobs | Direct ATS: {out['direct_ats_count']} | India: {out['india_count']} | Total: {len(deduped)}")

if __name__ == "__main__":
    main()

try:
    from uto_ml_engine import execute_ml
    execute_ml()
except Exception as _e:
    print("ML note:", _e)
