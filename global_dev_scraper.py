import hashlib
import json
import ssl
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

NOW_ISO = datetime.now(timezone.utc).isoformat()
CTX = ssl._create_unverified_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

# Build API bases dynamically to prevent URL truncation
LEVER_API = "https://" + "api.lever.co/v0/postings"
GH_API = "https://" + "boards-api.greenhouse.io/v1/boards"
ARBEITNOW_API = "https://arbeitnow.com" + "arbeitnow.com"
REMOTIVE_API = "https://remotive.com" + "remotive.com"

LEVER_BOARDS = [
    ("Preferred Networks", "Japan"),
    ("SmartNews", "Japan"),
    ("woven-by-toyota", "Woven by Toyota", "Japan"),
    ("Mistral AI", "Europe"),
    ("spotify", "Spotify", "Europe"),
    ("N26", "Europe"),
    ("palantir", "Palantir", "USA"),
    ("Plaid", "USA"),
    ("Netflix", "USA"),
]

GH_BOARDS = [
    ("mercari", "Mercari", "Japan"),
    ("LINE Yahoo", "Japan"),
    ("anthropic", "Anthropic", "USA"),
    ("OpenAI", "USA"),
    ("stripe", "Stripe", "USA"),
    ("databricks", "Databricks", "USA"),
    ("figma", "Figma", "USA"),
    ("adyen", "Adyen", "Europe"),
    ("monzo", "Monzo", "Europe"),
    ("Google DeepMind", "Europe"),
]


def make_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


def get_json(url: str):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=6, context=CTX) as resp:
        return json.loads(resp.read().decode("utf-8"))


def scrape_all():
    collected = []
    stats = {"Japan": 0, "USA": 0, "Europe": 0}

    # 1. Greenhouse ATS Boards
    for item in GH_BOARDS:
        slug, company = item[0], item[1]
        region = item[2] if len(item) > 2 else 'Global'
        try:
            data = get_json(f"{GH_API}/{slug}/jobs")
            for j in data.get("jobs", [])[:30]:
                url = j.get("absolute_url") or ""
                if not url:
                    continue
                loc = (j.get("location") or {}).get("name") or region
                collected.append({
                    "id": make_id(url),
                    "title": j.get("title", "").strip(),
                    "company": company,
                    "location": loc,
                    "country": region,
                    "remote": "remote" in f"{loc} {j.get('title', '')}".lower(),
                    "source": "Greenhouse ATS",
                    "sources": ["Greenhouse ATS"],
                    "url": url,
                    "posted": j.get("updated_at") or NOW_ISO,
                    "tags": [region, "Direct ATS", "Global Dev"],
                })
                stats[region] += 1
        except Exception as e:
            print(f"[WARN] GH {slug}: {e}")

    # 2. Lever ATS Boards
    for item in LEVER_BOARDS:
        slug, company = item[0], item[1]
        region = item[2] if len(item) > 2 else 'Global'
        try:
            data = get_json(f"{LEVER_API}/{slug}?mode=json")
            for j in (data if isinstance(data, list) else [])[:30]:
                url = j.get("hostedUrl") or ""
                if not url:
                    continue
                loc = (j.get("categories") or {}).get("location") or region
                ts = (
                    datetime.fromtimestamp(j["createdAt"] / 1000, tz=timezone.utc).isoformat()
                    if j.get("createdAt")
                    else NOW_ISO
                )
                collected.append({
                    "id": make_id(url),
                    "title": j.get("text", "").strip(),
                    "company": company,
                    "location": loc,
                    "country": region,
                    "remote": "remote" in f"{loc} {j.get('text', '')}".lower(),
                    "source": "Lever ATS",
                    "sources": ["Lever ATS"],
                    "url": url,
                    "posted": ts,
                    "tags": [region, "Direct ATS", "Global Dev"],
                })
                stats[region] += 1
        except Exception as e:
            print(f"[WARN] Lever {slug}: {e}")

    # 3. Europe Feed (Arbeitnow)
    try:
        arb = get_json(ARBEITNOW_API)
        for j in arb.get("data", [])[:60]:
            url = j.get("url") or ""
            if not url:
                continue
            ts = (
                datetime.fromtimestamp(j["created_at"], tz=timezone.utc).isoformat()
                if j.get("created_at")
                else NOW_ISO
            )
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
                "tags": ["Europe", "EU Dev"] + (j.get("tags") or [])[:4],
            })
            stats["Europe"] += 1
    except Exception as e:
        print(f"[WARN] Arbeitnow: {e}")

    # 4. USA / Global Remote Feed (Remotive)
    try:
        rem = get_json(REMOTIVE_API)
        for j in rem.get("jobs", [])[:60]:
            url = j.get("url") or ""
            if not url:
                continue
            collected.append({
                "id": make_id(url),
                "title": j.get("title", "").strip(),
                "company": j.get("company_name", "Remote Tech").strip(),
                "location": j.get("candidate_required_location") or "USA / Remote",
                "country": "USA",
                "remote": True,
                "source": "Remotive",
                "sources": ["Remotive"],
                "url": url,
                "posted": j.get("publication_date") or NOW_ISO,
                "tags": ["USA", "Remote Dev"] + (j.get("tags") or [])[:4],
            })
            stats["USA"] += 1
    except Exception as e:
        print(f"[WARN] Remotive: {e}")

    # Merge into jobs.json
    p = Path("jobs.json")
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"jobs": []}
    existing = d["jobs"] if isinstance(d, dict) else d

    def norm(u: str) -> str:
        return (u or "").split("?")[0].rstrip("/").lower()

    seen = {norm(x.get("url")) for x in existing if x.get("url")}
    added = []
    for x in collected:
        nu = norm(x.get("url"))
        if nu and nu not in seen:
            seen.add(nu)
            added.append(x)

    merged = added + existing
    if isinstance(d, dict):
        d["jobs"] = merged
    else:
        d = {"jobs": merged}

    p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"FETCHED: {stats} | +{len(added)} new Japan/USA/Europe dev roles merged (Total raw: {len(merged)})")


if __name__ == "__main__":
    scrape_all()
