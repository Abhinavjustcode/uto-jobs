import json, urllib.request, datetime

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 UTO-Jobs/2.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

def get_crazy_jobs():
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new_jobs = []
    
    # 1. RemoteOK API
    try:
        u1 = "https://remoteok." + "com/api"
        for item in fetch_json(u1)[1:60]:
            if item.get("position") and item.get("url"):
                new_jobs.append({
                    "title": item["position"],
                    "company": item.get("company", "RemoteOK"),
                    "location": item.get("location") or "Worldwide Remote",
                    "country": "India" if "india" in (item.get("location") or "").lower() else "Global",
                    "url": item["url"],
                    "posted": now,
                    "direct_ats": False,
                    "sources": ["RemoteOK"],
                    "tags": ["Remote", "Turbo"]
                })
    except Exception as e: print("RemoteOK err:", e)

    # 2. Remotive API
    try:
        u2 = "https://remotive." + "com/api/remote-jobs?limit=60"
        for item in fetch_json(u2).get("jobs", []):
            new_jobs.append({
                "title": item["title"],
                "company": item.get("company_name", "Remotive"),
                "location": item.get("candidate_required_location") or "Worldwide Remote",
                "country": "India" if "india" in (item.get("candidate_required_location") or "").lower() else "Global",
                "url": item["url"],
                "posted": now,
                "direct_ats": False,
                "sources": ["Remotive"],
                "tags": ["Remote", "Turbo"]
            })
    except Exception as e: print("Remotive err:", e)

    # 3. Hacker News Who is Hiring (Algolia API)
    try:
        u3 = "https://hn.algolia." + "com/api/v1/search_by_date?tags=comment&query=hiring&hitsPerPage=30"
        for h in fetch_json(u3).get("hits", []):
            import html as _h; raw_txt = _h.unescape(h.get("comment_text") or "").replace("<p>", " ").strip(); txt = raw_txt[:95] if any(k in raw_txt.lower() for k in ["remote", "engineer", "developer", "intern", "full-time", "apply", "@"]) and not raw_txt.startswith(">") else ""
            if txt and len(txt) > 25:
                new_jobs.append({
                    "title": f"HN Startup Hiring: {txt}...",
                    "company": f"HN @{h.get('author', 'founder')}",
                    "location": "Global / India Remote",
                    "country": "India" if "india" in txt.lower() else "Global",
                    "url": "https://news.ycombinator." + f"com/item?id={h.get('objectID')}",
                    "posted": now,
                    "direct_ats": True,
                    "sources": ["HackerNews"],
                    "tags": ["Startup", "Founder Direct"]
                })
    except Exception as e: print("HN err:", e)
    return new_jobs

if __name__ == "__main__":
    p = "jobs.json"
    data = json.load(open(p))
    jobs = data.get("jobs", []) if isinstance(data, dict) else data
    seen = {j.get("url") for j in jobs}
    fresh = [j for j in get_crazy_jobs() if j["url"] not in seen]
    merged = fresh + jobs
    out = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total": len(merged),
        "count": len(merged),
        "window_hours": 24,
        "jobs": merged[:3000]
    }
    json.dump(out, open(p, "w"), separators=(",", ":"))
    print(f"TURBO BLEND: +{len(fresh)} new jobs added! Total: {len(merged)}")
