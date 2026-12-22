"""finalize_jobs.py - last step before commit. Makes every job usable by the site.
Sanitizes HTML entities, multiline LinkedIn dumps, Indiana/India false positives,
non-job X/Twitter noise, Wellfound anchor noise, and scam/non-tech spam. Idempotent."""
import hashlib, html, json, re
from pathlib import Path
from jobspy_india import map_cat, map_level

INDIA_RX = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|gurgaon|chennai|kolkata|ahmedabad|jaipur|kochi|indore|chandigarh|mohali|bhubaneswar|lucknow|kanpur|coimbatore|thiruvananthapuram|trivandrum|ghaziabad|faridabad)\b", re.I)
BAD_TITLE_RX = re.compile(r"^(about fake|hiring - x|log in to x|sign up for x|x help center|apply|view job|learn more|save job)$", re.I)
SCAM_RX = re.compile(r"\b(bodyguard|security guard|telecaller|tellecaller|tele caller|cashier|receptionist|front office|customer care|customer support|customer service|customer relation|client relation|student counsellor|career counsellor|service coordinator|back office|crew member|travel sales|registration fee|pay to apply|whatsapp only|earn daily|telegram group|data entry work from home|part time typing|building material|retail sales executive|field sales|field team member|delivery boy|driver|cook|chef|waiter|housekeeping)\b", re.I)
X_PROFILE_RX = re.compile(r"^[^-]+ - X$", re.I)
HIRING_KW_RX = re.compile(r"\b(hiring|role|intern|engineer|developer|designer|manager|analyst|architect|lead|sde|swe|opening|opportunity|apply|job)\b", re.I)
VALID_CATS = {"Engineering", "Data & AI", "Design", "Sales & Growth", "Ops & HR"}
ATS_SOURCES = {"Greenhouse ATS", "Lever ATS", "Ashby", "SmartRecruiters", "Workable", "Direct ATS"}

def clean_text(val: str) -> str:
    txt = html.unescape(str(val or ""))
    first_line = txt.splitlines()[0] if txt.splitlines() else txt
    return re.sub(r"\s+", " ", first_line).strip()

p = Path("jobs.json")
d = json.loads(p.read_text(encoding="utf-8"))
jobs = d["jobs"] if isinstance(d, dict) else d
out, seen, fixed = [], set(), 0

for j in jobs:
    title = clean_text(j.get("title"))
    url = (j.get("url") or "").strip()
    source = j.get("source") or (j.get("sources") or ["Direct"])[0]

    if not title or len(title) < 4 or not url.lower().startswith("http") or not j.get("posted"):
        continue
    if source == "Wellfound" and len(title) < 6:
        continue
    if "twitter" in str(j.get("company", "")).lower() or "x hiring" in str(source).lower():
        continue
    if BAD_TITLE_RX.match(title) or SCAM_RX.search(title):
        continue
    if X_PROFILE_RX.match(title) and not HIRING_KW_RX.search(title):
        continue

    company = clean_text(j.get("company")) or "Unknown"
    location = clean_text(j.get("location"))

    tags = [t for t in (j.get("tags") or []) if t != "India"]
    if INDIA_RX.search(f"{location} {title}"):
        country = "India"
        if "India" not in tags:
            tags.append("India")
    else:
        country = "Global" if (j.get("country") == "India") else (j.get("country") or "Global")

    if not j.get("id"):
        j["id"] = hashlib.md5(re.sub(r"[?#].*$", "", url).lower().encode()).hexdigest()[:16]
        fixed += 1
    if j["id"] in seen:
        continue
    seen.add(j["id"])

    j["title"] = title
    j["company"] = company
    j["location"] = location
    j["country"] = country
    j["tags"] = tags
    j["source"] = source
    j["sources"] = j.get("sources") or [source]
    j["level"] = map_level(title)
    j["category"] = j.get("category") if j.get("category") in VALID_CATS else map_cat(title)
    j["remote"] = bool(j.get("remote")) or "remote" in f"{title} {location} {' '.join(tags)}".lower()
    j["direct_ats"] = bool(j.get("direct_ats", source in ATS_SOURCES))
    j["lang"] = j.get("lang") or "en"
    j.pop("work_mode", None)
    j.pop("city", None)
    out.append(j)

# Permanent Multi-Source + Company Diversity Round-Robin Blend
def smart_multi_source_blend(items):
    buckets = {"India": [], "Wellfound": [], "LinkedIn": [], "Indeed": [], "RemoteOK": [], "ATS": []}
    for x in items:
        src = str(x.get("source", "")).lower()
        if "wellfound" in src:
            buckets["Wellfound"].append(x)
        elif x.get("country") == "India":
            buckets["India"].append(x)
        elif "linkedin" in src:
            buckets["LinkedIn"].append(x)
        elif "indeed" in src:
            buckets["Indeed"].append(x)
        elif "remoteok" in src:
            buckets["RemoteOK"].append(x)
        else:
            buckets["ATS"].append(x)

    # Avoid back-to-back duplicate companies inside each bucket
    for k in buckets:
        b = buckets[k]
        spaced, deferred = [], []
        last_co = ""
        for item in b:
            co = str(item.get("company", "")).lower()
            if co == last_co:
                deferred.append(item)
            else:
                spaced.append(item)
                last_co = co
        buckets[k] = spaced + deferred

    merged = []
    order = ("India", "Wellfound", "LinkedIn", "Indeed", "RemoteOK", "ATS")
    while any(buckets.values()):
        for k in order:
            if buckets[k]:
                merged.append(buckets[k].pop(0))
    return merged

ordered = smart_multi_source_blend(out)

if isinstance(d, dict):
    d.update({
        "jobs": ordered,
        "total": len(ordered),
        "count": len(ordered),
        "india_count": sum(1 for x in ordered if x.get("country") == "India"),
    })
else:
    d = {"jobs": ordered, "total": len(ordered)}

p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
print(f"FINALIZE BLENDED: {len(ordered)} jobs across India/Wellfound/LinkedIn/Indeed/ATS | ids added {fixed} | dropped {len(jobs) - len(ordered)}")
