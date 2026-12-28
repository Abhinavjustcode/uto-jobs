#!/usr/bin/env python3
"""Fast, light ATS-board discovery for india_companies.txt names.

Why separate from the main pipeline: probing thousands of companies inside
core_ats blew its timeout (29,000 full job-list fetches). This probe only
checks whether a board exists (light endpoints, early exit on first hit,
bounded concurrency), records hits/misses in discovered.json, and is meant
to run in its own workflow (.github/workflows/discovery.yml) so the jobs
pipeline never waits on it. The pipeline reads the persisted cache and
fetches jobs from every board found here.

Coverage order: never-probed names first (so a freshly added batch is
covered in the next runs), then oldest misses (retried after 7 days).
"""
import argparse
import asyncio
import json
import re
import time
from pathlib import Path

import httpx

from india_sources import load_names, slug_variants

UA = "UTOJobsBot/1.0 (+public job aggregator; respects robots.txt)"
MISS_TTL = 7 * 86400


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


async def check(client, sem, ats, slug):
    """Return (exists, job_count, board_name) or None on network/rate error."""
    urls = {
        "greenhouse": f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
        "lever": f"https://api.lever.co/v0/postings/{slug}?mode=json",
        "ashby": f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
        "smartrecruiters": f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=1",
        "workable": f"https://apply.workable.com/api/v1/widget/accounts/{slug}",
    }
    async with sem:
        try:
            r = await client.get(urls[ats], timeout=5)
        except Exception:
            return None
    if r.status_code in (404, 410):
        return (False, 0, "")
    if r.status_code != 200:
        return None  # 429/5xx: unknown, do not mark as miss
    try:
        d = r.json()
    except Exception:
        return None
    if ats == "greenhouse":
        jobs = d.get("jobs") or []
        return (True, len(jobs), "")
    if ats == "lever":
        return (isinstance(d, list), len(d) if isinstance(d, list) else 0, "")
    if ats == "ashby":
        jobs = d.get("jobs") or []
        return (True, len(jobs), "")
    if ats == "smartrecruiters":
        total = d.get("totalFound") or 0
        name = ((d.get("content") or [{}])[0].get("company") or {}).get("name", "")
        return (total > 0, total, name)
    if ats == "workable":
        return (bool(d.get("name")), len(d.get("jobs") or []), d.get("name", ""))
    return (False, 0, "")


ATS = ("greenhouse", "lever", "ashby", "smartrecruiters", "workable")


async def probe_company(client, sem, name):
    """Try slug variants in order; ATS in parallel per variant; stop on hit.

    A hit needs at least one open job, so a same-slug board belonging to
    someone else with no postings never gets claimed. Returns
    (ats, slug, job_count) or False (definite miss) or None (errors only).
    """
    saw_error = False
    for slug in slug_variants(name)[:3]:
        results = await asyncio.gather(*(check(client, sem, ats, slug) for ats in ATS))
        for ats, res in zip(ATS, results):
            if res is None:
                saw_error = True
            elif res[0] and res[1] > 0:
                if res[2] and _norm(name) not in _norm(res[2]) and _norm(res[2]) not in _norm(name):
                    continue  # board exists but is a different company
                return (ats, slug, res[1])
    return None if saw_error else False


async def main_async(args):
    names = load_names(args.names_file)
    cache_path = Path(args.cache)
    cache = {"live": {}, "miss": {}}
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text())
        except Exception:
            pass
    cache.setdefault("live", {})
    cache.setdefault("miss", {})
    known = {nm for found in cache["live"].values() for nm in found.values()}
    now = time.time()
    todo = [n for n in names if n not in known and now - cache["miss"].get(n, 0) > MISS_TTL]
    # Never-probed first (new batches), then oldest miss first.
    todo.sort(key=lambda n: cache["miss"].get(n, 0))
    batch = todo[: args.batch]
    print(f"names={len(names)} known_boards={sum(len(v) for v in cache['live'].values())} "
          f"todo={len(todo)} probing={len(batch)}")
    sem = asyncio.Semaphore(args.concurrency)
    started = time.time()
    hits = []
    async with httpx.AsyncClient(headers={"User-Agent": UA}, follow_redirects=True) as client:
        results = await asyncio.gather(*(probe_company(client, sem, n) for n in batch))
    for name, res in zip(batch, results):
        if res:
            ats, slug, count = res
            cache["live"].setdefault(ats, {})[slug] = name
            hits.append((name, ats, slug, count))
        elif res is False:
            cache["miss"][name] = now
    cache_path.write_text(json.dumps(cache, indent=1))
    if args.out_boards:
        Path(args.out_boards).write_text(json.dumps(
            [{"company": n, "ats": a, "slug": s, "jobs": c} for n, a, s, c in hits], indent=1))
    elapsed = time.time() - started
    print(f"done in {elapsed:.1f}s: {len(hits)} boards found, "
          f"{sum(c for *_, c in hits)} open jobs on them, "
          f"{len(todo) - len(batch)} companies still queued")
    for n, a, s, c in hits:
        print(f"  HIT {n} -> {a}/{s} ({c} jobs)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--names-file", default="india_companies.txt")
    ap.add_argument("--cache", default="discovered.json")
    ap.add_argument("--batch", type=int, default=400)
    ap.add_argument("--concurrency", type=int, default=25)
    ap.add_argument("--out-boards", default="")
    asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    main()
