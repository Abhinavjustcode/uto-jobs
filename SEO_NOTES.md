# UTO Jobs SEO / Google Jobs notes

## How it works now
- `generate_seo_pages.py` is the single SEO generator (the two legacy
  scripts delegate to it). CI already runs it every pipeline cycle.
- It writes one page per job (`jobs/<title>-at-<company>-<hash>.html`,
  capped at `UTO_MAX_JOB_PAGES`, default 4000, India + internships +
  freshest first) with complete JobPosting JSON-LD, plus threshold-gated
  landing pages (role×city/state, internships×city, mass hiring, remote,
  company; minimum 8 jobs, companies 5 — no thin pages).
- `sitemap.xml` is a sitemap index → `sitemap-pages.xml` +
  `sitemap-jobs-1.xml` (50k URL cap per child). `robots.txt` points at it,
  so no manual sitemap submission is needed for discovery.
- Expired jobs (validThrough = posted + 30 days, or older than 60 days)
  get no page and no sitemap entry; stale generated pages are deleted on
  each run, so closed jobs vanish on the next pipeline cycle.
- `baseSalary` is emitted only when a listing has real salary data.
  Approximate salary shown in the UI never enters schema.
- Canonical domain: `UTO_SITE_URL` env, default `https://uto-jobs.pages.dev`.
  If the primary domain changes, set the env var in CI and regenerate.
- IndexNow: key in `indexnow_key.txt`, hosted at `/<key>.txt` via
  `build_site.sh`; `indexnow_ping.py --soft` runs best-effort in the
  pipeline (Bing/Yandex). Google does not use IndexNow.

## One-time manual step (site owner)
- Google Search Console: verify `uto-jobs.pages.dev` (the
  `googledb42773bd7155494.html` file is already in the repo root — if that
  verification is still valid, just confirm the property and check the
  Sitemaps report). This speeds up discovery and shows indexing errors;
  ranking itself is never guaranteed by anyone.

## Honest limits
- Job descriptions in schema are built from listing fields (title, company,
  location, level, skills/tags) because source data has no description
  text. If crawlers start capturing real descriptions, feed them into
  `description_text()` — richer descriptions help Google Jobs quality.
- Only the freshest ~4000 jobs get individual pages; raise
  `UTO_MAX_JOB_PAGES` if repo/deploy size stays acceptable.
