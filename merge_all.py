import json, subprocess, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(".")
JOBS_FILE = ROOT / "jobs.json"
LEDGER_FILE = ROOT / "discovered_ledger.json"
HEALTH_FILE = ROOT / "pipeline_health.json"

SCRAPERS = [
    ("core_ats", ["python3", "sync_jobs.py", "--region", "all"], 140),
    ("india_ats", ["python3", "india_ats_crawler.py"], 90),
    ("india_boost", ["python3", "india_discovery_boost.py"], 75),
    ("wellfound", ["python3", "wellfound_scraper.py"], 75),
    ("global_dev", ["python3", "global_dev_scraper.py"], 75),
    ("extra_feeds", ["python3", "extra_feeds.py"], 60),
    ("turbo_feeds", ["python3", "turbo_feeds.py"], 60),
    ("jobspy_india", ["python3", "jobspy_india.py"], 90),
    ("ncs_india", ["python3", "fetch_ncs_india.py"], 60),
]

def load_jobs_map(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("jobs", raw) if isinstance(raw, dict) else raw
        out = {}
        for j in items:
            if not isinstance(j, dict):
                continue
            key = str(j.get("url") or j.get("id") or "").strip()
            if key:
                out[key] = j
        return out
    except Exception:
        return {}

def run_isolated_scraper(name: str, cmd: list, timeout_sec: int, work_dir: Path) -> dict:
    script = ROOT / cmd[1]
    if not script.exists():
        return {"name": name, "status": "missing", "count": 0, "sec": 0.0, "jobs": {}}
    t0 = time.time()
    # Seed isolated working copy of jobs.json so scrapers that merge-in-place preserve existing rows
    if JOBS_FILE.exists():
        (work_dir / "jobs.json").write_bytes(JOBS_FILE.read_bytes())
    try:
        res = subprocess.run(
            cmd,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        extracted = load_jobs_map(work_dir / "jobs.json")
        return {
            "name": name,
            "status": "ok" if res.returncode == 0 else f"exit_{res.returncode}",
            "count": len(extracted),
            "sec": round(time.time() - t0, 2),
            "jobs": extracted,
        }
    except subprocess.TimeoutExpired:
        extracted = load_jobs_map(work_dir / "jobs.json")
        return {"name": name, "status": "timeout", "count": len(extracted), "sec": float(timeout_sec), "jobs": extracted}
    except Exception as exc:
        return {"name": name, "status": f"err:{type(exc).__name__}", "count": 0, "sec": round(time.time() - t0, 2), "jobs": {}}

def main():
    t_start = time.time()
    now_iso = datetime.now(timezone.utc).isoformat()
    master = load_jobs_map(JOBS_FILE)
    initial_count = len(master)

    # Load persistent discovery ledger so original discovered_at timestamps are never overwritten
    ledger = {}
    if LEDGER_FILE.exists():
        try:
            ledger = json.loads(LEDGER_FILE.read_text(encoding="utf-8"))
        except Exception:
            ledger = {}

    tmp_base = ROOT / ".tmp_merge"
    tmp_base.mkdir(exist_ok=True)

    # Symlink read-only reference files into isolated worker dirs
    ref_files = [p.name for p in ROOT.glob("*.py")] + ["india_companies.txt", "jobs_state.json", "jobs.india_ats.json"]

    telemetry = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {}
        for name, cmd, timeout_sec in SCRAPERS:
            wdir = tmp_base / name
            wdir.mkdir(exist_ok=True)
            for rf in ref_files:
                src = ROOT / rf
                dst = wdir / rf
                if src.exists() and not dst.exists():
                    try:
                        dst.symlink_to(src.resolve())
                    except Exception:
                        pass
            futures[pool.submit(run_isolated_scraper, name, cmd, timeout_sec, wdir)] = name

        for fut in as_completed(futures):
            r = fut.result()
            telemetry.append({k: v for k, v in r.items() if k != "jobs"})
            for k, job in r["jobs"].items():
                if k in ledger:
                    job["discovered_at"] = ledger[k]
                else:
                    disc = job.get("discovered_at") or now_iso
                    ledger[k] = disc
                    job["discovered_at"] = disc
                # Prefer richer record if duplicate URL exists
                if k not in master or len(json.dumps(job)) > len(json.dumps(master[k])):
                    master[k] = job

    # Write merged pool and run finalize_jobs.py for spam filtering, validation & strict latest-first sort
    merged_list = list(master.values())
    JOBS_FILE.write_text(
        json.dumps({"generated_at": now_iso, "total": len(merged_list), "jobs": merged_list}, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )
    LEDGER_FILE.write_text(json.dumps(ledger, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

    if (ROOT / "finalize_jobs.py").exists():
        subprocess.run(["python3", "finalize_jobs.py"], check=False)

    final_map = load_jobs_map(JOBS_FILE)
    sources, companies = {}, set()
    for j in final_map.values():
        s = str(j.get("source") or "Direct ATS")
        sources[s] = sources.get(s, 0) + 1
        if j.get("company"):
            companies.add(str(j["company"]).strip().lower())

    health = {
        "updated_at": now_iso,
        "duration_sec": round(time.time() - t_start, 2),
        "initial_jobs": initial_count,
        "final_jobs": len(final_map),
        "active_companies": len(companies),
        "sources": dict(sorted(sources.items(), key=lambda x: x[1], reverse=True)),
        "workers": sorted(telemetry, key=lambda x: x["name"]),
    }
    HEALTH_FILE.write_text(json.dumps(health, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CTO MERGE COMPLETE in {health['duration_sec']}s | {health['final_jobs']} jobs across {health['active_companies']} companies | Sources: {health['sources']}")

if __name__ == "__main__":
    main()
