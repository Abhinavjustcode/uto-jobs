import datetime, html, json, os, re
from collections import defaultdict

REAL_DOMAIN = "https://uto-jobs.vercel.app"
OUT_DIR = "jobs"
os.makedirs(OUT_DIR, exist_ok=True)

# 1. Fix any broken generic vercel.app or github.io URLs across index.html, robots.txt, vercel.json
for fname in ["robots.txt", "vercel.json", "build_programmatic_pages.py"]:
    if os.path.exists(fname):
        with open(fname, "r", encoding="utf-8") as f:
            txt = f.read()
        txt = re.sub(r'https://(?:abhinavjustcode\.github\.io/uto-jobs|uto-jobs\.vercel\.app|vercel\.app)/?', REAL_DOMAIN + "/", txt)
        txt = txt.replace(REAL_DOMAIN + "//", REAL_DOMAIN + "/")
        with open(fname, "w", encoding="utf-8") as f:
            f.write(txt)

# Ensure robots.txt explicitly allows all crawlers and points to the real sitemap
with open("robots.txt", "w", encoding="utf-8") as f:
    f.write(f"User-agent: *\nAllow: /\n\nSitemap: {REAL_DOMAIN}/sitemap.xml\n")

# 2. Load live jobs.json and build massive Programmatic SEO buckets
with open("jobs.json", "r", encoding="utf-8") as f:
    raw = json.load(f)
jobs = raw if isinstance(raw, list) else raw.get("jobs", [])

def slugify(text):
    return re.sub(r'[^a-z0-9]+', '-', (text or '').lower()).strip('-')

buckets = defaultdict(list)

roles = [
    ("Software Engineer", ["software engineer", "sde", "software developer"]),
    ("Frontend Developer", ["frontend", "front-end", "react", "next.js", "vue", "angular", "ui engineer"]),
    ("Backend Developer", ["backend", "back-end", "node", "django", "golang", "java", "spring", "fastapi"]),
    ("Full Stack Developer", ["full stack", "fullstack", "full-stack"]),
    ("AI ML Engineer", ["ai", "machine learning", "llm", "deep learning", "nlp", "data scientist", "genai"]),
    ("DevOps & Cloud Engineer", ["devops", "sre", "kubernetes", "aws", "cloud", "infrastructure"]),
    ("Data & Business Analyst", ["data analyst", "business analyst", "analytics", "bi analyst"]),
    ("Product Manager", ["product manager", "apm", "product owner"]),
    ("Mobile App Developer", ["android", "ios", "react native", "flutter", "mobile"]),
    ("Security & QA Engineer", ["security", "cyber", "qa", "sdet", "automation test"])
]

levels = [
    ("2026 Freshers & Entry Level", ["fresher", "entry", "graduate", "junior", "2025", "2026", "0-1", "1-2"]),
    ("Software Internships", ["intern", "internship", "trainee", "apprentice"]),
    ("Senior & Staff Tech", ["senior", "staff", "principal", "lead", "architect"])
]

hubs = [
    ("Bengaluru", ["bengaluru", "bangalore"]),
    ("Hyderabad", ["hyderabad"]),
    ("Delhi NCR Noida Gurgaon", ["delhi", "noida", "gurgaon", "gurugram", "ncr"]),
    ("Mumbai & Pune", ["mumbai", "pune"]),
    ("Uttar Pradesh Lucknow", ["uttar pradesh", "lucknow", "kanpur", "varanasi", "noida"]),
    ("Chennai & Kolkata", ["chennai", "kolkata"]),
    ("India", ["india"]),
    ("Worldwide Remote", ["remote"])
]

for j in jobs:
    blob = f"{j.get('title','')} {j.get('category','')} {j.get('level','')}".lower()
    loc_blob = f"{j.get('location','')} {j.get('country','')} {'remote' if j.get('remote') else ''}".lower()

    m_roles = [r for r, kws in roles if any(k in blob for k in kws)]
    m_levels = [l for l, kws in levels if any(k in blob for k in kws)]
    m_hubs = [h for h, kws in hubs if any(k in loc_blob for k in kws)]

    for r in m_roles:
        buckets[(f"{r} Jobs", slugify(f"{r}-jobs"))].append(j)
        for h in m_hubs:
            buckets[(f"{r} Jobs in {h}", slugify(f"{r}-jobs-in-{h}"))].append(j)

    for l in m_levels:
        buckets[(f"{l} Jobs", slugify(f"{l}-jobs"))].append(j)
        for h in m_hubs:
            buckets[(f"{l} Jobs in {h}", slugify(f"{l}-jobs-in-{h}"))].append(j)

    for h in m_hubs:
        buckets[(f"Latest Tech Jobs in {h}", slugify(f"tech-jobs-in-{h}"))].append(j)

    comp = (j.get("company") or "").strip()
    if len(comp) > 2:
        buckets[(f"{comp} Careers & Open Jobs", slugify(f"{comp}-careers-jobs"))].append(j)

today = datetime.date.today().isoformat()
valid_through = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()

# Clean old generated HTML files inside jobs/ so stale pages never linger
for old_f in os.listdir(OUT_DIR):
    if old_f.endswith(".html"):
        os.remove(os.path.join(OUT_DIR, old_f))

valid_buckets = [(t, s, items) for (t, s), items in sorted(buckets.items(), key=lambda x: -len(x[1])) if len(items) >= 2 and s]

sitemap_entries = [
    f"  <url>\n    <loc>{REAL_DOMAIN}/</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>hourly</changefreq>\n    <priority>1.0</priority>\n  </url>",
    f"  <url>\n    <loc>{REAL_DOMAIN}/{OUT_DIR}/index.html</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>daily</changefreq>\n    <priority>0.9</priority>\n  </url>"
]

# Build internal link mesh (top 18 hubs shown at bottom of every page for deep Googlebot crawling)
mesh_links = "".join(
    f'<a class="hub-chip" href="{REAL_DOMAIN}/{OUT_DIR}/{s}.html">{html.escape(t)} ({len(it)})</a>'
    for t, s, it in valid_buckets[:18]
)

for page_title, slug, items in valid_buckets:
    page_url = f"{REAL_DOMAIN}/{OUT_DIR}/{slug}.html"
    top_items = items[:35]

    # Rich Google Jobs Schema + BreadcrumbList Schema
    graph = [
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "UTO Jobs", "item": f"{REAL_DOMAIN}/"},
                {"@type": "ListItem", "position": 2, "name": "All Job Hubs", "item": f"{REAL_DOMAIN}/{OUT_DIR}/index.html"},
                {"@type": "ListItem", "position": 3, "name": page_title, "item": page_url}
            ]
        }
    ]
    for it in top_items[:12]:
        graph.append({
            "@type": "JobPosting",
            "title": it.get("title", "Tech Role"),
            "description": f"Apply directly to {it.get('title')} at {it.get('company')} in {it.get('location')}. Verified direct-ATS opening on UTO Jobs.",
            "datePosted": (j.get("posted") or j.get("first_seen") or today)[:10],
            "validThrough": valid_through,
            "directApply": True,
            "employmentType": "INTERN" if "intern" in (it.get("level") or "").lower() else "FULL_TIME",
            "hiringOrganization": {"@type": "Organization", "name": it.get("company", "Hiring Company")},
            "jobLocation": {"@type": "Place", "address": it.get("location", "Remote")}
        })

    schema_json = json.dumps({"@context": "https://schema.org", "@graph": graph})

    cards_html = "\n".join(
        f'<article class="card"><div><h3><a href="{html.escape(it.get("url", REAL_DOMAIN))}" target="_blank" rel="noopener noreferrer">{html.escape(it.get("title",""))}</a></h3>'
        f'<p><strong>{html.escape(it.get("company",""))}</strong> • {html.escape(it.get("location",""))} • {html.escape(it.get("level",""))} • Direct ATS</p></div>'
        f'<a class="apply-pill" href="{html.escape(it.get("url", REAL_DOMAIN))}" target="_blank" rel="noopener noreferrer">Apply ↗</a></article>'
        for it in top_items
    )

    page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(page_title)} ({len(items)} Live Roles) — UTO Jobs</title>
  <meta name="description" content="Explore {len(items)} fresh {html.escape(page_title)} posted in the last 24 hours. Direct company ATS links updated every 30 minutes on UTO Jobs.">
  <link rel="canonical" href="{page_url}">
  <meta property="og:site_name" content="UTO Jobs">
  <meta property="og:title" content="{html.escape(page_title)} — UTO Jobs">
  <meta property="og:url" content="{page_url}">
  <script type="application/ld+json">{schema_json}</script>
  <style>
    body {{ background:#131314; color:#e3e3e3; font-family:system-ui,-apple-system,sans-serif; max-width:900px; margin:0 auto; padding:1.75rem 1rem 3rem; }}
    a {{ color:#8ab4f8; text-decoration:none; }}
    .nav {{ display:flex; justify-content:space-between; align-items:center; padding-bottom:1rem; border-bottom:1px solid #282a2c; margin-bottom:1.5rem; }}
    .card {{ background:#1e1f20; border:1px solid #333537; border-radius:14px; padding:1rem 1.25rem; margin-bottom:0.8rem; display:flex; justify-content:space-between; align-items:center; gap:1rem; }}
    .card:hover {{ border-color:#5f6368; background:#282a2c; }}
    .card h3 {{ margin:0 0 0.3rem; font-size:1.02rem; }}
    .card p {{ margin:0; color:#9aa0a6; font-size:0.85rem; }}
    .apply-pill {{ background:#a8c7fa; color:#062e6f; padding:0.45rem 1rem; border-radius:999px; font-weight:600; font-size:0.84rem; white-space:nowrap; }}
    .mesh {{ margin-top:2.5rem; padding-top:1.5rem; border-top:1px solid #282a2c; }}
    .hub-chip {{ display:inline-block; background:#1e1f20; border:1px solid #333537; color:#e3e3e3; padding:0.35rem 0.75rem; border-radius:999px; font-size:0.8rem; margin:0.25rem; }}
    .hub-chip:hover {{ border-color:#8ab4f8; color:#8ab4f8; }}
  </style>
</head>
<body>
  <nav class="nav">
    <a href="{REAL_DOMAIN}/"><strong>UTO Jobs</strong> ← Live Search ({len(jobs):,} Jobs)</a>
    <a href="{REAL_DOMAIN}/{OUT_DIR}/index.html">All Job Hubs</a>
  </nav>
  <h1>{html.escape(page_title)}</h1>
  <p style="color:#9aa0a6;margin-bottom:1.25rem;">Showing {len(top_items)} of {len(items)} verified direct-ATS openings • Updated {today}</p>
  {cards_html}
  <section class="mesh">
    <h2 style="font-size:1rem;color:#9aa0a6;margin-bottom:0.75rem;">Popular Direct-ATS Job Hubs on UTO Jobs</h2>
    {mesh_links}
  </section>
</body>
</html>"""

    with open(os.path.join(OUT_DIR, f"{slug}.html"), "w", encoding="utf-8") as f:
        f.write(page_html)

    sitemap_entries.append(
        f"  <url>\n    <loc>{page_url}</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>daily</changefreq>\n    <priority>0.85</priority>\n  </url>"
    )

# 3. Build Master Directory Hub (jobs/index.html) for 1-click Googlebot crawlability
all_links_html = "\n".join(
    f'<li><a href="{REAL_DOMAIN}/{OUT_DIR}/{s}.html">{html.escape(t)}</a> <span style="color:#9aa0a6;">({len(it)} roles)</span></li>'
    for t, s, it in valid_buckets
)
hub_index = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>All Direct-ATS Job Hubs, Cities & Hiring Companies ({len(valid_buckets)} Tracks) — UTO Jobs</title>
  <meta name="description" content="Browse {len(valid_buckets)} curated tech job tracks by role, Indian city hubs, remote work, and top hiring companies on UTO Jobs.">
  <link rel="canonical" href="{REAL_DOMAIN}/{OUT_DIR}/index.html">
  <style>
    body {{ background:#131314; color:#e3e3e3; font-family:system-ui,-apple-system,sans-serif; max-width:900px; margin:0 auto; padding:2rem 1rem; }}
    a {{ color:#8ab4f8; text-decoration:none; }}
    ul {{ columns: 2; gap: 2rem; line-height: 1.9; padding-left: 1.2rem; }}
    @media (max-width: 640px) {{ ul {{ columns: 1; }} }}
  </style>
</head>
<body>
  <p><a href="{REAL_DOMAIN}/">← Back to UTO Jobs Live Search</a></p>
  <h1>UTO Jobs Directory — {len(valid_buckets)} Direct-ATS Hiring Hubs</h1>
  <p style="color:#9aa0a6;">Updated {today} • {len(jobs):,} live verified openings</p>
  <ul>{all_links_html}</ul>
</body>
</html>"""

with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
    f.write(hub_index)

# 4. Write complete sitemap.xml
sitemap_xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(sitemap_entries) + "\n</urlset>\n"
with open("sitemap.xml", "w", encoding="utf-8") as f:
    f.write(sitemap_xml)

print(f"🚀 CRAZY SEO BUILT: {len(valid_buckets)} static landing pages + directory hub + {len(sitemap_xml.splitlines())} lines in sitemap.xml")
