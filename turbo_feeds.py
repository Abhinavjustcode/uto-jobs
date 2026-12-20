import json, urllib.request, datetime

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "UTO-Jobs-Bot/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))

def get_crazy_jobs():
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new_jobs = []
    # RemoteOK
    try:
        for item in fetch_json("https://remoteok.com")[1:40]:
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
    except Exception: pass

    # Remotive
    try:
        for item in fetch_json("https://remotive.com").get("jobs", []):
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
    except Exception: pass

    # Hacker News Who is Hiring (Algolia API)
    try:
        hn = fetch_json("https://algolia.com")
        for h in hn.get("hits", []):
            txt = (h.get("comment_text") or "")[:90].replace("<p>", " ").strip()
            if txt:
                new_jobs.append({
                    "title": f"HN Startup Hiring: {txt}...",
                    "company": f"HN @{h.get('author', 'founder')}",
                    "location": "Global / India Remote",
                    "country": "India" if "india" in txt.lower() else "Global",
                    "url": f"https://ycombinator.com{h.get('objectID')}",
                    "posted": now,
                    "direct_ats": True,
                    "sources": ["HackerNews"],
                    "tags": ["Startup", "Founder Direct"]
                })
    except Exception: pass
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
