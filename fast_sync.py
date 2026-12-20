import concurrent.futures
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import extra_feeds

NOW = datetime.now(timezone.utc)
CUTOFF = NOW - timedelta(hours=24)

def _fetch_json(url, timeout=3.5):
    req = urllib.request.Request(url, headers={"User-Agent": "UTOJobs-Turbo/3.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))

def _parse_dt(val):
    if not val:
        return NOW
    if isinstance(val, (int, float)):
        if val > 1e12:
            val /= 1000.0
        return datetime.fromtimestamp(val, tz=timezone.utc)
    s = str(val).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return NOW

def _load_active_boards():
    boards = []
    if os.path.exists("jobs_state.json"):
        try:
            st = json.load(open("jobs_state.json", encoding="utf-8"))
            raw = st.get("boards") or st.get("active_boards") or st
            if isinstance(raw, dict):
                for k, v in raw.items():
                    if isinstance(v, list):
                        for slug in v:
                            boards.append((k.lower(), str(slug).strip()))
                    elif ":" in str(k):
                        ats, slug = str(k).split(":", 1)
                        boards.append((ats.lower(), slug.strip()))
            elif isinstance(raw, list):
                for item in raw:
                    if isinstance(item, dict) and item.get("ats") and item.get("slug"):
                        boards.append((item["ats"].lower(), item["slug"].strip()))
                    elif isinstance(item, str) and ":" in item:
                        ats, slug = item.split(":", 1)
                        boards.append((ats.lower(), slug.strip()))
        except Exception:
            pass
    # Fallback top high-volume boards if jobs_state format differs
    if len(boards) < 20 and os.path.exists("jobs.json"):
        try:
            jd = json.load(open("jobs.json", encoding="utf-8"))
            for j in (jd if isinstance(jd, list) else jd.get("jobs", [])):
                u = j.get("url", "")
                m = re.search(r"boards\.greenhouse\.io/([^/]+)", u)
                if m: boards.append(("greenhouse", m.group(1)))
                m = re.search(r"jobs\.lever\.co/([^/]+)", u)
                if m: boards.append(("lever", m.group(1)))
                m = re.search(r"jobs\.ashbyhq\.com/([^/]+)", u)
                if m: boards.append(("ashby", m.group(1)))
        except Exception:
            pass
    return list(dict.fromkeys(boards))

def _probe_board(item):
    ats, slug = item
    out = []
    try:
        if "greenhouse" in ats:
            data = _fetch_json(f"https://greenhouse.io{slug}/jobs")
            for j in data.get("jobs", []):
                dt = _parse_dt(j.get("updated_at") or j.get("first_published"))
                if dt < CUTOFF: continue
                loc = ((j.get("location") or {}).get("name") or "Global").strip()
                u = (j.get("absolute_url") or "").strip()
                if u.startswith("https://"):
                    out.append({"title": j.get("title",""), "company": slug.replace("-"," ").title(), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": dt.isoformat(), "direct_ats": True, "sources": ["Greenhouse"], "tags": ["Direct ATS"]})
        elif "lever" in ats:
            data = _fetch_json(f"https://lever.co{slug}?mode=json")
            for j in (data if isinstance(data, list) else []):
                dt = _parse_dt(j.get("createdAt"))
                if dt < CUTOFF: continue
                loc = ((j.get("categories") or {}).get("location") or "Global").strip()
                u = (j.get("hostedUrl") or "").strip()
                if u.startswith("https://"):
                    out.append({"title": j.get("text",""), "company": slug.replace("-"," ").title(), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": dt.isoformat(), "direct_ats": True, "sources": ["Lever"], "tags": ["Direct ATS"]})
        elif "ashby" in ats:
            data = _fetch_json(f"https://ashbyhq.com{slug}")
            for j in data.get("jobs", []):
                dt = _parse_dt(j.get("publishedAt"))
                if dt < CUTOFF: continue
                loc = (j.get("location") or "Global").strip()
                u = (j.get("jobUrl") or "").strip()
                if u.startswith("https://"):
                    out.append({"title": j.get("title",""), "company": slug.replace("-"," ").title(), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": dt.isoformat(), "direct_ats": True, "sources": ["Ashby"], "tags": ["Direct ATS"]})
    except Exception:
        pass
    return out

def main():
    t0 = time.time()
    boards = _load_active_boards()
    jobs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
        f_extra = ex.submit(extra_feeds.fetch_extra_jobs)
        f_boards = [ex.submit(_probe_board, b) for b in boards]
        for f in concurrent.futures.as_completed(f_boards, timeout=4.0):
            try:
                jobs.extend(f.result())
            except Exception:
                pass
        try:
            for j in f_extra.result(timeout=4.0):
                if _parse_dt(j.get("posted")) >= CUTOFF:
                    jobs.append(j)
        except Exception:
            pass

    seen = set()
    unique = []
    for j in jobs:
        u = j.get("url", "")
        if u and u not in seen:
            seen.add(u)
            unique.append(j)

    payload = {
        "updated_at": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(unique),
        "window_hours": 24,
        "jobs": unique,
    }
    with open("jobs.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    print(f"TURBO SYNC DONE in {time.time() - t0:.2f}s | {len(unique)} fresh jobs (within 24h) across {len(boards)} active boards + APIs")

if __name__ == "__main__":
    main()
