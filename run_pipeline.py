#!/usr/bin/env python3
"""Phase 1 & 2: Single atomic writer pipeline with shard isolation, honest timestamps, and zero-wipe guards."""
import json
import os
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from ledger_utils import load_ledger, normalize_url, rebuild_first_seen_from_git, save_ledger_atomic

ROOT = Path(".")
SHARDS_DIR = ROOT / "shards"
LAST_GOOD_DIR = ROOT / "last_good"
JOBS_FILE = ROOT / "jobs.json"
HEALTH_FILE = ROOT / "pipeline_health.json"

MIN_GENERAL_JOBS = 200
MAX_DROP_RATIO = 0.30

# Isolated scrapers: each runs in its own working directory and writes its own shard
SOURCES = [
    ("greenhouse_lever_ashby", ["python3", "sync_jobs.py", "--region", "all"], 90, 7),
    ("india_ats", ["python3", "india_ats_crawler.py"], 60, 7),
    ("india_boost", ["python3", "india_discovery_boost.py"], 60, 5),
    ("wellfound", ["python3", "wellfound_scraper.py"], 60, 7),
    ("global_dev", ["python3", "global_dev_scraper.py"], 60, 7),
    ("extra_feeds", ["python3", "extra_feeds.py"], 45, 5),
    ("turbo_feeds", ["python3", "turbo_feeds.py"], 45, 5),
    ("ncs_india", ["python3", "fetch_ncs_india.py"], 45, 7),
]

def read_jobs_list(path: Path) -> list:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("jobs", raw) if isinstance(raw, dict) else raw
        return [x for x in items if isinstance(x, dict) and x.get("url")]
    except Exception:
        return []

def atomic_write_json(target: Path, payload: dict) -> None:
    tmp = target.with_suffix(".json.tmp")
    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    json.loads(text)  # validate before rename
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, target)

def run_shard(name: str, cmd: list, timeout_sec: int) -> dict:
    script = ROOT / cmd[1]
    shard_path = SHARDS_DIR / f"{name}.json"
    if not script.exists():
        return {"name": name, "status": "missing", "count": len(read_jobs_list(shard_path)), "sec": 0.0}

    wdir = ROOT / ".tmp_shards" / name
    wdir.mkdir(parents=True, exist_ok=True)
    for rf in list(ROOT.glob("*.py")) + ["india_companies.txt", "jobs_state.json"]:
        src = ROOT / rf if isinstance(rf, str) else rf
        dst = wdir / src.name
        if src.exists() and not dst.exists():
            try:
                dst.symlink_to(src.resolve())
            except Exception:
                pass

    # Seed empty jobs.json in isolated worker dir so script only outputs what it fetches
    (wdir / "jobs.json").write_text('{"jobs":[]}', encoding="utf-8")
    t0 = time.time()
    try:
        res = subprocess.run(cmd, cwd=str(wdir), capture_output=True, text=True, timeout=timeout_sec, check=False)
        items = read_jobs_list(wdir / "jobs.json")
        if items:
            atomic_write_json(shard_path, {"source": name, "updated_at": datetime.now(timezone.utc).isoformat(), "jobs": items})
            status = "ok"
        else:
            status = f"empty_kept_prev({res.returncode})"
        return {"name": name, "status": status, "count": len(read_jobs_list(shard_path)), "sec": round(time.time() - t0, 2)}
    except subprocess.TimeoutExpired:
        items = read_jobs_list(wdir / "jobs.json")
        if items:
            atomic_write_json(shard_path, {"source": name, "updated_at": datetime.now(timezone.utc).isoformat(), "jobs": items})
        return {"name": name, "status": "timeout_kept_prev", "count": len(read_jobs_list(shard_path)), "sec": float(timeout_sec)}
    except Exception as exc:
        return {"name": name, "status": f"err:{type(exc).__name__}", "count": len(read_jobs_list(shard_path)), "sec": round(time.time() - t0, 2)}

def main():
    t0 = time.time()
    SHARDS_DIR.mkdir(exist_ok=True)
    LAST_GOOD_DIR.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    prev_jobs = read_jobs_list(JOBS_FILE)
    prev_count = len(prev_jobs)

    ledger = load_ledger()
    if not ledger:
        ledger = rebuild_first_seen_from_git(120)

    telemetry = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(run_shard, n, c, to): n for n, c, to, _ in SOURCES}
        for fut in as_completed(futs):
            telemetry.append(fut.result())

    # Merge previous jobs + all shards (including optional shards/mac_indeed.json) by normalized URL
    pool_map = {}
    for j in prev_jobs:
        nu = normalize_url(j.get("url", ""))
        if nu:
            pool_map[nu] = j

    for shard_file in sorted(SHARDS_DIR.glob("*.json")):
        for j in read_jobs_list(shard_file):
            nu = normalize_url(j.get("url", ""))
            if not nu:
                continue
            if nu not in pool_map or len(json.dumps(j)) > len(json.dumps(pool_map[nu])):
                pool_map[nu] = j

    # Enforce honest first_seen (immutable) and expire >10 day old jobs
    cutoff_iso = (now - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    merged = []
    for nu, j in pool_map.items():
        if nu not in ledger:
            ledger[nu] = str(j.get("first_seen") or j.get("posted") or now_iso)
        j["first_seen"] = ledger[nu]
        j["discovered_at"] = ledger[nu]
        # Keep real posted date if present; do not invent now_iso when missing
        real_posted = str(j.get("posted") or "").strip()
        j["posted"] = real_posted
        sort_key = real_posted if real_posted else j["first_seen"]
        if sort_key < cutoff_iso:
            continue
        merged.append(j)

    merged.sort(key=lambda x: str(x.get("posted") or x.get("first_seen") or ""), reverse=True)

    # Zero-wipe & >30% drop guards
    if len(merged) < MIN_GENERAL_JOBS:
        raise SystemExit(f"GUARD BLOCKED: Only {len(merged)} jobs (< {MIN_GENERAL_JOBS}). Keeping previous jobs.json intact.")
    if prev_count >= MIN_GENERAL_JOBS and len(merged) < int(prev_count * (1.0 - MAX_DROP_RATIO)):
        raise SystemExit(f"GUARD BLOCKED: Drop from {prev_count} to {len(merged)} exceeds 30% threshold.")

    payload = {
        "generated_at": now_iso,
        "updated_at": now_iso,
        "total": len(merged),
        "count": len(merged),
        "india_count": sum(1 for x in merged if x.get("country") == "India"),
        "jobs": merged,
    }
    atomic_write_json(JOBS_FILE, payload)
    atomic_write_json(LAST_GOOD_DIR / "jobs.json", payload)
    save_ledger_atomic(ledger)

    health = {
        "updated_at": now_iso,
        "duration_sec": round(time.time() - t0, 2),
        "prev_jobs": prev_count,
        "final_jobs": len(merged),
        "india_jobs": payload["india_count"],
        "ledger_size": len(ledger),
        "workers": sorted(telemetry, key=lambda x: x["name"]),
    }
    atomic_write_json(HEALTH_FILE, health)
    print(f"PIPELINE OK in {health['duration_sec']}s | {len(merged)} jobs ({payload['india_count']} India) | Ledger: {len(ledger)}")

if __name__ == "__main__":
    main()
