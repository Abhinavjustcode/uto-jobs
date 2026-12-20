import json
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

    wwr_feeds = [
        "https://weworkremotely.com",
        "https://weworkremotely.com",
        "https://weworkremotely.com",
        "https://weworkremotely.com"
    ]
    for feed_url in wwr_feeds:
        try:
            root = ET.fromstring(_get(feed_url))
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


    # --- High-Credibility Zero-Key APIs (The Muse India/Remote + Hacker News Direct) ---
    import re
    muse_urls = [
        "https://" + "themuse.com",
        "https://" + "themuse.com",
        "https://" + "themuse.com",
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
                        "tags": ["TheMuse", "Verified Co"] + [c.get("name", "") for c in (item.get("categories") or [])[:1]],
                    })
        except Exception as e:
            print("TheMuse warning:", e)

    try:
        hn_url = "https://" + "algolia.com"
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

