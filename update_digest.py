import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://github.io"
jobs_path = Path("jobs.json")
if not jobs_path.exists():
    raise SystemExit("jobs.json not found")

raw = json.loads(jobs_path.read_text(encoding="utf-8"))
jobs = raw if isinstance(raw, list) else raw.get("jobs", [])
now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")

# 1. Generate sitemap.xml for Google indexing
urls = [f"  <url><loc>{BASE_URL}/</loc><lastmod>{now_iso}</lastmod><changefreq>hourly</changefreq><priority>1.0</priority></url>"]
Path("sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "\n".join(urls) + "\n</urlset>\n",
    encoding="utf-8"
)

# 2. Compute live hub & company stats for README.md
hubs = ["Bengaluru", "Hyderabad", "Noida", "Delhi", "Mumbai", "Pune", "Uttar Pradesh", "Remote", "India"]
hub_counts = {
    h: sum(1 for j in jobs if h.lower() in f"{j.get('location','')} {j.get('country','')}".lower())
    for h in hubs
}
top_cos = Counter(j.get("company", "Unknown") for j in jobs if j.get("company")).most_common(10)

block = [
    "<!-- LIVE_STATS_START -->",
    f"## 📊 Live Hiring Pulse (Updated `{now_iso} UTC`)",
    f"- **Total Verified Fresh Roles:** `{len(jobs)}`",
    f"- **Active Hiring Companies:** `{len({j.get('company') for j in jobs if j.get('company')})}`",
    "",
    "| Hub / Region | Live Open Roles |",
    "| :--- | :---: |",
    *[f"| {h} | **{c}** |" for h, c in hub_counts.items()],
    "",
    "**Top Hiring Companies Right Now:** " + ", ".join(f"{c} ({n})" for c, n in top_cos),
    "<!-- LIVE_STATS_END -->",
]
digest_md = "\n".join(block)

readme = Path("README.md")
text = readme.read_text(encoding="utf-8") if readme.exists() else "# UTO Jobs\n"
if "<!-- LIVE_STATS_START -->" in text and "<!-- LIVE_STATS_END -->" in text:
    pre = text.split("<!-- LIVE_STATS_START -->")[0]
    post = text.split("<!-- LIVE_STATS_END -->")[1]
    text = pre + digest_md + post
else:
    text = text.rstrip() + "\n\n" + digest_md + "\n"

readme.write_text(text, encoding="utf-8")
print(f"Updated sitemap.xml and README.md with {len(jobs)} live jobs.")
