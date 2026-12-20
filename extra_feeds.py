import json
import re
import urllib.request
from datetime import datetime, timezone

def _get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "UTO-Jobs-Aggregator/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def fetch_extra_jobs():
    out = []
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. WorkingNomads JSON API
    try:
        data = json.loads(_get("https://workingnomads.com"))
        for item in data[:200]:
            title = (item.get("title") or "").strip()
            company = (item.get("company_name") or "").strip()
            url = (item.get("url") or "").strip()
            loc = (item.get("location") or "Worldwide Remote").strip()
            if title and company and url.startswith("https://"):
                out.append({
                    "title": title,
                    "company": company,
                    "location": loc,
                    "country": "India" if "india" in loc.lower() else "Global",
                    "url": url,
                    "posted": item.get("pub_date") or now_iso,
                    "direct_ats": False,
                    "sources": ["WorkingNomads"],
                    "tags": ["Remote", item.get("category_name") or "Tech"],
                })
    except Exception as e:
        print("WorkingNomads warning:", e)

    # 2. The Muse Public API (India + Software Engineering + Data Science)
    muse_urls = [
        "https://themuse.com",
        "https://themuse.com",
        "https://themuse.com",
    ]
    for m_url in muse_urls:
        try:
            m_data = json.loads(_get(m_url, timeout=12))
            for item in m_data.get("results", []):
                title = (item.get("name") or "").strip()
                company = ((item.get("company") or {}).get("name") or "").strip()
                url = ((item.get("refs") or {}).get("landing_page") or "").strip()
                locs = [l.get("name", "") for l in (item.get("locations") or []) if l.get("name")]
                loc = ", ".join(locs) or "Remote / Global"
                if title and company and url.startswith("https://"):
                    out.append({
                        "title": title,
                        "company": company,
                        "location": loc,
                        "country": "India" if "india" in loc.lower() else "Global",
                        "url": url,
                        "posted": item.get("publication_date") or now_iso,
                        "direct_ats": False,
                        "sources": ["TheMuse"],
                        "tags": ["TheMuse", "Verified Co"],
                    })
        except Exception as e:
            print("TheMuse warning:", e)

    # 3. Hacker News Direct Startup Hiring Posts (Algolia API)
    try:
        hn_url = "https://algolia.com"
        hn_data = json.loads(_get(hn_url, timeout=12))
        for h in hn_data.get("hits", []):
            txt = h.get("comment_text") or ""
            m_link = re.search(r'href="(https://[^"]+)"', txt)
            if not m_link:
                continue
            url = m_link.group(1)
            if "ycombinator.com" in url:
                continue
            clean = re.sub(r"<[^>]+>", " ", txt).strip()
            comp = clean.split("|")[0][:65].strip() if "|" in clean else clean[:45].strip()
            out.append({
                "title": "Software / AI Engineer (YC & HN Direct Hiring)",
                "company": comp or "HN Startup",
                "location": "Remote / Global",
                "country": "India" if "india" in clean.lower() else "Global",
                "url": url,
                "posted": h.get("created_at") or now_iso,
                "direct_ats": any(d in url for d in ("greenhouse.io", "lever.co", "ashbyhq.com", "workable.com")),
                "sources": ["HN Direct"],
                "tags": ["HN Direct", "Startup"],
            })
    except Exception as e:
        print("HN Direct warning:", e)

    return out
