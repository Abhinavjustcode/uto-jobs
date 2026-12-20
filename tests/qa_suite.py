import json, re, sys, urllib.request, concurrent.futures

with open("jobs.json", encoding="utf-8") as f:
    raw = json.load(f)
jobs = raw if isinstance(raw, list) else raw.get("jobs", [])

with open("index.html", encoding="utf-8") as f:
    html = f.read()

assert len(jobs) > 300, f"Too few jobs: {len(jobs)}"
assert "OFFSET=0" in html or "OFFSET = 0" in html, "Anti-fake check failed: visitor OFFSET must be 0"

urls = [j["url"] for j in jobs if j.get("url")][:20]
def check_url(u):
    try:
        req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            return u, r.status
    except Exception as e:
        return u, getattr(e, "code", 0)

with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    results = list(ex.map(check_url, urls))

dead = [r for r in results if r[1] in (404, 410)]
print(f"QA PASS | Jobs: {len(jobs)} | Anti-fake OFFSET=0: OK | Dead links in 20 sample: {len(dead)}")
if dead:
    print("Dead sample:", dead)
