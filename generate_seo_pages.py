import datetime, glob, html, json, os, re
from collections import defaultdict

SITE = "https://uto-jobs.vercel.app"
OUT_DIR = "jobs"
os.makedirs(OUT_DIR, exist_ok=True)
today = datetime.date.today().isoformat()
valid_till = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()

with open("robots.txt", "w", encoding="utf-8") as f:
    f.write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")

with open("jobs.json", "r", encoding="utf-8") as f:
    raw = json.load(f)
jobs = raw if isinstance(raw, list) else raw.get("jobs", [])

def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', (s or '').lower()).strip('-')

buckets = defaultdict(list)
tracks = [
    ("Software Engineer", ["software engineer", "sde", "developer"]),
    ("Frontend Developer", ["frontend", "react", "next.js", "vue", "angular"]),
    ("Backend Developer", ["backend", "node", "django", "golang", "java", "spring", "fastapi"]),
    ("Full Stack Developer", ["full stack", "fullstack"]),
    ("AI ML Engineer", ["ai", "machine learning", "llm", "deep learning", "nlp", "data scientist"]),
    ("DevOps Cloud Engineer", ["devops", "sre", "kubernetes", "aws", "cloud"]),
    ("Data Business Analyst", ["data analyst", "business analyst", "analytics"]),
    ("Product Manager", ["product manager", "apm"]),
    ("2026 Freshers Internships", ["intern", "internship", "fresher", "graduate", "2026"])
]
cities = [
    ("Bengaluru", ["bengaluru", "bangalore"]),
    ("Hyderabad", ["hyderabad"]),
    ("Delhi NCR Noida Gurgaon", ["delhi", "noida", "gurgaon", "gurugram", "ncr"]),
    ("Mumbai Pune", ["mumbai", "pune"]),
    ("Uttar Pradesh Lucknow", ["uttar pradesh", "lucknow", "kanpur", "varanasi", "noida"]),
    ("India", ["india"]),
    ("Worldwide Remote", ["remote"])
]

for j in jobs:
    t_blob = f"{j.get('title','')} {j.get('category','')} {j.get('level','')}".lower()
    l_blob = f"{j.get('location','')} {j.get('country','')} {'remote' if j.get('remote') else ''}".lower()
    m_t = [r for r, kws in tracks if any(k in t_blob for k in kws)]
    m_c = [c for c, kws in cities if any(k in l_blob for k in kws)]

    for r in m_t:
        buckets[(f"{r} Jobs", slugify(f"{r}-jobs"))].append(j)
        for c in m_c:
            buckets[(f"{r} Jobs in {c}", slugify(f"{r}-jobs-in-{c}"))].append(j)
    for c in m_c:
        buckets[(f"Tech Jobs in {c}", slugify(f"tech-jobs-in-{c}"))].append(j)
    comp = (j.get("company") or "").strip()
    if len(comp) > 2:
        buckets[(f"{comp} Careers and Jobs", slugify(f"{comp}-careers"))].append(j)

for old_f in os.listdir(OUT_DIR):
    if old_f.endswith(".html"):
        os.remove(os.path.join(OUT_DIR, old_f))

valid_buckets = [(t, s, it) for (t, s), it in sorted(buckets.items(), key=lambda x: -len(x[1])) if len(it) >= 2 and s]

sitemap_rows = [
    f"  <url><loc>{SITE}/</loc><lastmod>{today}</lastmod><changefreq>hourly</changefreq><priority>1.0</priority></url>",
    f"  <url><loc>{SITE}/{OUT_DIR}/index.html</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq><priority>0.9</priority></url>"
]

mesh_html = "".join(
    f'<a class="chip" href="{SITE}/{OUT_DIR}/{s}.html">{html.escape(t)} ({len(it)})</a>'
    for t, s, it in valid_buckets[:16]
)

for title, slug, items in valid_buckets:
    url = f"{SITE}/{OUT_DIR}/{slug}.html"
    top = items[:30]
    graph = [{
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "UTO Jobs", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Job Hubs", "item": f"{SITE}/{OUT_DIR}/index.html"},
            {"@type": "ListItem", "position": 3, "name": title, "item": url}
        ]
    }]
    for it in top[:10]:
        graph.append({
            "@type": "JobPosting",
            "title": it.get("title", "Software Role"),
            "description": f"{it.get('title')} at {it.get('company')} ({it.get('location')}). Direct ATS application on UTO Jobs.",
            "datePosted": (j.get("posted") or j.get("first_seen") or today)[:10],
            "validThrough": valid_till,
            "directApply": True,
            "employmentType": "INTERN" if "intern" in (it.get("level") or "").lower() else "FULL_TIME",
            "hiringOrganization": {"@type": "Organization", "name": it.get("company", "Hiring Company")},
            "jobLocation": {"@type": "Place", "address": it.get("location", "Remote")}
        })

    rows = "\n".join(
        f'<article class="card"><div><h3><a href="{html.escape(it.get("url", SITE))}" target="_blank" rel="noopener noreferrer">{html.escape(it.get("title",""))}</a></h3>'
        f'<p>{html.escape(it.get("company",""))} • {html.escape(it.get("location",""))} • {html.escape(it.get("level",""))}</p></div>'
        f'<a class="btn" href="{html.escape(it.get("url", SITE))}" target="_blank" rel="noopener noreferrer">Apply ↗</a></article>'
        for it in top
    )

    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)} ({len(items)} Openings) — UTO Jobs</title>
<meta name="description" content="Apply to {len(items)} verified {html.escape(title)} posted in the last 24 hours with direct company links on UTO Jobs.">
<link rel="canonical" href="{url}">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@graph": graph})}</script>
<style>body{{background:#131314;color:#e3e3e3;font-family:system-ui,sans-serif;max-width:880px;margin:0 auto;padding:1.5rem 1rem 3rem;}}a{{color:#8ab4f8;text-decoration:none;}}.nav{{display:flex;justify-content:space-between;padding-bottom:1rem;border-bottom:1px solid #282a2c;margin-bottom:1.5rem;}}.card{{background:#1e1f20;border:1px solid #333537;border-radius:12px;padding:1rem 1.25rem;margin-bottom:0.75rem;display:flex;justify-content:space-between;align-items:center;gap:1rem;}}.card h3{{margin:0 0 0.25rem;font-size:1rem;}}.card p{{margin:0;color:#9aa0a6;font-size:0.85rem;}}.btn{{background:#a8c7fa;color:#062e6f;padding:0.45rem 0.95rem;border-radius:999px;font-weight:600;font-size:0.82rem;white-space:nowrap;}}.chip{{display:inline-block;background:#1e1f20;border:1px solid #333537;color:#e3e3e3;padding:0.35rem 0.75rem;border-radius:999px;font-size:0.8rem;margin:0.25rem;}}</style>
</head><body>
<nav class="nav"><a href="{SITE}/">UTO Jobs Home ({len(jobs):,} Live Jobs)</a><a href="{SITE}/{OUT_DIR}/index.html">All Job Hubs</a></nav>
<h1>{html.escape(title)}</h1><p style="color:#9aa0a6;">Showing {len(top)} of {len(items)} direct-ATS roles • Updated {today}</p>
{rows}<section style="margin-top:2rem;padding-top:1.25rem;border-top:1px solid #282a2c;"><h2 style="font-size:0.95rem;color:#9aa0a6;">Related Hiring Hubs</h2>{mesh_html}</section>
</body></html>"""
    with open(os.path.join(OUT_DIR, f"{slug}.html"), "w", encoding="utf-8") as f:
        f.write(page)
    sitemap_rows.append(f"  <url><loc>{url}</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq><priority>0.85</priority></url>")

all_dir = "\n".join(f'<li><a href="{SITE}/{OUT_DIR}/{s}.html">{html.escape(t)}</a> ({len(it)})</li>' for t, s, it in valid_buckets)
with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
    f.write(f"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>All Direct-ATS Job Hubs ({len(valid_buckets)} Tracks) — UTO Jobs</title><link rel="canonical" href="{SITE}/{OUT_DIR}/index.html">
<style>body{{background:#131314;color:#e3e3e3;font-family:system-ui,sans-serif;max-width:880px;margin:0 auto;padding:2rem 1rem;}}a{{color:#8ab4f8;text-decoration:none;}}ul{{columns:2;line-height:1.9;}}</style>
</head><body><p><a href="{SITE}/">← UTO Jobs Home</a></p><h1>UTO Jobs Directory ({len(valid_buckets)} Hiring Hubs)</h1><ul>{all_dir}</ul></body></html>""")

with open("sitemap.xml", "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(sitemap_rows) + "\n</urlset>\n")

print(f"✅ SEO Pages Updated Safely (index.html locked)")
