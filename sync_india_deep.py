import ssl, json, hashlib, sqlite3, urllib.request
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

ctx = ssl._create_unverified_context()
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json",
    "Content-Type": "application/json"
}

def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": HEADERS["User-Agent"]})
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        return json.loads(r.read().decode("utf-8", errors="ignore"))

def http_post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=HEADERS, method="POST")
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        return json.loads(r.read().decode("utf-8", errors="ignore"))

def make_uid(company, req_id, title):
    base = f"{company.lower().strip()}::{req_id.strip()}::{title.lower().strip()}"
    return hashlib.sha256(base.encode()).hexdigest()[:16]

# --- INDIA GEOGRAPHY & FILTER NORMALIZATION ---
CITY_MAP = [
    ("bengaluru", "Bengaluru", "Karnataka"), ("bangalore", "Bengaluru", "Karnataka"),
    ("hyderabad", "Hyderabad", "Telangana"), ("secunderabad", "Hyderabad", "Telangana"),
    ("pune", "Pune", "Maharashtra"), ("mumbai", "Mumbai", "Maharashtra"), ("navi mumbai", "Mumbai", "Maharashtra"),
    ("gurugram", "Gurugram", "Haryana"), ("gurgaon", "Gurugram", "Haryana"),
    ("noida", "Noida", "Uttar Pradesh"), ("greater noida", "Noida", "Uttar Pradesh"),
    ("lucknow", "Lucknow", "Uttar Pradesh"), ("kanpur", "Kanpur", "Uttar Pradesh"), ("varanasi", "Varanasi", "Uttar Pradesh"),
    ("delhi", "Delhi NCR", "Delhi"), ("new delhi", "Delhi NCR", "Delhi"),
    ("chennai", "Chennai", "Tamil Nadu"), ("coimbatore", "Coimbatore", "Tamil Nadu"),
    ("kolkata", "Kolkata", "West Bengal"), ("ahmedabad", "Ahmedabad", "Gujarat"),
    ("jaipur", "Jaipur", "Rajasthan"), ("indore", "Indore", "Madhya Pradesh"),
    ("kochi", "Kochi", "Kerala"), ("thiruvananthapuram", "Trivandrum", "Kerala"),
    ("chandigarh", "Chandigarh", "Chandigarh"), ("bhubaneswar", "Bhubaneswar", "Odisha")
]

INDIA_TERMS = ["india", "apac", "remote"] + [c[0] for c in CITY_MAP]

def is_valid_india(loc, title=""):
    text = f"{loc} {title}".lower()
    if any(c[0] in text for c in CITY_MAP) or "india" in text:
        return True
    if "remote" in text and any(k in text for k in ["global", "anywhere", "apac", "asia"]):
        return True
    return False

def parse_geo(loc):
    l = loc.lower()
    for key, city, state in CITY_MAP:
        if key in l:
            return city, state
    if "remote" in l:
        return "India Remote", "Remote"
    return "Pan India", "Multiple States"

def parse_category(title):
    t = title.lower()
    if any(k in t for k in ["ai ", "ml ", "machine learning", "data scientist", "data engineer", "analytics", "llm", "genai", "gen ai", "bi ", "power bi"]):
        return "AI & Data"
    if any(k in t for k in ["engineer", "developer", "backend", "frontend", "full stack", "fullstack", "devops", "sre", "ios", "android", "security", "qa", "test", "automation", "software", "java", "python", "react", "node", "cloud", "aws", "azure", "sap", "architect", "dotnet", ".net"]):
        return "Engineering & IT"
    if any(k in t for k in ["product manager", "product owner", "designer", "ux", "ui", "scrum", "agile"]):
        return "Product & Design"
    if any(k in t for k in ["sales", "account executive", "bdm", "business development", "marketing", "growth", "customer", "support", "voice", "non-voice", "bpo", "process"]):
        return "Sales, Support & BPO"
    if any(k in t for k in ["operations", "finance", "hr", "recruiter", "talent", "consultant", "analyst", "audit", "tax", "risk", "compliance"]):
        return "Consulting & Finance"
    return "Other"

def parse_experience(title):
    t = title.lower()
    if any(k in t for k in ["intern", "internship", "fresher", "trainee", "graduate", "campus", "associate", "junior", "jr", "entry", "0-1", "0-2", "analyst"]):
        return "Fresher / Entry (0-2 yrs)"
    if any(k in t for k in ["senior", "sr", "staff", "principal", "lead", "manager", "director", "vp", "architect", "head", "specialist"]):
        return "Senior / Lead (5+ yrs)"
    return "Mid-Level (2-5 yrs)"

def parse_mode(title, loc):
    combo = f"{title} {loc}".lower()
    if any(k in combo for k in ["remote", "work from home", "wfh", "anywhere"]):
        return "Remote"
    if "hybrid" in combo:
        return "Hybrid"
    return "Onsite"

# --- SOURCE 1: WORKDAY MASS RECRUITERS (IT Giants, Consulting, GCCs) ---
WORKDAY_TENANTS = [
    # (Display Name, Host, Tenant, Board, Tier)
    ("Cognizant", "myworkdayjobs.com", "collaborative", "Cognizant_Careers", "IT Mass Recruiter"),
    ("Capgemini", "myworkdayjobs.com", "capgemini", "Capgemini_Careers", "IT Mass Recruiter"),
    ("Deloitte India", "myworkdayjobs.com", "deloitteie", "Deloitte_Careers", "Big 4 Consulting"),
    ("PwC India", "myworkdayjobs.com", "pwc", "Global_Experienced_Careers", "Big 4 Consulting"),
    ("Accenture", "myworkdayjobs.com", "accenture", "AccentureCareers", "IT Mass Recruiter"),
    ("Infosys", "myworkdayjobs.com", "infosys", "Infosys_Careers", "IT Mass Recruiter"),
    ("NVIDIA India", "myworkdayjobs.com", "nvidia", "NVIDIAExternalCareerSite", "Global GCC"),
    ("Salesforce India", "myworkdayjobs.com", "salesforce", "External_Career_Site", "Global GCC"),
    ("Mastercard India", "myworkdayjobs.com", "mastercard", "CorporateCareers", "Global GCC"),
    ("Target India", "myworkdayjobs.com", "target", "targetcareers", "Global GCC")
]

def pull_workday(cfg):
    name, host, tenant, board, tier = cfg
    api_url = f"https://{host}/wday/cxs/{tenant}/{board}/jobs"
    found = []
    for offset in range(0, 200, 20):
        try:
            res = http_post(api_url, {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": "India"})
            postings = res.get("jobPostings", [])
            if not postings:
                break
            for p in postings:
                title = p.get("title", "").strip()
                loc = p.get("locationsText", "India").strip()
                ext_path = p.get("externalPath", "")
                req_id = (p.get("bulletFields") or [ext_path])[0]
                if is_valid_india(loc, title):
                    job_url = f"https://{host}/en-US/{board}{ext_path}"
                    found.append((make_uid(name, str(req_id), title), name, tier, title, loc, "Workday", job_url, p.get("postedOn", "Recent")))
        except Exception:
            break
    return found

# --- SOURCE 2: SMARTRECRUITERS (Wipro, Publicis Sapient, Bosch, Sutherland, Visa) ---
SR_TENANTS = [
    ("Wipro", "Wipro", "IT Mass Recruiter"),
    ("PublicisSapient", "Publicis Sapient", "IT Mass Recruiter"),
    ("Sutherland", "Sutherland", "BPO & Ops Mass Recruiter"),
    ("BoschGroup", "Bosch India", "Global GCC"),
    ("Visa", "Visa India", "Global GCC"),
    ("Servicenow", "ServiceNow India", "Global GCC"),
    ("NielsenIQ", "NielsenIQ India", "Global GCC")
]

def pull_smartrecruiters(cfg):
    slug, name, tier = cfg
    found = []
    for offset in range(0, 500, 100):
        try:
            res = http_get(f"https://smartrecruiters.com{slug}/postings?limit=100&offset={offset}")
            items = res.get("content", [])
            if not items:
                break
            for j in items:
                title = j.get("name", "").strip()
                loc_obj = j.get("location", {})
                loc = f"{loc_obj.get('city', '')}, {loc_obj.get('country', '')}".strip(", ")
                if is_valid_india(loc, title):
                    jid = str(j.get("id", ""))
                    url = f"https://smartrecruiters.com{slug}/{jid}"
                    found.append((make_uid(name, jid, title), name, tier, title, loc, "SmartRecruiters", url, j.get("releasedDate", "")))
        except Exception:
            break
    return found

# --- SOURCE 3: GREENHOUSE (Indian Unicorns & Product GCCs) ---
GH_TENANTS = [
    ("razorpay", "Razorpay", "Indian Unicorn"), ("phonepe", "PhonePe", "Indian Unicorn"),
    ("swiggy", "Swiggy", "Indian Unicorn"), ("browserstack", "BrowserStack", "Indian SaaS"),
    ("postman", "Postman", "Indian SaaS"), ("chargebee", "Chargebee", "Indian SaaS"),
    ("freshworks", "Freshworks", "Indian SaaS"), ("druva", "Druva", "Indian SaaS"),
    ("clevertap", "CleverTap", "Indian SaaS"), ("rubrik", "Rubrik", "Global GCC"),
    ("cohesity", "Cohesity", "Global GCC"), ("zscaler", "Zscaler", "Global GCC"),
    ("databricks", "Databricks", "Global GCC"), ("stripe", "Stripe", "Global GCC"),
    ("cloudflare", "Cloudflare", "Global GCC"), ("uber", "Uber India", "Global GCC"),
    ("twilio", "Twilio", "Global GCC"), ("mongodb", "MongoDB", "Global GCC"),
    ("airwallex", "Airwallex", "Global Fintech"), ("adyen", "Adyen", "Global Fintech")
]

def pull_greenhouse(cfg):
    slug, name, tier = cfg
    found = []
    try:
        res = http_get(f"https://greenhouse.io{slug}/jobs")
        for j in res.get("jobs", []):
            title = j.get("title", "").strip()
            loc = j.get("location", {}).get("name", "").strip()
            if is_valid_india(loc, title):
                jid = str(j.get("id", ""))
                found.append((make_uid(name, jid, title), name, tier, title, loc, "Greenhouse", j.get("absolute_url", ""), j.get("updated_at", "")))
    except Exception:
        pass
    return found

# --- EXECUTE PARALLEL INGESTION ---
print("Starting deep multi-ATS ingestion (Workday + SmartRecruiters + Greenhouse)...")
collected = []
with ThreadPoolExecutor(max_workers=16) as pool:
    for r in pool.map(pull_workday, WORKDAY_TENANTS):
        collected.extend(r)
    for r in pool.map(pull_smartrecruiters, SR_TENANTS):
        collected.extend(r)
    for r in pool.map(pull_greenhouse, GH_TENANTS):
        collected.extend(r)

# --- STATEFUL SQLITE UPSERT & STALE PURGE ---
conn = sqlite3.connect("utojobs_deep.db")
cur = conn.cursor()
cur.execute("""
CREATE TABLE IF NOT EXISTS listings (
    uid TEXT PRIMARY KEY,
    company TEXT,
    company_tier TEXT,
    title TEXT,
    raw_location TEXT,
    city TEXT,
    state TEXT,
    category TEXT,
    experience TEXT,
    work_mode TEXT,
    source TEXT,
    url TEXT,
    source_posted TEXT,
    first_seen_at TEXT,
    last_seen_at TEXT,
    is_active INTEGER DEFAULT 1
)
""")

now_dt = datetime.now(timezone.utc)
now_iso = now_dt.isoformat()

for uid, comp, tier, title, loc, src, url, posted in collected:
    city, state = parse_geo(loc)
    cat = parse_category(title)
    exp = parse_experience(title)
    mode = parse_mode(title, loc)
    cur.execute("""
    INSERT INTO listings (uid, company, company_tier, title, raw_location, city, state, category, experience, work_mode, source, url, source_posted, first_seen_at, last_seen_at, is_active)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
    ON CONFLICT(uid) DO UPDATE SET
        last_seen_at = excluded.last_seen_at,
        url = excluded.url,
        is_active = 1
    """, (uid, comp, tier, title, loc, city, state, cat, exp, mode, src, url, posted, now_iso, now_iso))

# Mark any job not seen in this run as closed (Zero Ghost Jobs)
cur.execute("UPDATE listings SET is_active = 0 WHERE last_seen_at < ?", (now_iso,))
conn.commit()

# --- EXPORT ACTIVE JOBS TO jobs.json ---
active_rows = cur.execute("SELECT * FROM listings WHERE is_active = 1 ORDER BY datetime(first_seen_at) DESC").fetchall()
output_jobs = []
count_24h = 0

for r in active_rows:
    first_seen = datetime.fromisoformat(r[13])
    age_hours = (now_dt - first_seen).total_seconds() / 3600.0
    is_24h = age_hours <= 24.0 or ("today" in str(r[12]).lower())
    if is_24h:
        count_24h += 1
    output_jobs.append({
        "id": r[0],
        "company": r[1],
        "company_tier": r[2],
        "title": r[3],
        "location": r[4],
        "city": r[5],
        "state": r[6],
        "category": r[7],
        "experience": r[8],
        "work_mode": r[9],
        "source": r[10],
        "url": r[11],
        "posted_label": r[12],
        "first_seen_at": r[13],
        "is_24h": is_24h
    })

with open("jobs.json", "w", encoding="utf-8") as f:
    json.dump({
        "updated_at": now_iso,
        "total_active": len(output_jobs),
        "fresh_24h": count_24h,
        "jobs": output_jobs
    }, f, indent=2)

print(f"\n✅ DEEP SYNC COMPLETE: {len(output_jobs)} Verified Active India Roles | {count_24h} Fresh (<24h)")
for col in ["company_tier", "city", "category", "experience", "work_mode"]:
    dist = dict(cur.execute(f"SELECT {col}, COUNT(*) FROM listings WHERE is_active = 1 GROUP BY {col} ORDER BY COUNT(*) DESC LIMIT 8").fetchall())
    print(f"• {col}: {dist}")

conn.close()
