import html
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://" + "abhinavjustcode.github.io" + "/uto-jobs"
JOBS_FILE = Path("jobs.json")
OUT_DIR = Path("jobs")
OUT_DIR.mkdir(exist_ok=True)

CLUSTERS = [
    ("bengaluru-tech-jobs", "Bengaluru Tech & Startup Jobs", lambda j: any(k in f"{j.get('location','')} {j.get('title','')}".lower() for k in ["bengaluru", "bangalore"])),
    ("hyderabad-tech-jobs", "Hyderabad Tech & GCC Jobs", lambda j: "hyderabad" in f"{j.get('location','')} {j.get('title','')}".lower()),
    ("delhi-ncr-noida-gurgaon-jobs", "Delhi NCR, Noida & Gurugram Tech Jobs", lambda j: any(k in f"{j.get('location','')} {j.get('title','')}".lower() for k in ["noida", "gurgaon", "gurugram", "delhi", "ncr"])),
    ("mumbai-pune-tech-jobs", "Mumbai & Pune Tech Jobs", lambda j: any(k in f"{j.get('location','')} {j.get('title','')}".lower() for k in ["mumbai", "pune"])),
    ("uttar-pradesh-lucknow-noida-jobs", "Uttar Pradesh (Lucknow & Noida) Tech Jobs", lambda j: any(k in f"{j.get('location','')} {j.get('title','')}".lower() for k in ["uttar pradesh", "lucknow", "noida", "kanpur", "varanasi", "agra"])),
    ("india-remote-tech-jobs", "India Remote Tech Jobs", lambda j: "india" in f"{j.get('location','')} {j.get('country','')}".lower() and "remote" in f"{j.get('location','')} {j.get('title','')} {' '.join(j.get('tags') or [])}".lower()),
    ("ai-ml-engineer-jobs", "AI, Machine Learning & LLM Engineer Jobs", lambda j: bool(re.search(r"\b(ai|ml|machine learning|llm|deep learning|nlp|computer vision|genai|applied scientist)\b", f"{j.get('title','')} {' '.join(j.get('tags') or [])}".lower()))),
    ("backend-engineer-jobs", "Backend & Distributed Systems Jobs", lambda j: bool(re.search(r"\b(backend|back-end|distributed|golang|python|java|rust|microservices|platform engineer)\b", j.get("title", "").lower()))),
    ("frontend-fullstack-jobs", "Frontend & Full-Stack Developer Jobs", lambda j: bool(re.search(r"\b(frontend|front-end|full[- ]?stack|react|typescript|next\.?js|ui engineer)\b", j.get("title", "").lower()))),
    ("devops-cloud-sre-jobs", "DevOps, Cloud & SRE Jobs", lambda j: bool(re.search(r"\b(devops|sre|site reliability|kubernetes|cloud|infrastructure|devsecops)\b", j.get("title", "").lower()))),
    ("software-internships-fresher-jobs", "Software Internships & 2026 Fresher Jobs", lambda j: bool(re.search(r"\b(intern|internship|fresher|graduate|2025|2026|entry[- ]level|trainee|apprentice)\b", f"{j.get('title','')} {' '.join(j.get('tags') or [])}".lower()))),
    ("worldwide-remote-software-jobs", "Worldwide Remote Software Jobs", lambda j: "remote" in f"{j.get('location','')} {' '.join(j.get('tags') or [])}".lower()),
]

def main():
    if not JOBS_FILE.exists():
        raise SystemExit("jobs.json missing")
    raw = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
    jobs = raw["jobs"] if isinstance(raw, dict) and "jobs" in raw else (raw if isinstance(raw, list) else [])
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    urls = [f"{BASE_URL}/"]
    for slug, title, pred in CLUSTERS:
        matched = [j for j in jobs if pred(j)]
        top_cos = Counter(j.get("company", "") for j in matched if j.get("company")).most_common(5)
        page_url = f"{BASE_URL}/jobs/{slug}.html"
        urls.append(page_url)

        ld_items = [
            {
                "@type": "ListItem",
                "position": i,
                "item": {
                    "@type": "JobPosting",
                    "title": j.get("title", "Software Engineer"),
                    "datePosted": (j.get("posted") or now_iso)[:10],
                    "hiringOrganization": {"@type": "Organization", "name": j.get("company", "Company")},
                    "jobLocation": {"@type": "Place", "address": j.get("location", "Remote")},
                    "url": j.get("url", f"{BASE_URL}/")
                }
            }
            for i, j in enumerate(matched[:15], 1)
        ]

        cards = "\n".join(
            f'<article class="card"><div><h2><a href="{html.escape(j.get("url","#"))}" target="_blank" rel="noopener">{html.escape(j.get("title","Role"))}</a></h2>'
            f'<div class="meta"><strong>{html.escape(j.get("company","Company"))}</strong> &bull; {html.escape(j.get("location","Remote"))}</div></div>'
            f'<a class="apply" href="{html.escape(j.get("url","#"))}" target="_blank" rel="noopener">Apply &nearr;</a></article>'
            for j in matched[:120]
        ) or '<p class="meta">Fresh roles sync every 30 minutes. <a href="../index.html" style="color:#38bdf8;">Browse all live roles &rarr;</a></p>'

        other_links = " &bull; ".join(
            f'<a href="./{s}.html">{html.escape(t)}</a>' for s, t, _ in CLUSTERS if s != slug
        )

        page_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{html.escape(title)} ({len(matched)} Live) — UTO Jobs</title>
  <meta name="description" content="Direct-apply {html.escape(title)} updated every 30 minutes on UTO Jobs.">
  <link rel="canonical" href="{page_url}">
  <meta property="og:title" content="{html.escape(title)} — UTO Jobs">
  <meta property="og:url" content="{page_url}">
  <script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "ItemList", "name": title, "itemListElement": ld_items})}</script>
  <style>
    body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:#020617; color:#f8fafc; line-height:1.5; }}
    .wrap {{ max-width:920px; margin:0 auto; padding:24px 16px 64px; }}
    a {{ color:#38bdf8; text-decoration:none; }}
    .hero {{ background:#0f172a; border:1px solid #1e293b; border-radius:14px; padding:20px; margin:16px 0; }}
    .badge {{ display:inline-block; background:#064e3b; color:#34d399; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:700; margin-right:6px; }}
    .card {{ display:flex; justify-content:space-between; align-items:center; gap:12px; background:#0f172a; border:1px solid #1e293b; border-radius:10px; padding:13px 15px; margin-bottom:9px; }}
    .card h2 {{ margin:0 0 4px; font-size:15.5px; }}
    .card h2 a {{ color:#f8fafc; }}
    .meta {{ font-size:13px; color:#94a3b8; }}
    .apply {{ background:#2563eb; color:#fff; padding:7px 13px; border-radius:8px; font-size:13px; font-weight:700; white-space:nowrap; }}
    footer {{ margin-top:28px; padding-top:16px; border-top:1px solid #1e293b; font-size:12.5px; color:#94a3b8; }}
  </style>
</head>
<body>
  <div class="wrap">
    <nav><a href="../index.html">&larr; Back to UTO Jobs Live Feed</a></nav>
    <section class="hero">
      <h1 style="margin:0 0 8px;font-size:24px;">{html.escape(title)}</h1>
      <span class="badge">{len(matched)} Live Roles</span>
      <span class="badge">Direct ATS Links</span>
      {f'<span class="badge">Hiring: {", ".join(html.escape(c) for c, _ in top_cos)}</span>' if top_cos else ''}
    </section>
    <main>{cards}</main>
    <footer>{other_links}</footer>
  </div>
</body>
</html>"""
        (OUT_DIR / f"{slug}.html").write_text(page_html, encoding="utf-8")

    sitemap_ns = "http://" + "www.sitemaps.org" + "/schemas/sitemap/0.9"
    sitemap_body = "\n".join(
        f"  <url><loc>{u}</loc><lastmod>{now_iso}</lastmod><changefreq>hourly</changefreq><priority>{'1.0' if u == BASE_URL + '/' else '0.8'}</priority></url>"
        for u in urls
    )
    Path("sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="{sitemap_ns}">\n{sitemap_body}\n</urlset>\n',
        encoding="utf-8"
    )
    print(f"Generated {len(CLUSTERS)} hub pages in jobs/ and updated sitemap.xml")

if __name__ == "__main__":
    main()
