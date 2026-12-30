import hashlib
import html
import re
#!/usr/bin/env python3
"""Unified atomic pipeline: runs multi-source scrapers in isolated shards, locks first_seen, and enforces zero-wipe guards."""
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
# Retention windows (user decision 2026-12-28): internships stay 10 days,
# all other jobs stay 3 days. Newest-first sorting is unchanged, so fresh
# jobs still sit on top and older ones simply remain reachable below.
JOB_MAX_AGE_HOURS = 3 * 24
INTERN_MAX_AGE_HOURS = 10 * 24

# Same intern detection as the site (personalize.js INTERN_RE + level flag).
INTERN_RE = re.compile(r"\b(intern|interns|internship|trainee|apprentice(ship)?)\b", re.I)

def is_intern(job: dict) -> bool:
    if str(job.get("level") or "").strip().lower() == "intern":
        return True
    return bool(INTERN_RE.search(str(job.get("title") or "")))

def max_age_hours(job: dict) -> int:
    return INTERN_MAX_AGE_HOURS if is_intern(job) else JOB_MAX_AGE_HOURS

def within_window(job: dict) -> bool:
    return is_recent(job, max_age_hours(job))

SOURCES = [
    ("fast_pulse", ["python3", "fast_pulse.py"], 45, 14),
    ("discovery", ["python3", "discovery_engine.py"], 90, 7),
    # core_ats: discovery probing is batch-limited (--discover-batch) and its
    # discovered.json cache is persisted on the data branch; without that it
    # probed ~1,960 companies x 3 slugs x 5 ATS every run and always timed
    # out at 90s before fetching a single job.
    ("core_ats", ["python3", "sync_jobs.py", "--region", "all", "--discover-batch", "0"], 150, 14),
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
    # deep_crawl: multi-layer extraction (Breezy/Recruitee/Personio/Workday
    # boards + careers-page JobPosting JSON-LD + sitemap + RSS) scheduled by
    # the ML crawl brain inside a hard 110s budget, so it can never blow
    # the pipeline timeout the way in-pipeline probing once did.
    ("deep_crawl", ["python3", "deep_crawler.py", "--budget", "110"], 140, 7),
]


# --- QA data hygiene (mirrors index.html cleanJob/dedupeCap) ---
GERMAN_RX = re.compile(r"\(m/w/d\)|\(w/m/d\)|\(m/f/d\)|\b(mitarbeiter(in)?|pflege(kraft)?|verkäufer(in)?|sachbearbeiter(in)?|werkstudent(in)?|ausbildung|fahrer(in)?|reinigungskraft|betreuungskraft|lagerarbeiter(in)?|küchenhilfe|altenpflege|erzieher(in)?|sozialarbeiter(in)?|buchhalter(in)?|steuerberater(in)?)\b", re.I)
CATEGORY_RULES = [
    ("Data & AI", r"\b(data (analyst|scientist|engineer)|machine learning|ml engineer|ai engineer|analytics|business intelligence|bi (analyst|developer)|tableau|power bi)\b"),
    ("Design", r"\b(ux|ui|product designer|graphic designer|visual designer|design intern|designer)\b"),
    ("Product", r"\b(product manager|product management|associate product|apm|product owner|program manager|project manager)\b"),
    ("Marketing", r"\b(marketing|seo|content (writer|creator|strategist)|social media|brand|growth|digital marketing|performance marketing)\b"),
    ("Sales & Growth", r"\b(sales|business development|account executive|account manager|customer success|bde|inside sales|pre[- ]?sales)\b"),
    ("Ops & HR", r"\b(human resources|hr (executive|manager|intern|generalist|recruiter)|recruiter|talent acquisition|operations|supply chain|logistics|procurement|admin|office manager)\b"),
    ("Finance", r"\b(finance|accountant|accounting|audit|tax|payroll|financial analyst)\b"),
    ("Support", r"\b(customer support|support (engineer|executive|specialist|associate)|technical support|help ?desk)\b"),
    ("Engineering", r"\b(software|developer|engineer|sde|full[- ]?stack|front[- ]?end|back[- ]?end|devops|qa|quality assurance|test engineer|android|ios|web developer|programmer|architect|site reliability|sre|cloud|security engineer|network engineer|system administrator|it support|technical lead|tech lead)\b"),
]

def infer_category(title: str) -> str:
    t = str(title or "").lower()
    for name, rx in CATEGORY_RULES:
        if re.search(rx, t):
            return name
    return ""

def is_off_target(job: dict) -> bool:
    t = str(job.get("title") or "")
    if job.get("country") != "India" and GERMAN_RX.search(t):
        return True
    if re.search(r"\b(nurse|nursing|housekeeping|waiter|waitress|bartender|chauffeur|security guard)\b", t, re.I):
        return True
    if re.search(r"\bdriver\b", t, re.I) and not re.search(r"\b(software|kernel|device|firmware|graphics)\b", t, re.I):
        return True
    if re.search(r"\b(chef|cook)\b", t, re.I) and not re.search(r"\b(software|devops|engineer|developer|infrastructure)\b", t, re.I):
        return True
    if re.search(r"\bcleaner\b", t, re.I) and not re.search(r"\bdata\b", t, re.I):
        return True
    return False

def clean_job(job: dict) -> dict:
    for key in ("title", "company", "location", "source", "category"):
        if isinstance(job.get(key), str):
            job[key] = html.unescape(job[key]).strip()
    if not job.get("id") or str(job["id"]) in ("undefined", "null"):
        basis = normalize_url(job.get("url", "")) or "|".join(
            str(job.get(k) or "") for k in ("title", "company", "location")).lower()
        job["id"] = "h_" + hashlib.sha1(basis.encode("utf-8")).hexdigest()[:16]
    else:
        job["id"] = str(job["id"])
    if not job.get("category"):
        job["category"] = infer_category(job.get("title", "")) or None
    return job

def _norm_text(v) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(v or "").lower()).strip()

GENERIC_WORDS = set("senior junior lead manager engineer developer associate specialist analyst executive intern internship software data product marketing sales support operations quality service services team role job position staff principal head director consultant advisor officer assistant trainee graduate entry level full time part contract hybrid onsite work from remote freelance global india the and for with your own".split())

def _title_tokens(title) -> set:
    return {w[:-1] if w.endswith("s") else w
            for w in _norm_text(title).split()
            if len(w) > 2 and w not in GENERIC_WORDS}

def dedupe_cap(jobs: list, rank) -> list:
    """Exact title+company+location dedupe (true duplicates dropped).
    Near-identical reposts (>5 same title+company, or a cluster of 8+
    sharing 3+ distinctive title words) are demoted below distinct
    roles instead of deleted, so no real job is lost."""
    seen, exact = set(), []
    for j in jobs:
        k = (_norm_text(j.get("title")), _norm_text(j.get("company")), _norm_text(j.get("location")))
        if k in seen:
            continue
        seen.add(k)
        exact.append(j)
    counts, kept, kept_tokens = {}, [], {}
    for j in sorted(exact, key=lambda x: (x.get("country") == "India", rank(x)), reverse=True):
        k = (_norm_text(j.get("title")), _norm_text(j.get("company")))
        toks = _title_tokens(j.get("title"))
        prev = kept_tokens.get(k[1], [])
        similar = sum(1 for pt in prev if len(toks & pt) >= 3)
        j["_demote"] = 1 if counts.get(k, 0) >= 5 or similar >= 8 else 0
        counts[k] = counts.get(k, 0) + 1
        kept.append(j)
        prev.append(toks)
        kept_tokens[k[1]] = prev
    # Unique ids even when a source repeats an id.
    seen_ids = set()
    for j in kept:
        if j.get("id") in seen_ids:
            j["id"] = str(j["id"]) + "_" + hashlib.sha1(
                normalize_url(j.get("url", "")).encode("utf-8")).hexdigest()[:8]
        seen_ids.add(j.get("id"))
    # Stable sort: newest first within each demote tier.
    by_new = sorted(kept, key=lambda x: rank(x), reverse=True)
    return sorted(by_new, key=lambda x: x.get("_demote", 0))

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
    prev_count = sum(1 for j in prev_jobs if within_window(j))
    prev_health = json.loads(HEALTH_FILE.read_text(encoding="utf-8")) if HEALTH_FILE.exists() else {}
    prev_zero_map = {w["name"]: int(w.get("consecutive_zeros", 0)) for w in prev_health.get("workers", []) if isinstance(w, dict)}

    ledger = load_ledger()
    if not ledger:
        ledger = rebuild_first_seen_from_git(120)

    telemetry = []
    # All workers at once: with 8 slots and 13 workers, fast sources queued
    # behind slow ones and the whole merge waited.
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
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

        if not within_window(j):
            continue
        clean_job(j)
        if is_off_target(j):
            continue
        merged.append(j)

    def freshness_rank(j):
        p = str(j.get("posted") or "")
        f = str(j.get("first_seen") or "")
        # If posted is older than 3 days, rank by posted; otherwise rank by whichever of (posted, first_seen) is newer
        cutoff_3d = (now - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        if not p:
            # Unknown posted date: first-seen minus 2 days, so it never
            # outranks a known-fresh posting (site shows "Found ... ago").
            if not f:
                return ""
            try:
                seen_dt = datetime.fromisoformat(f.replace("Z", "+00:00"))
                return (seen_dt - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                return f
        if p < cutoff_3d:
            return p
        return max(p, f)
    merged = dedupe_cap(merged, freshness_rank)

    # ML advance (ml_advance.py): stipend andaaza, ghost score, hiring
    # signal. Optional hai — file na ho ya fail ho to pipeline rukti nahi.
    try:
        from ml_advance import Advance
        _adv = Advance()
        print("ML advance:", _adv.enrich(merged))
        _adv.save()
    except Exception as _e:
        print("ML advance skipped:", _e)

    # Slim payload for phones: drop fields the frontend never reads or that
    # duplicate another field (discovered_at == first_seen). ~16% smaller.
    for j in merged:
        j.pop("discovered_at", None)
        j.pop("norm_city", None)
        j.pop("norm_hub", None)
        if j.get("sources") == [j.get("source")]:
            j.pop("sources", None)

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
