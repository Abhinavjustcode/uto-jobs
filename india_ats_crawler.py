#!/usr/bin/env python3
import argparse, concurrent.futures as cf, hashlib, json, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

GH = "https://" + "boards-api.greenhouse.io/v1/boards/{}/jobs"
LV = "https://" + "api.lever.co/v0/postings/{}?mode=json"
AB = "https://" + "api.ashbyhq.com/posting-api/job-board/{}"

GREENHOUSE = ["razorpay", "postman", "groww", "browserstack", "chargebee", "cred", "meesho", "freshworks",
              "druva", "icertis", "mindtickle", "clevertap", "moengage", "gupshup", "rubrik", "cohesity",
              "nutanix", "databricks", "snowflake", "confluent", "gitlab", "twilio", "stripe", "uber",
              "airbnb", "coinbase", "cloudflare", "datadog", "mongodb", "elastic", "okta", "zscaler",
              "crowdstrike", "intuit", "paypal", "toast", "samsara", "pinterest", "lyft", "dropbox"]
LEVER = ["cred", "meesho", "jupiter", "slice", "smallcase", "upstox", "khatabook", "policybazaar",
         "spinny", "ola", "rapido", "delhivery", "shiprocket", "shadowfax", "nykaa", "lenskart",
         "nobroker", "oyo", "ixigo", "dream11", "mpl", "winzo", "games24x7", "upgrad", "scaler"]
ASHBY = ["posthog", "supabase", "linear", "replit", "perplexity", "cohere", "notion", "ramp", "deel",
         "remote", "rippling", "openai", "elevenlabs", "modal"]

INDIA = ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "delhi", "noida", "gurgaon",
         "gurugram", "chennai", "kolkata", "ahmedabad", "jaipur", "indore", "kochi", "chandigarh",
         "lucknow", "coimbatore", "thiruvananthapuram", "karnataka", "maharashtra", "uttar pradesh")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 UTO-India-ATS/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def is_india(loc):
    l = (loc or "").lower()
    return any(re.search(r"\b" + re.escape(k) + r"\b", l) for k in INDIA)


def iso(v):
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v / 1000.0, tz=timezone.utc).isoformat()
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).isoformat()
    except Exception:
        return None


def row(title, company, loc, url, posted, source):
    p = iso(posted)
    if not (title and url and p):
        return None
    return {"id": hashlib.sha1(url.split("?")[0].lower().encode()).hexdigest()[:16], "title": title.strip(),
            "company": company, "location": loc, "country": "India", "remote": "remote" in (loc or "").lower(),
            "level": "Mid-Level", "category": "Engineering", "source": source, "sources": [source],
            "url": url, "posted": p, "direct_ats": True, "lang": "en", "tags": ["Direct ATS", "India"]}


def probe(spec):
    kind, slug = spec
    try:
        if kind == "gh":
            out = [row(j.get("title"), slug.title(), (j.get("location") or {}).get("name", ""), j.get("absolute_url"), j.get("updated_at"), "Greenhouse")
                   for j in get(GH.format(slug)).get("jobs", []) if is_india((j.get("location") or {}).get("name"))]
        elif kind == "lever":
            out = [row(j.get("text"), slug.title(), (j.get("categories") or {}).get("location", ""), j.get("hostedUrl"), j.get("createdAt"), "Lever")
                   for j in get(LV.format(slug)) if is_india((j.get("categories") or {}).get("location"))]
        else:
            out = [row(j.get("title"), slug.title(), j.get("location") or "", j.get("jobUrl"), j.get("publishedAt"), "Ashby")
                   for j in get(AB.format(slug)).get("jobs", []) if is_india(j.get("location"))]
        return spec, "ok", [r for r in out if r]
    except Exception as e:
        return spec, "dead:" + str(e)[:40], []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--hours", type=int, default=24)
    a = ap.parse_args()
    specs = [("gh", s) for s in GREENHOUSE] + [("lever", s) for s in LEVER] + [("ashby", s) for s in ASHBY]
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        res = list(ex.map(probe, specs))
    cutoff = datetime.now(timezone.utc) - timedelta(hours=a.hours)
    jobs, seen = [], set()
    for _, _, rows in res:
        for r in rows:
            if r["id"] not in seen and datetime.fromisoformat(r["posted"]) >= cutoff:
                seen.add(r["id"]); jobs.append(r)
    jobs.sort(key=lambda j: j["posted"], reverse=True)
    dead = [f"{k}:{s}" for (k, s), st, _ in res if st != "ok"]
    print(f"boards ok {len(res) - len(dead)}/{len(res)} | India jobs in last {a.hours}h: {len(jobs)} | dead/unknown: {', '.join(dead) or 'none'}")
    now = datetime.now(timezone.utc).isoformat()
    json.dump({"generated_at": now, "total": len(jobs), "jobs": jobs}, open("jobs.india_ats.json", "w", encoding="utf-8"), ensure_ascii=False)
    if a.merge:
        try:
            cur = json.load(open("jobs.json", encoding="utf-8"))
        except Exception:
            sys.exit("jobs.json unreadable - not merging")
        lst = cur["jobs"] if isinstance(cur, dict) else cur
        urls = {(j.get("url") or "").split("?")[0].lower() for j in lst}
        add = [j for j in jobs if j["url"].split("?")[0].lower() not in urls]
        out = {**(cur if isinstance(cur, dict) else {}), "generated_at": now, "jobs": add + lst}
        out["total"] = out["count"] = len(out["jobs"])
        out["india_count"] = sum(1 for j in out["jobs"] if j.get("country") == "India")
        json.dump(out, open("jobs.json", "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
        print(f"merged +{len(add)} new India jobs into jobs.json (total {out['total']})")


if __name__ == "__main__":
    main()
