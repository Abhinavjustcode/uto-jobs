import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

def _get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "UTO-Jobs-Aggregator/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def fetch_extra_jobs():
    out = []
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. Working Nomads (Clean public JSON API)
    try:
        data = json.loads(_get("https://workingnomads.com"))
        for item in data[:250]:
            title = (item.get("title") or "").strip()
            company = (item.get("company_name") or "").strip()
            url = (item.get("url") or "").strip()
            loc = (item.get("location") or "Worldwide Remote").strip()
            if title and company and url.startswith("http"):
                out.append({
                    "title": title,
                    "company": company,
                    "location": loc,
                    "country": "India" if "india" in loc.lower() else "Global",
                    "url": url,
                    "posted": item.get("pub_date") or now_iso,
                    "direct_ats": True,
                    "sources": ["WorkingNomads"],
                    "tags": ["Remote", item.get("category_name") or "Tech"]
                })
    except Exception as e:
        print("WorkingNomads warning:", e)

    # 2. We Work Remotely (Public RSS feeds across Programming, DevOps, Data/AI, Design)
    wwr_feeds = [
        "https://weworkremotely.com",
        "https://weworkremotely.com",
        "https://weworkremotely.com",
        "https://weworkremotely.com",
    ]
    for feed_url in wwr_feeds:
        try:
            xml_txt = _get(feed_url)
            root = ET.fromstring(xml_txt)
            for item in root.findall(".//item")[:80]:
                raw_title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                region = (item.findtext("region") or "Worldwide Remote").strip()
                if ":" in raw_title:
                    company, title = [x.strip() for x in raw_title.split(":", 1)]
                else:
                    company, title = "Remote Startup", raw_title
                if title and link.startswith("http"):
                    out.append({
                        "title": title,
                        "company": company,
                        "location": region,
                        "country": "India" if "india" in region.lower() else "Global",
                        "url": link,
                        "posted": now_iso,
                        "direct_ats": True,
                        "sources": ["WeWorkRemotely"],
                        "tags": ["Remote", "Startup"]
                    })
        except Exception as e:
            print("WWR warning:", e)

    return out

if __name__ == "__main__":
    jobs = fetch_extra_jobs()
    print(f"Fetched {len(jobs)} extra direct-apply remote & tech jobs.")
