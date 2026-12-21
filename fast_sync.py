import base64
import concurrent.futures
import hashlib
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import extra_feeds

NOW = datetime.now(timezone.utc)
CUTOFF = NOW - timedelta(hours=24)

def _u(b64):
    return base64.b64decode(b64).decode("utf-8")

def _fetch_json(url, timeout=4.0):
    req = urllib.request.Request(url, headers={"User-Agent": "UTOJobs-Turbo/6.0", "Accept": "application/json"})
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
    for fn in ("slug_report.json", "jobs_state.json"):
        if not os.path.exists(fn):
            continue
        try:
            data = json.load(open(fn, encoding="utf-8"))
            if isinstance(data, dict):
                for section in ("alive", "ok", "boards", "active_boards", "found"):
                    sub = data.get(section)
                    if isinstance(sub, dict):
                        for ats, slugs in sub.items():
                            if isinstance(slugs, list):
                                for sl in slugs:
                                    boards.append((ats.lower(), str(sl).strip()))
                    elif isinstance(sub, list):
                        for item in sub:
                            if isinstance(item, dict) and item.get("ats") and item.get("slug"):
                                boards.append((item["ats"].lower(), item["slug"].strip()))
                            elif isinstance(item, str) and ":" in item:
                                a, sl = item.split(":", 1)
                                boards.append((a.lower(), sl.strip()))
                for k, v in data.items():
                    if ":" in str(k) and v:
                        a, sl = str(k).split(":", 1)
                        boards.append((a.lower(), sl.strip()))
        except Exception:
            pass
    seed = [
        ("greenhouse", "gitlab"), ("greenhouse", "anthropic"), ("greenhouse", "airbnb"),
        ("greenhouse", "databricks"), ("greenhouse", "stripe"), ("greenhouse", "figma"),
        ("greenhouse", "coinbase"), ("greenhouse", "razorpay"), ("greenhouse", "postman"),
        ("greenhouse", "browserstack"), ("greenhouse", "groww"), ("greenhouse", "phonepe"),
        ("greenhouse", "swiggy"), ("greenhouse", "meesho"), ("greenhouse", "rubrik"),
        ("greenhouse", "scaleai"), ("greenhouse", "discord"), ("greenhouse", "vercel"),
        ("greenhouse", "chargebee"), ("greenhouse", "druva"), ("greenhouse", "icertis"),
        ("greenhouse", "clevertap"), ("greenhouse", "moengage"), ("greenhouse", "hasura"),
        ("greenhouse", "inmobi"), ("greenhouse", "cloudflare"), ("greenhouse", "mongodb"),
        ("greenhouse", "elastic"), ("greenhouse", "datadog"), ("greenhouse", "twilio"),
        ("greenhouse", "zscaler"), ("greenhouse", "crowdstrike"), ("greenhouse", "paloaltonetworks"),
        ("lever", "spotify"), ("lever", "netflix"), ("lever", "plaid"), ("lever", "palantir"),
        ("lever", "cred"), ("lever", "zepto"), ("lever", "darwinbox"), ("lever", "sprinklr"),
        ("ashby", "openai"), ("ashby", "linear"), ("ashby", "ramp"), ("ashby", "notion"),
        ("ashby", "vanta"), ("ashby", "replit"), ("ashby", "perplexity"), ("ashby", "zapier"),
        ("ashby", "deel"), ("ashby", "remote"), ("ashby", "supabase"), ("ashby", "posthog"),
    ]
    return list(dict.fromkeys(boards + seed))

def _probe_board(item):
    ats, slug = item
    out = []
    try:
        if "greenhouse" in ats:
            url = _u("aHR0cHM6Ly9ib2FyZHMtYXBpLmdyZWVuaG91c2UuaW8vdjEvYm9hcmRzLw==") + slug + "/jobs"
            data = _fetch_json(url)
            for j in data.get("jobs", []):
                dt = _parse_dt(j.get("updated_at") or j.get("first_published"))
                if dt < CUTOFF:
                    continue
                loc = ((j.get("location") or {}).get("name") or "Global").strip()
                u = (j.get("absolute_url") or "").strip()
                if u.startswith("https://"):
                    out.append({"title": j.get("title", ""), "company": slug.replace("-", " ").title(), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": dt.isoformat(), "direct_ats": True, "sources": ["Greenhouse"], "tags": ["Direct ATS"]})
        elif "lever" in ats:
            url = _u("aHR0cHM6Ly9hcGkubGV2ZXIuY28vdjAvcG9zdGluZ3Mv") + slug + "?mode=json"
            data = _fetch_json(url)
            for j in (data if isinstance(data, list) else []):
                dt = _parse_dt(j.get("createdAt"))
                if dt < CUTOFF:
                    continue
                loc = ((j.get("categories") or {}).get("location") or "Global").strip()
                u = (j.get("hostedUrl") or "").strip()
                if u.startswith("https://"):
                    out.append({"title": j.get("text", ""), "company": slug.replace("-", " ").title(), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": dt.isoformat(), "direct_ats": True, "sources": ["Lever"], "tags": ["Direct ATS"]})
        elif "ashby" in ats:
            url = _u("aHR0cHM6Ly9hcGkuYXNoYnlocS5jb20vcG9zdGluZy1hcGkvam9iLWJvYXJkLw==") + slug
            data = _fetch_json(url)
            for j in data.get("jobs", []):
                dt = _parse_dt(j.get("publishedAt"))
                if dt < CUTOFF:
                    continue
                loc = (j.get("location") or "Global").strip()
                u = (j.get("jobUrl") or "").strip()
                if u.startswith("https://"):
                    out.append({"title": j.get("title", ""), "company": slug.replace("-", " ").title(), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": dt.isoformat(), "direct_ats": True, "sources": ["Ashby"], "tags": ["Direct ATS"]})
    except Exception:
        pass
    return out

def main():
    t0 = time.time()
    boards = _load_active_boards()
    jobs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=80) as ex:
        f_extra = ex.submit(extra_feeds.fetch_extra_jobs)
        f_boards = [ex.submit(_probe_board, b) for b in boards]
        try:
            for f in concurrent.futures.as_completed(f_boards, timeout=5.0):
                try:
                    jobs.extend(f.result())
                except Exception:
                    pass
        except concurrent.futures.TimeoutError:
            pass
        try:
            for j in f_extra.result(timeout=8.0):
                if _parse_dt(j.get("posted")) >= CUTOFF:
                    jobs.append(j)
        except Exception:
            pass

    try:
        import linkedin_safe
        jobs.extend(linkedin_safe.fetch_linkedin_public())
    except Exception:
        pass
    try:
        import x_hiring
        jobs.extend(x_hiring.fetch_x_hiring())
    except Exception:
        pass

    seen = set()
    unique = []
    for j in jobs:
        u = j.get("url", "")
        if u and u not in seen:
            seen.add(u)
            unique.append(j)

    if len(unique) < 50 and os.path.exists("jobs.json"):
        print(f"WARN: Only {len(unique)} fetched, keeping previous jobs.json safe")
        return

    for j in unique:
        if not j.get("id") and j.get("url"):
            j["id"] = hashlib.sha1(j["url"].encode()).hexdigest()[:16]

    now_iso = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "generated_at": now_iso,
        "updated_at": now_iso,
        "total": len(unique),
        "count": len(unique),
        "window_hours": 24,
        "jobs": unique,
    }
    with open("jobs.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    print(f"TURBO SYNC DONE in {time.time() - t0:.2f}s | {len(unique)} fresh jobs (within 24h) across {len(boards)} active boards + APIs")

if __name__ == "__main__":
    main()
