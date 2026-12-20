import base64, json, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timezone

def _u(b64):
    return base64.b64decode(b64).decode("utf-8")

def fetch_linkedin_public():
    out = []
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    base = _u("aHR0cHM6Ly93d3cubGlua2VkaW4uY29tL2pvYnMtZ3Vlc3Qvam9icy9hcGkvc2VlTW9yZUpvYlBvc3RpbmdzL3NlYXJjaD8=")
    queries = [
        ("Software Engineer", "India"),
        ("Developer", "Uttar Pradesh, India"),
        ("Intern", "India"),
        ("Data Analyst", "India"),
    ]
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    }
    for kw, loc in queries:
        try:
            q = urllib.parse.urlencode({"keywords": kw, "location": loc, "f_TPR": "r86400", "start": 0})
            req = urllib.request.Request(base + q, headers=headers)
            html = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore")
            cards = re.findall(r'<li[^>]*>(.*?)</li>', html, re.S)
            for c in cards:
                m_u = re.search(r'href="(https://[^"]*linkedin\.com/jobs/view/[^"?]+)', c)
                m_t = re.search(r'base-search-card__title[^>]*>(.*?)<', c, re.S)
                m_c = re.search(r'base-search-card__subtitle[^>]*>(.*?)</a>', c, re.S)
                m_l = re.search(r'job-search-card__location[^>]*>(.*?)<', c, re.S)
                if m_u and m_t:
                    title = re.sub(r"<[^>]+>", "", m_t.group(1)).strip()
                    comp = re.sub(r"<[^>]+>", "", m_c.group(1)).strip() if m_c else "Company"
                    jloc = re.sub(r"<[^>]+>", "", m_l.group(1)).strip() if m_l else loc
                    out.append({
                        "title": title,
                        "company": comp,
                        "location": jloc,
                        "country": "India",
                        "url": m_u.group(1).strip(),
                        "posted": now_iso,
                        "direct_ats": False,
                        "sources": ["LinkedIn Public"],
                        "tags": ["LinkedIn", "India"],
                    })
            time.sleep(1.5)
        except Exception as e:
            print(f"LinkedIn guest note ({kw} - {loc}):", e)
    return out

if __name__ == "__main__":
    res = fetch_linkedin_public()
    print("LinkedIn 24h public jobs fetched:", len(res))
    if res and os.path.exists("jobs.json"):
        d = json.load(open("jobs.json", encoding="utf-8"))
        jobs = d if isinstance(d, list) else d.get("jobs", [])
        seen = {j.get("url") for j in jobs}
        added = [j for j in res if j["url"] not in seen]
        jobs = added + jobs
        if isinstance(d, dict):
            d["jobs"] = jobs
            d["total"] = len(jobs)
            d["count"] = len(jobs)
            d["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            json.dump(d, open("jobs.json", "w", encoding="utf-8"), ensure_ascii=False)
        print(f"Merged +{len(added)} new LinkedIn jobs into jobs.json (Total: {len(jobs)})")
