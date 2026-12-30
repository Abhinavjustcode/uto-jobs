#!/usr/bin/env python3
"""UTO deep crawler — multi-layer job extraction beyond the 5 core ATS.

Layers (all public, no login; robots.txt respected for HTML layers;
429 => host cooldown, never retry-storm):
  L1 new ATS public APIs : Breezy, Recruitee, Personio, Workday CXS
                           (boards found by discovery_probe.py, plus
                           Workday tenants detected in careers URLs)
  L2 careers-page JSON-LD: schema.org JobPosting blocks on the 1,222
                           known careers URLs in companies.json
                           (this is also how iCIMS/Taleo/SuccessFactors
                           pages are read — they expose JobPosting
                           structured data even without a public API)
  L3 sitemap.xml         : job-detail URLs from each careers domain's
                           sitemap, JSON-LD extracted per page (capped)
  L4 RSS/Atom            : feeds advertised by careers pages

Scheduling is ML-driven (crawl_brain.Brain): companies are visited in
hiring-velocity priority order inside a hard time budget, so the run
always finishes inside its pipeline timeout and the companies most
likely to have posted something new are checked first. Every endpoint
records last-check + job-id hash in deep_state.json: new jobs are
flagged the first run they appear, vanished jobs simply stop being
emitted (pipeline retention then expires them), and a failing layer
falls through to the next layer for the same company.

Stdlib only — no pip installs, runs anywhere.
Writes jobs.json in the shard dir, same schema as sync_jobs.make_job.
"""
import argparse
import hashlib
import html as html_mod
import json
import os
import sys
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, TimeoutError, as_completed
from datetime import datetime, timezone
from pathlib import Path

from crawl_brain import Brain

UA = "UTOJobsBot/1.0 (+public job aggregator; respects robots.txt)"
STATE_PATH = Path("deep_state.json")
INDIA_HINTS = ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai",
               "delhi", "gurugram", "gurgaon", "noida", "chennai", "kolkata",
               "ahmedabad", "jaipur", "kochi", "lucknow", "indore", "coimbatore")
JOB_URL_HINT = re.compile(r"(job|career|position|opening|vacanc|role|apply)", re.I)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_dt(v):
    if not v:
        return None
    if isinstance(v, (int, float)):
        ts = v / 1000 if v > 1e11 else v
        try:
            return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            return None
    s = str(v).strip().replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y", "%a, %d %b %Y %H:%M:%S %z"):
        try:
            d = datetime.fromisoformat(s) if fmt is None else datetime.strptime(s, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=timezone.utc)
            return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            continue
    return None


def make_job(source, company, title, location, url, posted, remote=None, tags=None):
    title = html_mod.unescape(str(title or "")).strip()
    url = str(url or "").strip()
    if not title or not url.startswith("http"):
        return None
    location = html_mod.unescape(str(location or "")).strip() or "Not specified"
    is_remote = bool(remote) or bool(re.search(
        r"remote|wfh|work from home|anywhere", location + " " + title, re.I))
    country = "India" if any(h in location.lower() for h in INDIA_HINTS) else \
        ("Remote" if is_remote else "Global")
    t = title.lower()
    level = "Intern" if re.search(r"\b(intern|internship|trainee|apprentice)\b", t) else \
        "Junior" if re.search(r"\b(junior|fresher|entry|associate|graduate)\b", t) else \
        "Senior" if re.search(r"\b(senior|staff|principal|lead|director|head)\b", t) else "Mid"
    return {
        "id": hashlib.sha1(url.encode()).hexdigest()[:16],
        "title": title, "company": str(company or "Unknown").strip(),
        "location": location, "country": country, "remote": is_remote,
        "level": level, "category": None, "source": source, "url": url,
        "posted": parse_dt(posted) or "",
        "tags": [str(x) for x in (tags or []) if x][:6],
        "direct_ats": True,
    }


class Fetcher:
    """Polite fetcher: per-host serialization, 429 cooldown, robots cache."""

    def __init__(self):
        self.host_locks = {}
        self.cooldown = {}          # host -> until timestamp
        self.robots = {}            # host -> (disallow_prefixes, sitemaps)
        self._lock = threading.Lock()

    def _host_lock(self, host):
        with self._lock:
            return self.host_locks.setdefault(host, threading.Lock())

    def fetch(self, url, timeout=8, data=None, headers=None):
        host = urllib.parse.urlparse(url).netloc
        if time.time() < self.cooldown.get(host, 0):
            return None, 429
        with self._host_lock(host):
            if time.time() < self.cooldown.get(host, 0):
                return None, 429
            req = urllib.request.Request(
                url, data=data,
                headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    body = r.read(2_500_000)
                    return body, r.status
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    self.cooldown[host] = time.time() + 1800  # 30 min silence
                return None, e.code
            except Exception:
                return None, 0

    def robots_for(self, origin):
        host = urllib.parse.urlparse(origin).netloc
        if host in self.robots:
            return self.robots[host]
        disallow, sitemaps = [], []
        body, status = self.fetch(origin + "/robots.txt", timeout=5)
        if body and status == 200:
            agent = None
            for line in body.decode("utf-8", "ignore").splitlines():
                line = line.strip()
                low = line.lower()
                if low.startswith("user-agent:"):
                    agent = line.split(":", 1)[1].strip().lower()
                elif low.startswith("disallow:") and agent in ("*", "utojobsbot"):
                    path = line.split(":", 1)[1].strip()
                    if path:
                        disallow.append(path)
                elif low.startswith("sitemap:"):
                    sitemaps.append(line.split(":", 1)[1].strip())
        self.robots[host] = (disallow, sitemaps)
        return self.robots[host]

    def allowed(self, url):
        p = urllib.parse.urlparse(url)
        disallow, _ = self.robots_for(f"{p.scheme}://{p.netloc}")
        return not any(p.path.startswith(d) for d in disallow)


# ---------------------------------------------------------------- L1: ATS
def fetch_breezy(f, slug, company):
    body, st = f.fetch(f"https://{slug}.breezy.hr/json")
    if not body:
        return None
    try:
        data = json.loads(body)
    except Exception:
        return None
    out = []
    for j in data if isinstance(data, list) else []:
        loc = ((j.get("location") or {}).get("name") or
               ((j.get("location") or {}).get("city") or {}).get("name") or "")
        out.append(make_job("Breezy", company, j.get("name"), loc,
                            j.get("url") or f"https://{slug}.breezy.hr/p/{j.get('id')}",
                            j.get("published_date") or j.get("creation_date")))
    return [j for j in out if j]


def fetch_recruitee(f, slug, company):
    body, st = f.fetch(f"https://{slug}.recruitee.com/api/offers/")
    if not body:
        return None
    try:
        offers = json.loads(body).get("offers") or []
    except Exception:
        return None
    out = []
    for j in offers:
        loc = ", ".join(x for x in [j.get("city"), j.get("country")] if x) or j.get("location")
        out.append(make_job("Recruitee", company, j.get("title"), loc,
                            j.get("careers_url") or j.get("url"),
                            j.get("published_at") or j.get("created_at"),
                            remote=j.get("remote")))
    return [j for j in out if j]


def fetch_personio(f, slug, company):
    body, st = f.fetch(f"https://{slug}.jobs.personio.de/xml")
    if not body:
        return None
    try:
        root = ET.fromstring(body)
    except Exception:
        return None
    out = []
    for pos in root.iter("position"):
        def txt(tag):
            el = pos.find(tag)
            return el.text.strip() if el is not None and el.text else ""
        pid = txt("id")
        out.append(make_job("Personio", company, txt("name"),
                            ", ".join(x for x in [txt("office"), txt("country")] if x),
                            f"https://{slug}.jobs.personio.de/job/{pid}" if pid else "",
                            txt("createdAt") or txt("created_at")))
    return [j for j in out if j]


WORKDAY_RE = re.compile(
    r"https://([\w-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[\w-]+/)?([\w-]+)", re.I)


def fetch_workday(f, url, company):
    m = WORKDAY_RE.match(url)
    if not m:
        return None
    tenant, wd, site = m.groups()
    api = f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
    payload = json.dumps({"appliedFacets": {}, "limit": 50, "offset": 0,
                          "searchText": ""}).encode()
    body, st = f.fetch(api, data=payload,
                       headers={"Content-Type": "application/json"})
    if not body:
        return None
    try:
        postings = json.loads(body).get("jobPostings") or []
    except Exception:
        return None
    out = []
    for j in postings:
        path = j.get("externalPath") or ""
        out.append(make_job("Workday", company, j.get("title"),
                            j.get("locationsText"),
                            f"https://{tenant}.{wd}.myworkdayjobs.com/{site}{path}",
                            None))  # Workday list has no date; first_seen ledger dates it
    return [j for j in out if j]


ATS_FETCHERS = {"breezy": fetch_breezy, "recruitee": fetch_recruitee,
                "personio": fetch_personio}


# ------------------------------------------------- L2: JSON-LD JobPosting
LD_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.I | re.S)


def _jobpostings(node):
    if isinstance(node, dict):
        t = node.get("@type")
        if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
            yield node
        for v in node.values():
            yield from _jobpostings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _jobpostings(v)


def extract_jsonld_jobs(html_text, company, page_url, source="Company Careers"):
    out = []
    for block in LD_RE.findall(html_text or ""):
        try:
            data = json.loads(html_mod.unescape(block.strip()))
        except Exception:
            continue
        for jp in _jobpostings(data):
            org = jp.get("hiringOrganization") or {}
            loc = jp.get("jobLocation") or {}
            if isinstance(loc, list):
                loc = loc[0] if loc else {}
            addr = (loc.get("address") or {}) if isinstance(loc, dict) else {}
            place = ", ".join(str(x) for x in [
                addr.get("addressLocality"), addr.get("addressRegion"),
                addr.get("addressCountry")] if x)
            if jp.get("jobLocationType") == "TELECOMMUTE":
                place = (place + ", Remote").strip(", ")
            url = jp.get("url") or page_url
            out.append(make_job(source, org.get("name") or company,
                                jp.get("title"), place, url,
                                jp.get("datePosted"),
                                remote=jp.get("jobLocationType") == "TELECOMMUTE"))
    return [j for j in out if j]


def fetch_careers_page(f, url, company):
    if not f.allowed(url):
        return None
    body, st = f.fetch(url)
    if not body:
        return None
    text = body.decode("utf-8", "ignore")
    jobs = extract_jsonld_jobs(text, company, url)
    # RSS/Atom advertised on the page (L4) — cheap extra layer.
    feed = re.search(
        r'<link[^>]+type=["\']application/(?:rss|atom)\+xml["\'][^>]+href=["\']([^"\']+)',
        text, re.I)
    if feed:
        jobs += fetch_rss(f, urllib.parse.urljoin(url, feed.group(1)), company) or []
    return jobs


def fetch_rss(f, url, company):
    if not f.allowed(url):
        return None
    body, st = f.fetch(url)
    if not body:
        return None
    try:
        root = ET.fromstring(body)
    except Exception:
        return None
    out = []
    for item in root.iter("item"):
        def txt(tag):
            el = item.find(tag)
            return el.text.strip() if el is not None and el.text else ""
        if JOB_URL_HINT.search(txt("title") + txt("link")):
            out.append(make_job("Company Careers", company, txt("title"),
                                "", txt("link"), txt("pubDate")))
    return [j for j in out if j]


# ------------------------------------------------------------- L3: sitemap
def fetch_sitemap_jobs(f, careers_url, company, cap=15):
    p = urllib.parse.urlparse(careers_url)
    origin = f"{p.scheme}://{p.netloc}"
    _, sitemaps = f.robots_for(origin)
    candidates = sitemaps[:2] or [origin + "/sitemap.xml"]
    job_urls = []
    for sm in candidates:
        if not f.allowed(sm):
            continue
        body, st = f.fetch(sm)
        if not body:
            continue
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>",
                              body.decode("utf-8", "ignore")):
            if JOB_URL_HINT.search(loc) and "sitemap" not in loc:
                job_urls.append(loc)
        if job_urls:
            break
    out = []
    for url in job_urls[:cap]:
        if not f.allowed(url):
            continue
        body, st = f.fetch(url, timeout=6)
        if body:
            out += extract_jsonld_jobs(body.decode("utf-8", "ignore"),
                                       company, url)
    return out


# ------------------------------------------------------------------ driver
def load_endpoints():
    """(company, layer, target) tasks from every registry we have."""
    tasks = []
    disc = Path("discovered.json")
    if disc.exists():
        try:
            live = json.loads(disc.read_text()).get("live", {})
            for layer, boards in live.items():
                if layer in ATS_FETCHERS:
                    for slug, company in boards.items():
                        tasks.append((company, layer, slug))
        except Exception:
            pass
    comp = Path("companies.json")
    if comp.exists():
        try:
            for c in json.loads(comp.read_text()).get("companies", []):
                name, url = c.get("name"), c.get("url")
                if not name or not url:
                    continue
                if WORKDAY_RE.match(url):
                    tasks.append((name, "workday", url))
                tasks.append((name, "careers_jsonld", url))
        except Exception:
            pass
    return tasks


def run_task(f, task):
    company, layer, target = task
    try:
        if layer in ATS_FETCHERS:
            return ATS_FETCHERS[layer](f, target, company)
        if layer == "workday":
            return fetch_workday(f, target, company)
        if layer == "careers_jsonld":
            jobs = fetch_careers_page(f, target, company)
            if jobs is not None and len(jobs) == 0:
                # Layer fallback: listing page had no structured data,
                # try the sitemap for job-detail pages.
                jobs = fetch_sitemap_jobs(f, target, company)
                return ("sitemap", jobs)
            return jobs
    except Exception:
        return None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=110,
                    help="hard seconds budget; run always ends inside it")
    ap.add_argument("--concurrency", type=int, default=20)
    ap.add_argument("--limit", type=int, default=0, help="cap tasks (testing)")
    args = ap.parse_args()
    started = time.time()
    deadline = started + args.budget

    brain = Brain()
    state = {}
    if STATE_PATH.exists():
        try:
            state = json.loads(STATE_PATH.read_text())
        except Exception:
            state = {}

    tasks = load_endpoints()
    # ML order: proven hirers + never-checked first, staleness-aware.
    order = {name: i for i, name in
             enumerate(brain.order_companies(sorted({t[0] for t in tasks})))}
    tasks.sort(key=lambda t: order.get(t[0], 99999))
    if args.limit:
        tasks = tasks[:args.limit]
    print(f"deep_crawl: {len(tasks)} endpoints queued, budget {args.budget}s")

    f = Fetcher()
    all_jobs, done, new_total = [], 0, 0
    layer_stats = {}
    pool = ThreadPoolExecutor(max_workers=args.concurrency)
    if True:
        futs = {}
        for task in tasks:
            if time.time() > deadline - 5:
                break
            futs[pool.submit(run_task, f, task)] = task
        def finished():
            try:
                yield from as_completed(futs, timeout=max(1, deadline - time.time()))
            except TimeoutError:
                return

        for fut in finished():
            company, layer, target = futs[fut]
            try:
                result = fut.result(timeout=max(1, deadline - time.time()))
            except Exception:
                result = None
            used_layer = layer
            if isinstance(result, tuple):      # sitemap fallback fired
                used_layer, result = result
            done += 1
            ok = result is not None
            jobs = result or []
            # ML bookkeeping: bandit + velocity + classifier learning.
            brain.record_layer(used_layer, ok and len(jobs) > 0, len(jobs))
            key = f"{layer}:{target}"
            prev_ids = set(state.get(key, {}).get("ids", []))
            ids = [j["id"] for j in jobs]
            new_ids = [i for i in ids if i not in prev_ids]
            new_total += len(new_ids)
            state[key] = {"last_check": int(time.time()), "count": len(jobs),
                          "ids": ids[:300]}
            intern = sum(1 for j in jobs if j["level"] == "Intern")
            india = sum(1 for j in jobs if j["country"] == "India")
            brain.record_company(company, len(jobs), len(new_ids),
                                 intern, india, ok=ok)
            for j in jobs:
                cls = brain.classify(j["title"], j["location"])
                j["ml"] = cls
                brain.learn_job(j["title"], j["location"], {
                    "intern": j["level"] == "Intern",
                    "junior": j["level"] in ("Intern", "Junior"),
                    "data": bool(re.search(r"\b(data|analyst|analytics|sql)\b",
                                           j["title"], re.I)),
                    "india": j["country"] == "India"})
            layer_stats[used_layer] = layer_stats.get(used_layer, 0) + len(jobs)
            all_jobs += jobs
            if time.time() > deadline:
                break

    pool.shutdown(wait=False, cancel_futures=True)

    before = len(all_jobs)
    all_jobs = brain.dedupe(all_jobs)
    # Newest first (site rule); ML scores ride along on each job for
    # ranking/personalisation downstream.
    all_jobs.sort(key=lambda j: j["posted"], reverse=True)

    Path("jobs.json").write_text(json.dumps(
        {"generated_at": now_iso(), "count": len(all_jobs), "jobs": all_jobs},
        ensure_ascii=False, separators=(",", ":")))
    STATE_PATH.write_text(json.dumps(state, separators=(",", ":")))
    brain.save()
    elapsed = time.time() - started
    print(f"deep_crawl: {done}/{len(tasks)} endpoints in {elapsed:.0f}s, "
          f"{len(all_jobs)} jobs ({before - len(all_jobs)} dupes dropped), "
          f"{new_total} new since last check")
    print("  by layer:", layer_stats)
    print(brain.report())
    # Requests still in flight must not hold the process past its budget.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
