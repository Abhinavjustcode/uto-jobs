import json, urllib.request, datetime

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 UTO-Jobs/2.0"})
    with urllib.request.urlopen(req, timeout=6) as r:
        return json.loads(r.read().decode("utf-8"))

def iso_utc(value):
    """Source publish date as UTC ISO text, or "" when unknown."""
    try:
        d = datetime.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return ""
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def get_crazy_jobs():
    new_jobs = []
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
                    "posted": iso_utc(item.get("date")),
                    "direct_ats": False,
                    "source": "RemoteOK",
                    "sources": ["RemoteOK"],
                    "tags": ["Remote", "Turbo"]
                })
    except Exception:
        pass
    try:
        u2 = "https://remotive." + "com/api/remote-jobs?limit=60"
        for item in fetch_json(u2).get("jobs", []):
            new_jobs.append({
                "title": item["title"],
                "company": item.get("company_name", "Remotive"),
                "location": item.get("candidate_required_location") or "Worldwide Remote",
                "country": "India" if "india" in (item.get("candidate_required_location") or "").lower() else "Global",
                "url": item["url"],
                "posted": iso_utc(item.get("publication_date")),
                "direct_ats": False,
                "source": "Remotive",
                "sources": ["Remotive"],
                "tags": ["Remote", "Turbo"]
            })
    except Exception:
        pass
    return new_jobs

if __name__ == "__main__":
    p = "jobs.json"
    data = json.load(open(p, encoding="utf-8"))
    jobs = data.get("jobs", []) if isinstance(data, dict) else data
    seen = {j.get("url") for j in jobs}
    fresh = [j for j in get_crazy_jobs() if j["url"] not in seen]
    merged = fresh + jobs
    now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {
        "generated_at": now_str,
        "updated_at": now_str,
        "total": len(merged),
        "count": len(merged),
        "window_hours": 24,
        "jobs": merged[:3000]
    }
    json.dump(out, open(p, "w", encoding="utf-8"), separators=(",", ":"))
    print(f"TURBO BLEND: +{len(fresh)} new jobs added! Total: {len(merged)}")
