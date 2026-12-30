#!/usr/bin/env python3
"""Unified atomic pipeline: runs multi-source scrapers in isolated shards, locks first_seen, and enforces zero-wipe guards."""
import re
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from ledger_utils import is_recent, load_ledger, normalize_url, rebuild_first_seen_from_git, save_ledger_atomic

ROOT = Path(".")
SHARDS_DIR = ROOT / "shards"
LAST_GOOD_DIR = ROOT / "last_good"
JOBS_FILE = ROOT / "jobs.json"
HEALTH_FILE = ROOT / "pipeline_health.json"

MIN_GENERAL_JOBS = 200
MAX_DROP_RATIO = 0.30
MAX_AGE_HOURS = 72
INTERN_AGE_HOURS = 240
INTERN_RX = re.compile(r"\b(intern|internship|trainee|apprentice)\b", re.I)


def age_limit(job: dict) -> int:
    return INTERN_AGE_HOURS if INTERN_RX.search(str(job.get("title", ""))) else MAX_AGE_HOURS

SOURCES = [
    ("fast_pulse", ["python3", "fast_pulse.py"], 45, 14),
    ("discovery", ["python3", "discovery_engine.py"], 90, 7),
    # core_ats: discovery probing is batch-limited (--discover-batch) and its
    # discovered.json cache is persisted on the data branch; without that it
    # probed ~1,960 companies x 3 slugs x 5 ATS every run and always timed
    # out at 90s before fetching a single job.
    ("core_ats", ["python3", "sync_jobs.py", "--region", "all", "--discover-batch", "100"], 240, 14),
    # india_ats writes jobs.india_ats.json unless --merge is passed; the shard
    # reader only reads jobs.json, so without --merge it was empty for 926 runs.
    ("india_ats", ["python3", "india_ats_crawler.py", "--merge"], 60, 10),
    # Removed as standalone workers (926 consecutive zero runs each): they are
    # libraries used inside sync_jobs.py (india_discovery_boost, extra_feeds),
    # a print-only script (fetch_ncs_india), or need playwright which CI does
    # not install (wellfound). They never wrote jobs.json.
    ("global_dev", ["python3", "global_dev_scraper.py"], 60, 10),
    ("turbo_feeds", ["python3", "turbo_feeds.py"], 45, 7),
    ("jobspy_india", ["python3", "jobspy_india.py", "--pairs", "8", "--results", "25"], 150, 3),
    ("gcc_careers", ["python3", "gcc_crawler.py"], 90, 7),
    ("company_boards", ["python3", "yc_crawler.py"], 200, 7),
    ("own_careers", ["python3", "own_crawler.py"], 75, 7),
    ("company_feed", ["python3", "company_feed.py"], 60, 7),
    ("github_lists", ["python3", "gh_lists.py"], 100, 7),
    ("salary_feeds", ["python3", "salary_feeds.py"], 75, 7),
    ("deep_crawl", ["python3", "deep_crawler.py", "--budget", "110"], 140, 7),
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
    json.loads(text)
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, target)

def run_shard(name: str, cmd: list, timeout_sec: int, prev_zeros: int) -> dict:
    script = ROOT / cmd[1]
    shard_path = SHARDS_DIR / f"{name}.json"
    if not script.exists():
        return {"name": name, "status": "missing", "count": len(read_jobs_list(shard_path)), "sec": 0.0, "consecutive_zeros": prev_zeros}

    if name == "fast_pulse":
        t0 = time.time()
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec, check=False)
        cnt = len(read_jobs_list(shard_path))
        cz = 0 if cnt > 0 else prev_zeros + 1
        return {"name": name, "status": "ok" if res.returncode == 0 else f"exit_{res.returncode}", "count": cnt, "sec": round(time.time() - t0, 2), "consecutive_zeros": cz}

    wdir = ROOT / ".tmp_shards" / name
    wdir.mkdir(parents=True, exist_ok=True)
    # discovered.json / companies.json / ats_boards.json must be visible inside
    # the shard dir too; discovered.json is a symlink so probe results written
    # by the worker land back in ROOT and get persisted to the data branch.
    if not (ROOT / "discovered.json").exists():
        (ROOT / "discovered.json").write_text('{"live":{},"miss":{}}', encoding="utf-8")
    # The deep crawler keeps its memory in these two files; symlinked so it survives the run.
    for state_file in ("crawl_state.json", "deep_state.json"):
        if not (ROOT / state_file).exists():
            (ROOT / state_file).write_text("{}", encoding="utf-8")
    for rf in list(ROOT.glob("*.py")) + ["india_companies.txt", "jobs_state.json",
                                         "discovered.json", "companies.json", "ats_boards.json",
                                         "crawl_state.json", "deep_state.json"]:
        src = ROOT / rf if isinstance(rf, str) else rf
        dst = wdir / src.name
        if src.exists() and not dst.exists():
            try:
                dst.symlink_to(src.resolve())
            except Exception:
                pass

    (wdir / "jobs.json").write_text('{"jobs":[]}', encoding="utf-8")
    t0 = time.time()
    try:
        res = subprocess.run(cmd, cwd=str(wdir), capture_output=True, text=True, timeout=timeout_sec, check=False)
        items = read_jobs_list(wdir / "jobs.json")
        if items:
            atomic_write_json(shard_path, {"source": name, "updated_at": datetime.now(timezone.utc).isoformat(), "jobs": items})
            status = "ok"
            cz = 0
        else:
            status = f"empty_kept_prev({res.returncode})"
            cz = prev_zeros + 1
        info = {"name": name, "status": status, "count": len(read_jobs_list(shard_path)), "sec": round(time.time() - t0, 2), "consecutive_zeros": cz}
        if not items:
            info["log"] = (res.stdout[-400:] + res.stderr[-600:]).strip()
        return info
    except subprocess.TimeoutExpired:
        items = read_jobs_list(wdir / "jobs.json")
        if items:
            atomic_write_json(shard_path, {"source": name, "updated_at": datetime.now(timezone.utc).isoformat(), "jobs": items})
        return {"name": name, "status": "timeout_kept_prev", "count": len(read_jobs_list(shard_path)), "sec": float(timeout_sec), "consecutive_zeros": prev_zeros}
    except Exception as exc:
        return {"name": name, "status": f"err:{type(exc).__name__}", "count": len(read_jobs_list(shard_path)), "sec": round(time.time() - t0, 2), "consecutive_zeros": prev_zeros + 1}

def main():
    t0 = time.time()
    SHARDS_DIR.mkdir(exist_ok=True)
    LAST_GOOD_DIR.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    prev_jobs = read_jobs_list(JOBS_FILE)
    # Compare like with like: jobs that have simply aged out are not a "drop".
    prev_count = sum(1 for j in prev_jobs if is_recent(j, age_limit(j)))
    prev_health = json.loads(HEALTH_FILE.read_text(encoding="utf-8")) if HEALTH_FILE.exists() else {}
    prev_zero_map = {w["name"]: int(w.get("consecutive_zeros", 0)) for w in prev_health.get("workers", []) if isinstance(w, dict)}

    ledger = load_ledger()
    if not ledger:
        ledger = rebuild_first_seen_from_git(120)

    telemetry = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(run_shard, n, c, to, prev_zero_map.get(n, 0)): n for n, c, to, _ in SOURCES}
        for fut in as_completed(futs):
            telemetry.append(fut.result())

    pool_map = {}
    for j in prev_jobs:
        nu = normalize_url(j.get("url", ""))
        if nu:
            # Saved RemoteOK/Remotive dates were the crawl time, not the publish date.
            if "remoteok." in nu or "remotive." in nu:
                j["posted"] = ""
            pool_map[nu] = j

    for shard_file in sorted(SHARDS_DIR.glob("*.json")):
        for j in read_jobs_list(shard_file):
            nu = normalize_url(j.get("url", ""))
            if not nu:
                continue
            if nu not in pool_map or shard_file.stem == "turbo_feeds" or len(json.dumps(j)) > len(json.dumps(pool_map[nu])):
                pool_map[nu] = j
            else:
                for key in ("skills", "salary", "pay"):
                    if j.get(key):
                        pool_map[nu][key] = j[key]

    ai_block_rx = re.compile(r"openai\.com|anthropic\.com|perplexity|harvey|cognition|scaleai|togetherai|snorkelai", re.I)
    def infer_src(j):
        s = str(j.get("source") or "").strip()
        if s and s != "None":
            return s
        srcs = [str(x).strip() for x in (j.get("sources") or []) if str(x).strip()]
        if srcs:
            return srcs[0]
        u = str(j.get("url") or "").lower()
        if "greenhouse.io" in u: return "Greenhouse ATS"
        if "lever.co" in u: return "Lever ATS"
        if "ashbyhq.com" in u: return "Ashby ATS"
        if "wellfound.com" in u: return "Wellfound"
        if "linkedin.com" in u: return "LinkedIn"
        if "indeed." in u: return "Indeed"
        if "himalayas.app" in u: return "Himalayas"
        if "arbeitnow.com" in u: return "Arbeitnow"
        if "weworkremotely.com" in u: return "WeWorkRemotely"
        return "Discovery Feed"

    merged = []
    for nu, j in pool_map.items():
        if ai_block_rx.search(nu):
            continue
        # Google News search hits (the "X Hiring" feed) are web pages, not job openings.
        if "news.google." in nu:
            continue
        j["source"] = infer_src(j)
        real_posted = str(j.get("posted") or "").strip()
        if nu not in ledger:
            ledger[nu] = real_posted or str(j.get("first_seen") or now_iso)
        elif real_posted and real_posted < ledger[nu]:
            ledger[nu] = real_posted

        j["first_seen"] = ledger[nu]
        j["discovered_at"] = ledger[nu]
        j["posted"] = real_posted

        # Wellfound's terms do not allow collecting its listings; old copies are dropped.
        if "wellfound.com" in str(j.get("url", "")):
            continue
        if not is_recent(j, age_limit(j)):
            continue
        merged.append(j)

    def freshness_rank(j):
        p = str(j.get("posted") or "")
        f = str(j.get("first_seen") or "")
        # If posted is older than 3 days, rank by posted; otherwise rank by whichever of (posted, first_seen) is newer
        cutoff_3d = (now - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        if p and p < cutoff_3d:
            return p
        return max(p, f)
    merged.sort(key=freshness_rank, reverse=True)

    if len(merged) < MIN_GENERAL_JOBS:
        raise SystemExit(f"GUARD BLOCKED: Only {len(merged)} jobs (< {MIN_GENERAL_JOBS}).")
    if prev_count >= MIN_GENERAL_JOBS and len(merged) < int(prev_count * (1.0 - MAX_DROP_RATIO)):
        raise SystemExit(f"GUARD BLOCKED: Drop from {prev_count} to {len(merged)} exceeds 30%.")

    sources_breakdown = {}
    for x in merged:
        s = str(x.get("source") or "Direct ATS")
        sources_breakdown[s] = sources_breakdown.get(s, 0) + 1

    payload = {
        "generated_at": now_iso,
        "updated_at": now_iso,
        "total": len(merged),
        "count": len(merged),
        "india_count": sum(1 for x in merged if x.get("country") == "India"),
        "sources": sources_breakdown,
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
        "sources": sources_breakdown,
        "ledger_size": len(ledger),
        "workers": sorted(telemetry, key=lambda x: x["name"]),
    }
    atomic_write_json(HEALTH_FILE, health)
    print(f"PIPELINE OK in {health['duration_sec']}s | {len(merged)} jobs ({payload['india_count']} India) | Sources: {sources_breakdown}")

if __name__ == "__main__":
    main()
