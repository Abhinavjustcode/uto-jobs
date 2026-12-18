import re, ssl, json, time, hashlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ctx = ssl._create_unverified_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

RSS_HOST = "https://" + "google.com"
RSS_PATH = "/rss/search?q="

SEARCH_BUCKETS = [
    ("Bengaluru", "Karnataka", "software engineer developer hiring Bengaluru"),
    ("Bengaluru", "Karnataka", "fresher intern analyst hiring Bangalore"),
    ("Hyderabad", "Telangana", "software engineer developer hiring Hyderabad"),
    ("Noida", "Uttar Pradesh", "hiring jobs Noida IT software"),
    ("Lucknow", "Uttar Pradesh", "hiring jobs Lucknow"),
    ("Gurugram", "Haryana", "hiring software developer analyst Gurgaon Gurugram"),
    ("Delhi", "Delhi NCR", "hiring jobs Delhi NCR fresher engineer"),
    ("Mumbai", "Maharashtra", "hiring jobs Mumbai software finance analyst"),
    ("Pune", "Maharashtra", "hiring jobs Pune developer engineer"),
    ("Chennai", "Tamil Nadu", "hiring jobs Chennai IT software"),
    ("Remote India", "India", "work from home remote jobs India hiring")
]

jobs_file = Path("jobs.json")
existing = json.loads(jobs_file.read_text(encoding="utf-8")) if jobs_file.exists() else {"jobs": []}
# Keep only India jobs (drop non-India ATS clutter)
by_id = {j["id"]: j for j in existing.get("jobs", []) if "india" in (j.get("country","") + " " + j.get("location","")).lower()}

added = 0
for city, state, query in SEARCH_BUCKETS:
    full_url = f"{RSS_HOST}{RSS_PATH}{urllib.parse.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    try:
        req = urllib.request.Request(full_url, headers=HEADERS)
        xml_txt = urllib.request.urlopen(req, timeout=15, context=ctx).read().decode("utf-8", errors="ignore")
        root = ET.fromstring(xml_txt)
        for item in root.findall(".//item")[:40]:
            raw_t = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            source_el = item.find("source")
            pub_name = source_el.text.strip() if (source_el is not None and source_el.text) else "India Hiring"
            if not raw_t or not link:
                continue
            clean_title = raw_t.rsplit(" - ", 1)[0].strip()
            jid = hashlib.md5(f"{clean_title}::{city}".lower().encode()).hexdigest()[:16]
            if jid not in by_id:
                tl = clean_title.lower()
                lvl = "intern" if "intern" in tl else ("entry" if any(k in tl for k in ["fresher","junior","associate","analyst","trainee"]) else ("senior" if any(k in tl for k in ["senior","sr","lead","manager"]) else "mid"))
                cat = "Data & AI" if any(k in tl for k in ["ai","ml","data","analytics"]) else ("Design" if any(k in tl for k in ["design","ux","ui"]) else "Engineering")
                by_id[jid] = {
                    "id": jid,
                    "title": clean_title,
                    "company": pub_name,
                    "location": f"{city}, {state}, India",
                    "country": "India",
                    "remote": "remote" in f"{city} {tl}".lower() or "work from home" in tl,
                    "level": lvl,
                    "category": cat,
                    "source": "Google India",
                    "sources": ["Google India"],
                    "url": link,
                    "posted": datetime.now(timezone.utc).isoformat(),
                    "direct_ats": False,
                    "lang": "en",
                    "tags": [city, state, "India"]
                }
                added += 1
    except Exception as e:
        print(f"Warn [{city}]: {e}")
    time.sleep(0.2)

merged = sorted(by_id.values(), key=lambda x: x.get("posted", ""), reverse=True)
jobs_file.write_text(json.dumps({"generated_at": datetime.now(timezone.utc).isoformat(), "total": len(merged), "jobs": merged}, indent=2), encoding="utf-8")
print(f"SUCCESS: +{added} new India listings fetched | Total India jobs in jobs.json: {len(merged)}")
