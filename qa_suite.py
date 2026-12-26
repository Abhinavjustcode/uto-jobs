import json, re, urllib.parse, urllib.request, concurrent.futures

ATS_DOMAINS = (
    "greenhouse.io", "lever.co", "ashbyhq.com", "smartrecruiters.com",
    "workable.com", "myworkdayjobs.com", "icims.com", "jobvite.com", "breezy.hr"
)
SCAM_RX = re.compile(r"(registration fee|pay to apply|whatsapp only|earn daily|telegram group)", re.I)

with open("jobs.json", encoding="utf-8") as f:
    raw = json.load(f)
jobs = raw if isinstance(raw, list) else raw.get("jobs", [])

with open("index.html", encoding="utf-8") as f:
    html = f.read()

assert len(jobs) > 300, f"Too few jobs: {len(jobs)}"
assert "OFFSET=0" in html or "OFFSET = 0" in html, "Anti-fake check failed: OFFSET != 0"

http_urls = [j["url"] for j in jobs if not str(j.get("url", "")).startswith("https://")]
scam_hits = [j["title"] for j in jobs if SCAM_RX.search(f"{j.get('title','')} {j.get('company','')}")]
ats_verified = sum(1 for j in jobs if any(d in urllib.parse.urlparse(j.get("url", "")).netloc for d in ATS_DOMAINS))

sample_urls = [j["url"] for j in jobs if str(j.get("url", "")).startswith("https://")][:25]
def check_url(u):
    try:
        req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            return u, r.status
    except Exception as e:
        return u, getattr(e, "code", 0)

with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    results = list(ex.map(check_url, sample_urls))

dead = [r for r in results if r[1] in (404, 410)]
print(f"SECURITY & AUTH AUDIT | Total: {len(jobs)} | Official ATS Links: {ats_verified} | Non-HTTPS: {len(http_urls)} | Scam Hits: {len(scam_hits)} | Dead Sample: {len(dead)}")
