import datetime, glob, html, json, os, re
from collections import defaultdict

REAL_DOMAIN = "https://vercel.app"
OUT_DIR = "jobs"
os.makedirs(OUT_DIR, exist_ok=True)
today = datetime.date.today().isoformat()
valid_through = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()

# 1. Clean robots.txt (Google Starter Guide: simple, explicit Allow + Sitemap)
with open("robots.txt", "w", encoding="utf-8") as f:
    f.write(f"User-agent: *\nAllow: /\n\nSitemap: {REAL_DOMAIN}/sitemap.xml\n")

# 2. Load jobs.json
with open("jobs.json", "r", encoding="utf-8") as f:
    raw = json.load(f)
jobs = raw if isinstance(raw, list) else raw.get("jobs", [])

def slugify(text):
    return re.sub(r'[^a-z0-9]+', '-', (text or '').lower()).strip('-')

# 3. Build Descriptive Topical Directories (Google Guide: Group topically similar pages in directories)
buckets = defaultdict(list)
roles = [
    ("Software Engineer", ["software engineer", "sde", "software developer"]),
    ("Frontend Developer", ["frontend", "front-end", "react", "next.js", "vue", "angular"]),
    ("Backend Developer", ["backend", "back-end", "node", "django", "golang", "java", "spring", "fastapi"]),
    ("Full Stack Developer", ["full stack", "fullstack", "full-stack"]),
    ("AI ML Engineer", ["ai", "machine learning", "llm", "deep learning", "nlp", "data scientist"]),
    ("DevOps Cloud Engineer", ["devops", "sre", "kubernetes", "aws", "cloud"]),
    ("Data Business Analyst", ["data analyst", "business analyst", "analytics"]),
    ("Product Manager", ["product manager", "apm"]),
    ("2026 Freshers & Internships", ["intern", "internship", "fresher", "graduate", "2026"])
]
hubs = [
    ("Bengaluru", ["bengaluru", "bangalore"]),
    ("Hyderabad", ["hyderabad"]),
    ("Delhi NCR Noida Gurgaon", ["delhi", "noida", "gurgaon", "gurugram", "ncr"]),
    ("Mumbai Pune", ["mumbai", "pune"]),
    ("Uttar Pradesh Lucknow", ["uttar pradesh", "lucknow", "kanpur", "noida"]),
    ("India", ["india"]),
    ("Worldwide Remote", ["remote"])
]

for j in jobs:
    blob = f"{j.get('title','')} {j.get('category','')} {j.get('level','')}".lower()
    loc_blob = f"{j.get('location','')} {j.get('country','')} {'remote' if j.get('remote') else ''}".lower()
    m_roles = [r for r, kws in roles if any(k in blob for k in kws)]
    m_hubs = [h for h, kws in hubs if any(k in loc_blob for k in kws)]

    for r in m_roles:
        buckets[(f"{r} Jobs", slugify(f"{r}-jobs"))].append(j)
        for h in m_hubs:
            buckets[(f"{r} Jobs in {h}", slugify(f"{r}-jobs-in-{h}"))].append(j)
    for h in m_hubs:
        buckets[(f"Tech Jobs in {h}", slugify(f"tech-jobs-in-{h}"))].append(j)
    comp = (j.get("company") or "").strip()
    if len(comp) > 2:
        buckets[(f"{comp} Careers and Open Jobs", slugify(f"{comp}-careers"))].append(j)

for old_f in os.listdir(OUT_DIR):
    if old_f.endswith(".html"):
        os.remove(os.path.join(OUT_DIR, old_f))

valid_buckets = [(t, s, items) for (t, s), items in sorted(buckets.items(), key=lambda x: -len(x[1])) if len(items) >= 2 and s]

sitemap_entries = [
    f"  <url>\n    <loc>{REAL_DOMAIN}/</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>hourly</changefreq>\n    <priority>1.0</priority>\n  </url>",
    f"  <url>\n    <loc>{REAL_DOMAIN}/{OUT_DIR}/index.html</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>daily</changefreq>\n    <priority>0.9</priority>\n  </url>"
]

mesh_links = "".join(
    f'<a class="chip" href="{REAL_DOMAIN}/{OUT_DIR}/{s}.html">{html.escape(t)} ({len(it)})</a>'
    for t, s, it in valid_buckets[:16]
)

for page_title, slug, items in valid_buckets:
    page_url = f"{REAL_DOMAIN}/{OUT_DIR}/{slug}.html"
    top_items = items[:30]

    graph = [
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "UTO Jobs", "item": f"{REAL_DOMAIN}/"},
                {"@type": "ListItem", "position": 2, "name": "Job Hubs", "item": f"{REAL_DOMAIN}/{OUT_DIR}/index.html"},
                {"@type": "ListItem", "position": 3, "name": page_title, "item": page_url}
            ]
        }
    ]
    for it in top_items[:10]:
        graph.append({
            "@type": "JobPosting",
            "title": it.get("title", "Software Role"),
            "description": f"{it.get('title')} at {it.get('company')} ({it.get('location')}). Direct ATS application link via UTO Jobs.",
            "datePosted": today,
            "validThrough": valid_through,
            "directApply": True,
            "employmentType": "INTERN" if "intern" in (it.get("level") or "").lower() else "FULL_TIME",
            "hiringOrganization": {"@type": "Organization", "name": it.get("company", "Hiring Company")},
            "jobLocation": {"@type": "Place", "address": it.get("location", "Remote")}
        })

    cards_html = "\n".join(
        f'<article class="card"><div><h3><a href="{html.escape(it.get("url", REAL_DOMAIN))}" target="_blank" rel="noopener noreferrer">{html.escape(it.get("title",""))}</a></h3>'
        f'<p>{html.escape(it.get("company",""))} • {html.escape(it.get("location",""))} • {html.escape(it.get("level",""))}</p></div>'
        f'<a class="btn" href="{html.escape(it.get("url", REAL_DOMAIN))}" target="_blank" rel="noopener noreferrer">Apply on Company Site</a></article>'
        for it in top_items
    )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(page_title)} ({len(items)} Openings) — UTO Jobs</title>
  <meta name="description" content="Browse {len(items)} verified {html.escape(page_title)} posted in the last 24 hours with direct company application links on UTO Jobs.">
  <link rel="canonical" href="{page_url}">
  <script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@graph": graph})}</script>
  <style>
    body {{ background:#131314; color:#e3e3e3; font-family:system-ui,-apple-system,sans-serif; max-width:880px; margin:0 auto; padding:1.5rem 1rem 3rem; }}
    a {{ color:#8ab4f8; text-decoration:none; }}
    .nav {{ display:flex; justify-content:space-between; padding-bottom:1rem; border-bottom:1px solid #282a2c; margin-bottom:1.5rem; }}
    .card {{ background:#1e1f20; border:1px solid #333537; border-radius:12px; padding:1rem 1.25rem; margin-bottom:0.75rem; display:flex; justify-content:space-between; align-items:center; gap:1rem; }}
    .card h3 {{ margin:0 0 0.25rem; font-size:1rem; }}
    .card p {{ margin:0; color:#9aa0a6; font-size:0.85rem; }}
    .btn {{ background:#a8c7fa; color:#062e6f; padding:0.45rem 0.95rem; border-radius:999px; font-weight:600; font-size:0.82rem; white-space:nowrap; }}
    .chip {{ display:inline-block; background:#1e1f20; border:1px solid #333537; color:#e3e3e3; padding:0.35rem 0.75rem; border-radius:999px; font-size:0.8rem; margin:0.25rem; }}
  </style>
</head>
<body>
  <nav class="nav"><a href="{REAL_DOMAIN}/">UTO Jobs Home ({len(jobs):,} Live Jobs)</a><a href="{REAL_DOMAIN}/{OUT_DIR}/index.html">All Job Hubs</a></nav>
  <h1>{html.escape(page_title)}</h1>
  <p style="color:#9aa0a6;">Showing {len(top_items)} of {len(items)} fresh direct-ATS roles • Updated {today}</p>
  {cards_html}
  <section style="margin-top:2rem;padding-top:1.25rem;border-top:1px solid #282a2c;">
    <h2 style="font-size:0.95rem;color:#9aa0a6;">Explore Related Hiring Hubs</h2>
    {mesh_links}
  </section>
</body>
</html>"""
    with open(os.path.join(OUT_DIR, f"{slug}.html"), "w", encoding="utf-8") as f:
        f.write(doc)

    sitemap_entries.append(
        f"  <url>\n    <loc>{page_url}</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>daily</changefreq>\n    <priority>0.85</priority>\n  </url>"
    )

# Directory index page (jobs/index.html)
all_links = "\n".join(f'<li><a href="{REAL_DOMAIN}/{OUT_DIR}/{s}.html">{html.escape(t)}</a> ({len(it)})</li>' for t, s, it in valid_buckets)
with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
    f.write(f"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>All Direct-ATS Job Hubs ({len(valid_buckets)} Tracks) — UTO Jobs</title>
<link rel="canonical" href="{REAL_DOMAIN}/{OUT_DIR}/index.html">
<style>body{{background:#131314;color:#e3e3e3;font-family:system-ui,sans-serif;max-width:880px;margin:0 auto;padding:2rem 1rem;}}a{{color:#8ab4f8;text-decoration:none;}}ul{{columns:2;line-height:1.9;}}</style>
</head><body><p><a href="{REAL_DOMAIN}/">← UTO Jobs Home</a></p><h1>UTO Jobs Directory ({len(valid_buckets)} Hiring Hubs)</h1><ul>{all_links}</ul></body></html>""")

with open("sitemap.xml", "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://sitemaps.org">\n' + "\n".join(sitemap_entries) + "\n</urlset>\n")

# 4. Upgrade index.html per Google SEO Starter Guide (Clean Title, No Meta Keywords, Static SSR Fallback for Googlebot, Canonical)
with open("index.html", "r", encoding="utf-8") as f:
    idx = f.read()

# Fix any broken generic vercel.app links in index.html
idx = re.sub(r'https://(?:abhinavjustcode\.github\.io/uto-jobs|uto-jobs\.vercel\.app|vercel\.app)/?', REAL_DOMAIN + "/", idx)
idx = idx.replace(REAL_DOMAIN + "//", REAL_DOMAIN + "/")

# Remove deprecated meta keywords (Google Guide: "Google Search doesn't use the keywords meta tag")
idx = re.sub(r'<meta\s+name="keywords"[^>]*>\s*', '', idx, flags=re.IGNORECASE)

# Clean, natural Title & Description (Google Guide: "clear and concise, no keyword stuffing")
idx = re.sub(r'<title>.*?</title>', '<title>UTO Jobs — Fresh Direct-ATS Jobs &amp; Internships</title>', idx, count=1, flags=re.DOTALL)

# Inject static server-rendered job list inside <noscript> + crawlable footer hub links so Googlebot sees live jobs immediately
ssr_items = "\n".join(
    f'<li><a href="{html.escape(j.get("url", REAL_DOMAIN))}">{html.escape(j.get("title",""))} at {html.escape(j.get("company",""))} ({html.escape(j.get("location",""))})</a></li>'
    for j in jobs[:35]
)
ssr_block = f"""
<noscript id="uto-googlebot-ssr">
  <section aria-label="Latest Direct-ATS Job Openings">
    <h2>Latest Fresh Jobs on UTO Jobs ({len(jobs):,} Active Openings)</h2>
    <p><a href="{REAL_DOMAIN}/{OUT_DIR}/index.html">Browse all {len(valid_buckets)} Direct-ATS Hiring Hubs</a></p>
    <ul>{ssr_items}</ul>
  </section>
</noscript>
"""
idx = re.sub(r'<noscript id="uto-googlebot-ssr">.*?</noscript>\s*', '', idx, flags=re.DOTALL)
if "</body>" in idx:
    idx = idx.replace("</body>", ssr_block + "\n</body>", 1)

with open("index.html", "w", encoding="utf-8") as f:
    f.write(idx)

print(f"✅ Google SEO Starter Guide Upgrade Complete: {len(valid_buckets)} pages + SSR fallback + {REAL_DOMAIN}/sitemap.xml")
