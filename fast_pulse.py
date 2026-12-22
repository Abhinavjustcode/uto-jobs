import json, subprocess, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(".")
JOBS_FILE = ROOT / "jobs.json"
LEDGER_FILE = ROOT / "discovered_ledger.json"

FAST_BOARDS = [
    ("Greenhouse", "databricks", "https://greenhouse.io"),
    ("Greenhouse", "rubrik", "https://greenhouse.io"),
    ("Greenhouse", "mongodb", "https://greenhouse.io"),
    ("Greenhouse", "stripe", "https://greenhouse.io"),
    ("Greenhouse", "gitlab", "https://greenhouse.io"),
    ("Greenhouse", "anthropic", "https://greenhouse.io"),
    ("Greenhouse", "figma", "https://greenhouse.io"),
    ("Greenhouse", "cloudflare", "https://greenhouse.io"),
    ("Greenhouse", "coinbase", "https://greenhouse.io"),
    ("Greenhouse", "scaleai", "https://greenhouse.io"),
    ("Greenhouse", "airtable", "https://greenhouse.io"),
    ("Greenhouse", "discord", "https://greenhouse.io"),
    ("Greenhouse", "notion", "https://greenhouse.io"),
    ("Greenhouse", "dropbox", "https://greenhouse.io"),
    ("Greenhouse", "elastic", "https://greenhouse.io"),
    ("Ashby", "linear", "https://ashbyhq.com"),
    ("Ashby", "perplexity", "https://ashbyhq.com"),
    ("Ashby", "ramp", "https://ashbyhq.com"),
    ("Ashby", "vanta", "https://ashbyhq.com"),
    ("Ashby", "elevenlabs", "https://ashbyhq.com"),
    ("RemoteOK", "remoteok", "https://remoteok.com"),
    ("Himalayas", "himalayas", "https://himalayas.app"),
]

INDIA_HINTS = ("india", "bengaluru", "bangalore", "hyderabad", "mumbai", "pune", "delhi", "noida", "gurugram", "gurgaon", "chennai")

def fetch_one(src_type, slug, url, now_iso):
    out = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "UTOJobs-FastPulse/2.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=6).read().decode("utf-8"))
        if src_type == "Greenhouse":
            for j in data.get("jobs", []):
                loc = (j.get("location") or {}).get("name") or "Remote"
                is_in = any(k in loc.lower() for k in INDIA_HINTS)
                out.append({
                    "id": f"gh-{slug}-{j.get('id')}",
                    "title": j.get("title", ""),
                    "company": slug.capitalize(),
                    "location": loc,
                    "country": "India" if is_in else ("Remote" if "remote" in loc.lower() else "Global"),
                    "remote": "remote" in loc.lower(),
                    "level": "senior" if "senior" in j.get("title", "").lower() else ("intern" if "intern" in j.get("title", "").lower() else "mid"),
                    "category": "Engineering",
                    "source": "Greenhouse Direct",
                    "url": j.get("absolute_url", ""),
                    "posted": j.get("updated_at") or now_iso,
                    "discovered_at": now_iso,
                })
        elif src_type == "Ashby":
            for j in data.get("jobs", []):
                loc = j.get("location") or "Remote"
                is_in = any(k in loc.lower() for k in INDIA_HINTS)
                out.append({
                    "id": f"ashby-{slug}-{j.get('id')}",
                    "title": j.get("title", ""),
                    "company": slug.capitalize(),
                    "location": loc,
                    "country": "India" if is_in else ("Remote" if j.get("isRemote") else "Global"),
                    "remote": bool(j.get("isRemote")) or "remote" in loc.lower(),
                    "level": "senior" if "senior" in j.get("title", "").lower() else "mid",
                    "category": j.get("department") or "Engineering",
                    "source": "Ashby Direct",
                    "url": j.get("jobUrl", ""),
                    "posted": j.get("publishedAt") or now_iso,
                    "discovered_at": now_iso,
                })
        elif src_type == "RemoteOK" and isinstance(data, list):
            for j in data[1:61]:
                if not isinstance(j, dict) or not j.get("url"):
                    continue
                out.append({
                    "id": f"rok-{j.get('id')}",
                    "title": j.get("position", ""),
                    "company": j.get("company", ""),
                    "location": j.get("location") or "Remote",
                    "country": "Remote",
                    "remote": True,
                    "level": "senior" if "senior" in j.get("position", "").lower() else "mid",
                    "category": "Engineering",
                    "source": "RemoteOK",
                    "url": j.get("url", ""),
                    "posted": j.get("date") or now_iso,
                    "discovered_at": now_iso,
                })
        elif src_type == "Himalayas":
            for j in data.get("jobs", []):
                out.append({
                    "id": f"him-{j.get('guid') or j.get('applicationLink')}",
                    "title": j.get("title", ""),
                    "company": j.get("companyName", ""),
                    "location": "Remote",
                    "country": "Remote",
                    "remote": True,
                    "level": "mid",
                    "category": "Engineering",
                    "source": "Himalayas",
                    "url": j.get("applicationLink", ""),
                    "posted": now_iso,
                    "discovered_at": now_iso,
                })
    except Exception:
        pass
    return out

def main():
    t0 = time.time()
    now_iso = datetime.now(timezone.utc).isoformat()
    master = {}
    if JOBS_FILE.exists():
        raw = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
        for j in (raw.get("jobs", raw) if isinstance(raw, dict) else raw):
            u = str(j.get("url") or j.get("id") or "").strip()
            if u:
                master[u] = j

    ledger = json.loads(LEDGER_FILE.read_text(encoding="utf-8")) if LEDGER_FILE.exists() else {}
    added = 0
    with ThreadPoolExecutor(max_workers=16) as pool:
        futs = [pool.submit(fetch_one, s, sl, u, now_iso) for s, sl, u in FAST_BOARDS]
        for fut in as_completed(futs):
            for j in fut.result():
                u = str(j.get("url") or "").strip()
                if not u:
                    continue
                if u in ledger:
                    j["discovered_at"] = ledger[u]
                else:
                    ledger[u] = now_iso
                    j["discovered_at"] = now_iso
                    added += 1
                if u not in master:
                    master[u] = j

    jobs_list = list(master.values())
    JOBS_FILE.write_text(json.dumps({"generated_at": now_iso, "total": len(jobs_list), "jobs": jobs_list}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    LEDGER_FILE.write_text(json.dumps(ledger, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if (ROOT / "finalize_jobs.py").exists():
        subprocess.run(["python3", "finalize_jobs.py"], check=False)
    print(f"FAST PULSE DONE in {round(time.time() - t0, 2)}s | +{added} brand-new jobs | Total: {len(jobs_list)}")

if __name__ == "__main__":
    main()
