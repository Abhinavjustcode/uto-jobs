import hashlib, json, re, urllib.request
from datetime import datetime, timezone
from pathlib import Path

NOW_ISO = datetime.now(timezone.utc).isoformat()

GH_BOARDS = [
    ("smartnews", "SmartNews", "Japan"),
    ("woven-by-toyota", "Woven by Toyota", "Japan"),
    ("rakuten", "Rakuten", "Japan"),
    ("mercari", "Mercari", "Japan"),
    ("booking", "Booking.com", "Europe"),
    ("adyen", "Adyen", "Europe"),
    ("spotify", "Spotify", "Europe"),
    ("revolut", "Revolut", "Europe"),
    ("wise", "Wise", "Europe"),
    ("monzo", "Monzo", "Europe"),
    ("bolt", "Bolt", "Europe"),
    ("stripe", "Stripe", "USA"),
    ("databricks", "Databricks", "USA"),
    ("anthropic", "Anthropic", "USA"),
    ("openai", "OpenAI", "USA"),
    ("cloudflare", "Cloudflare", "USA"),
    ("figma", "Figma", "USA"),
    ("vercel", "Vercel", "USA"),
    ("datadog", "Datadog", "USA"),
    ("coinbase", "Coinbase", "USA"),
    ("atlassian", "Atlassian", "Australia"),
    ("canva", "Canva", "Australia"),
    ("careem", "Careem", "UAE / Middle East"),
    ("talabat", "Talabat", "UAE / Middle East"),
]

LEVER_BOARDS = [
    ("paypay", "PayPay", "Japan"),
    ("mistral", "Mistral AI", "Europe"),
    ("plaid", "Plaid", "USA"),
    ("meesho", "Meesho", "India"),
    ("zepto", "Zepto", "India"),
]

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "UTO-Jobs-Crawler/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))

def make_id(url):
    return "gdev_" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]

def scrape_all():
    collected = []
    for slug, company, region in GH_BOARDS:
        try:
            u = f"https://greenhouse.io{slug}/jobs"
            data = get_json(u)
            for j in data.get("jobs", [])[:25]:
                loc = (j.get("location") or {}).get("name") or region
                url = j.get("absolute_url") or ""
                if not url:
                    continue
                collected.append({
                    "id": make_id(url),
                    "title": j.get("title", "").strip(),
                    "company": company,
                    "location": loc,
                    "country": region,
                    "remote": "remote" in f"{loc} {j.get('title','')}".lower(),
                    "source": "Greenhouse ATS",
                    "sources": ["Greenhouse ATS"],
                    "url": url,
                    "posted": j.get("updated_at") or NOW_ISO,
                    "tags": [region, "Direct ATS", "Global Dev"]
                })
        except Exception:
            pass

    for slug, company, region in LEVER_BOARDS:
        try:
            u = f"https://lever.co{slug}?mode=json"
            data = get_json(u)
            for j in (data if isinstance(data, list) else [])[:25]:
                loc = (j.get("categories") or {}).get("location") or region
                url = j.get("hostedUrl") or ""
                if not url:
                    continue
                ts = datetime.fromtimestamp(j["createdAt"] / 1000, tz=timezone.utc).isoformat() if j.get("createdAt") else NOW_ISO
                collected.append({
                    "id": make_id(url),
                    "title": j.get("text", "").strip(),
                    "company": company,
                    "location": loc,
                    "country": region,
                    "remote": "remote" in f"{loc} {j.get('text','')}".lower(),
                    "source": "Lever ATS",
                    "sources": ["Lever ATS"],
                    "url": url,
                    "posted": ts,
                    "tags": [region, "Direct ATS", "Global Dev"]
                })
        except Exception:
            pass

    # Europe API (Arbeitnow)
    try:
        arb = get_json("https://arbeitnow.com")
        for j in arb.get("data", [])[:60]:
            url = j.get("url") or ""
            if not url:
                continue
            ts = datetime.fromtimestamp(j["created_at"], tz=timezone.utc).isoformat() if j.get("created_at") else NOW_ISO
            collected.append({
                "id": make_id(url),
                "title": j.get("title", "").strip(),
                "company": j.get("company_name", "EU Tech").strip(),
                "location": j.get("location") or "Europe",
                "country": "Europe",
                "remote": bool(j.get("remote")),
                "source": "Arbeitnow EU",
                "sources": ["Arbeitnow EU"],
                "url": url,
                "posted": ts,
                "tags": ["Europe", "EU Dev"] + (j.get("tags") or [])[:4]
            })
    except Exception:
        pass

    p = Path("jobs.json")
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"jobs": []}
    existing = d["jobs"] if isinstance(d, dict) else d
    seen = {x.get("url", "").split("?")[0].lower() for x in existing}
    added = [x for x in collected if x["url"].split("?")[0].lower() not in seen]
    merged = added + existing
    if isinstance(d, dict):
        d["jobs"] = merged
    else:
        d = {"jobs": merged}
    p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"GLOBAL DEV SCRAPER: +{len(added)} new Japan/USA/Europe dev roles merged (Total raw: {len(merged)})")

if __name__ == "__main__":
    scrape_all()
