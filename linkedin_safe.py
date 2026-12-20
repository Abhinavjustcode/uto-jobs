import base64, json, os, random, re, time, urllib.parse, urllib.request
from datetime import datetime, timezone

def _u(b64):
    return base64.b64decode(b64).decode("utf-8")

UAS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
]

def fetch_linkedin_public():
    out = []
    seen_urls = set()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    base = _u("aHR0cHM6Ly93d3cubGlua2VkaW4uY29tL2pvYnMtZ3Vlc3Qvam9icy9hcGkvc2VlTW9yZUpvYlBvc3RpbmdzL3NlYXJjaD8=")

    # Prioritize last 1h (r3600) sorted by date (DD), then last 24h (r86400) for India hubs
    queries = [
        ("Software Engineer", "India", "r3600"),
        ("AI Engineer", "India", "r86400"),
        ("Developer", "Uttar Pradesh, India", "r86400"),
        ("Frontend Developer", "Bengaluru, India", "r86400"),
        ("Intern", "India", "r3600"),
    ]

    for kw, loc, tpr in queries:
        try:
            params = {
                "keywords": kw,
                "location": loc,
                "f_TPR": tpr,
                "sortBy": "DD",
                "start": 0,
            }
            headers = {
                "User-Agent": random.choice(UAS),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://google.com",
            }
            req = urllib.request.Request(base + urllib.parse.urlencode(params), headers=headers)
            html = urllib.request.urlopen(req, timeout=12).read().decode("utf-8", "ignore")
            cards = re.findall(r'<li[^>]*>(.*?)</li>', html, re.S)
            for c in cards:
                m_u = re.search(r'href="(https://[^"]*linkedin\.com/jobs/view/[^"?]+)', c)
                m_t = re.search(r'base-search-card__title[^>]*>(.*?)<', c, re.S)
                m_c = re.search(r'base-search-card__subtitle[^>]*>(.*?)</a>', c, re.S)
                m_l = re.search(r'job-search-card__location[^>]*>(.*?)<', c, re.S)
                if m_u and m_t:
                    url = m_u.group(1).strip()
                    if url in seen_urls:
                        continue
                    seen_urls.add(url)
                    title = re.sub(r"<[^>]+>", "", m_t.group(1)).strip()
                    comp = re.sub(r"<[^>]+>", "", m_c.group(1)).strip() if m_c else "Company"
                    jloc = re.sub(r"<[^>]+>", "", m_l.group(1)).strip() if m_l else loc
                    tags = ["LinkedIn", "India"]
                    if tpr == "r3600":
                        tags.append("Last 1h")
                    out.append({
                        "title": title,
                        "company": comp,
                        "location": jloc,
                        "country": "India",
                        "url": url,
                        "posted": now_iso,
                        "direct_ats": False,
                        "sources": ["LinkedIn Public"],
                        "tags": tags,
                    })
            time.sleep(random.uniform(4.0, 6.5))
        except Exception as e:
            print(f"LinkedIn guest note ({kw} - {loc}):", e)
            time.sleep(8.0)
    return out

if __name__ == "__main__":
    res = fetch_linkedin_public()
    print("LinkedIn fresh public jobs fetched:", len(res))
    if res and os.path.exists("jobs.json"):
        d = json.load(open("jobs.json", encoding="utf-8"))
        jobs = d if isinstance(d, list) else d.get("jobs", [])
        seen = {j.get("url") for j in jobs}
        added = [j for j in res if j["url"] not in seen]
        jobs = added + jobs
        if isinstance(d, dict):
            d["jobs"] = jobs[:3000]
            d["total"] = len(d["jobs"])
            d["count"] = len(d["jobs"])
            d["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            json.dump(d, open("jobs.json", "w", encoding="utf-8"), separators=(",", ":"))
        print(f"Merged +{len(added)} new LinkedIn jobs into jobs.json (Total: {len(d['jobs'])})")
