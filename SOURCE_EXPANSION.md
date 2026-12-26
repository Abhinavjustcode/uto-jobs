# Source Expansion — Internal Documentation

> **INTERNAL ONLY — not for publication.** Do not copy this file's internal notes into
> user-visible pages, posts, or copy. Public-facing labels must stay clean and generic
> (e.g. "Mass Hiring", "Startups Hiring", "Internships", "Jobs in Lucknow") and must
> never mention where any company list came from.
>
> Date: 2026-12-26. Scope: company/source registry additions only. Nothing was pushed
> or deployed, no crawler/build script was run, no frontend file was edited by this
> work, and no job listings were fabricated. Registries only take effect after the
> owner pushes and a crawler run happens, so the live site is untouched until then.

## What changed (exact file list)

| File | Change |
|---|---|
| `india_companies.txt` | Append-only: +721 lines (713 company names + 4 comment headers + 4 blank lines), 0 deletions |
| `ats_boards.json` | Append-only merge: +127 board entries, same single-line JSON format |
| `SOURCE_EXPANSION.md` | This file (new, internal) |

No other file was changed by this work. (`index.html`, `glass.css`, `personalize.js`
were being edited by a separate frontend agent at the same time; they are not part of
this change.)

Rollback, in `~/workspace/repos/uto-jobs`:

```bash
git checkout -- india_companies.txt ats_boards.json
rm SOURCE_EXPANSION.md
```

## Counts before / after

### `india_companies.txt`

- Lines: **1,292 → 2,013**
- Parser-visible names (simulating `india_sources.load_names`: skip `#` lines, split
  on commas): **1,662 → 2,375** entries, **1,247 → 1,960** unique case-insensitively
  (**+713** new unique names)
- Note: the pre-existing file already contained duplicates (157 duplicate lines
  case-insensitively, plus 14 comma-separated lines holding many names each). Those
  were left exactly as-is; additions were deduplicated case-insensitively against
  both existing lines and the comma-split parser names.

Added per clean category (specific categories counted first, so a company that fits
several appears only in the first):

| Category header in file | Candidates considered | Added | Already present | Filtered variants* |
|---|---:|---:|---:|---:|
| Mass Hiring | 245 | **95** | 51 | 86 |
| Regional SaaS and IT Services | 191 | **164** | 15 | 2 |
| Startups Hiring | 290 | **166** | 104 | 15 |
| Indian Tech | 693 | **288** | 103 | 290 |
| **Total** | **1,419** | **713** | 273 | 393 |

\* Filtered = "X India" variants whose base name X is already listed (the slug probe
would be identical, since the parser strips the word "india"), plus a small denylist
of non-company / invented sub-names. A further 40 initially-added names were removed
again after verification showed they already existed inside pre-existing
comma-separated lines (13 / 10 / 5 / 12 per category above; the "Added" column is
after that cleanup).

Internal category notes (not for publication): "Mass Hiring" covers large IT-services,
consulting, analytics, BPO and GCC employers that hire freshers at scale in India,
including the named majors that were missing (e.g. Tata Consultancy Services and
Nagarro already existed inside comma lines; the section adds the missing services/
consulting/analytics names around them). "Regional SaaS and IT Services" is weighted
toward Tamil Nadu / Chennai-headquartered SaaS and IT (Zoho, Freshworks, Chargebee,
Kissflow and Facilio were already present; GUVI, Ramco Systems, Aspire Systems,
Agilysys and Sutherland were missing and are now added, along with regional banks,
NBFCs, hospitals, cement, auto and manufacturing employers). "Startups Hiring" covers
real startups hiring in India or remotely, including YC- and accelerator-backed and
institute-spinout companies known from general knowledge — portfolio attribution is
**not** asserted per company. "Indian Tech" is the broad sweep: SaaS, fintech,
edtech, healthtech, e-commerce, media, retail, banking/insurance and IT services.

### `ats_boards.json`

- Boards: **700 → 827** (**+127**: Greenhouse +37, Lever +56, Ashby +34)
- Format unchanged: `{"boards": [["greenhouse"|"lever"|"ashby", slug], ...]}`,
  single line, no duplicates case-insensitively.
- Only confident slugs were added: every added slug already appears in the repo's own
  hardcoded board lists (`sync_jobs.py`, `india_ats_crawler.py`, `fast_sync.py` seed
  list), restricted to India-relevant or remote-hiring boards. Where a slug was not
  confident, the company **name** was added to `india_companies.txt` instead and the
  discovery probe will find (or miss) its board. Dead slugs are harmless: the reader
  treats a non-answering board as empty.

### Registries intentionally not edited

- `companies.json` (1,222 companies, unchanged): entries are
  `{"name", "url", "lists"}` where `url` is a careers page and `lists` is provenance
  that `companies.html` displays and links (`lists[0].split("/")[1]`). Inventing
  careers URLs or provenance would risk dead links and false attribution, and
  `verify_companies.py` deletes entries whose URL is clearly dead. Add entries here
  later only with a verified careers URL and real provenance.
- `gcc_registry.json` / `yc_registry.json` (unchanged): these are probe **outputs**
  (`checked_at`, `found`, `no_board_found`, …) written by `gcc_crawler.py --probe` /
  `yc_crawler.py --probe` in the manual `gcc-probe.yml` workflow. Hand-editing them
  would fake probe results; they refresh when that workflow is run.

## Format notes (from reading the crawler code)

- `india_companies.txt` is consumed by `india_sources.load_names()` (called from
  `sync_jobs.py`): lines starting with `#` are skipped, so comment headers are safe;
  each line is split on commas, so **company names must not contain commas**.
  `india_sources.slug_variants()` lowercases the name, strips suffix words
  (`pvt, private, ltd, limited, india, technologies, technology, tech, solutions,
  services, systems, labs, inc`) and probes up to 3 slug variants on each of
  Greenhouse, Lever, Ashby, SmartRecruiters and Workable via the fetchers in
  `sync_jobs.py`. Hits are cached in `discovered.json`; misses retry after 7 days.
- `ats_boards.json` is consumed by `yc_crawler.crawl()` as "harvested" boards: each
  `[kind, slug]` is read via Greenhouse/Lever/Ashby public APIs and only India
  locations or early-career titles (intern/trainee/fresher/…) are kept.
- `companies.json` is consumed by `company_jobs.py`: it resolves each company's board
  (Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Oracle, Workday)
  from the careers URL/page, falls back to a domain-equals-name slug guess, then to
  an Indeed company search (cached 6h). `sync_jobs.load_companies()` ignores the
  `companies` key (it only merges ATS-slug keys, which this file does not have).
- Hardcoded board lists also exist in `india_ats_crawler.py` (Greenhouse/Lever/Ashby),
  `discovery_engine.py` (`DIRECT_BOARDS`), `fast_sync.py` (seed + `slug_report.json`/
  `jobs_state.json`) and `india_discovery_boost.py` (seed slugs). Those are code, not
  registries, and were not edited.

## How the new entries get picked up

1. `india_companies.txt` names: next `sync_jobs.py` run inside `run_pipeline.py`
   (`core_ats` shard) probes the new names; boards that answer with jobs join the
   normal Greenhouse/Lever/Ashby/SmartRecruiters/Workable groups in the same run.
2. `ats_boards.json` boards: next `yc_crawler.py` run (`company_boards` shard in
   `run_pipeline.py`; it self-limits to once an hour via a minute check) reads them
   and keeps India / early-career roles.
3. Nothing changes on the live site until the owner pushes these files and the
   pipeline runs and publishes its data branch.

### Probe-load caveat (read before pushing)

`discovered.json` (the discovery cache) is written in the shard working directory
(`.tmp_shards/core_ats/`), which does **not** persist between GitHub Actions runs, and
`pipeline.yml` only restores `jobs.json`, `ai_jobs.json`, `discovered_ledger.json`,
`pipeline_health.json` and `last_good/*` from the data branch. So today every
pipeline run re-probes essentially all names: up to ~1,960 unique names × ≤3 slug
variants × 5 ATS endpoints ≈ up to ~29k small GETs at concurrency 40, inside a
90-second shard timeout (`run_pipeline.py` `SOURCES`: `core_ats`, 90s). The
pre-existing file already implied most of this load (~1,247 names); the +713 names
raise it by roughly half. If the shard starts timing out, the pipeline keeps the
previous shard data (zero-wipe guard), so the site should not break, but fresh
`core_ats` jobs would stall. Cheap fixes, in order: persist `discovered.json` on the
data branch (add it to the restore/publish lists in `pipeline.yml`) or via
`actions/cache`; or move full discovery probing to a daily job and let the frequent
pipeline only read cached boards. Persisting the cache also makes the 7-day miss
retry work as designed.

## Refresh cadence (current schedules + fastest safe)

Current (`.github/workflows/`, read-only inspection):

- `pipeline.yml`: cron `*/10 * * * *` **plus** a self-retrigger job that sleeps
  180s and dispatches the next run (the workflow itself notes GitHub cron often does
  not fire). Timeout 20 min; publishes a single-commit `data` branch; commits to
  `main` only rarely (daily SEO pages, hourly `jobs.json` copy while needed).
- `company-jobs.yml`: cron `23 * * * *` (hourly), timeout 25 min, publishes the
  `company-data` branch.
- `gcc-probe.yml`: manual `workflow_dispatch` only.
- `deploy-pages.yml`: on push to `main` (selected paths), after a successful
  pipeline run, or manual.

Fastest safe recommendation: **keep the pipeline at 10–15 minutes and company boards
hourly; do not go faster.** GitHub Actions cron has 5-minute granularity and
scheduled runs are routinely delayed or dropped under load, which is why the
self-retrigger loop exists; pushing cadence below ~10 minutes mainly multiplies ATS
requests (429 risk on Greenhouse/Lever/Ashby public APIs), runner queue time, and
data-branch force-push churn, while job postings themselves rarely appear minute to
minute. The one cadence worth changing is discovery probing (see caveat above):
daily, with a persisted cache, instead of every pipeline run. Manual
`workflow_dispatch` remains the way to force an immediate refresh after pushing
registry changes.

## Scale: toward 1–2 lakh jobs without lag (documentation only)

Current state, measured 2026-12-26 from the local clone: `jobs.json` is
**5,972,543 bytes (~5.7 MB)** holding **12,594 jobs** (6,359 India), generated
2026-12-25T19:49:59Z — about **474 bytes/job**. At the same bytes/job, 1 lakh jobs
≈ **47 MB** and 2 lakh ≈ **95 MB** uncompressed in a single JSON. No frontend should
download/parse that up front, on Cloudflare Pages or anywhere else; sharding is
required well before 1 lakh.

Who writes `jobs.json` today (from reading code; nothing was run):

- **Authoritative final writer: `run_pipeline.py`** — merges per-source shard files
  (`shards/*.json`, one per crawler in `SOURCES`) into `pool_map`, dedupes by
  normalized URL, applies the 24h recency filter and zero-wipe guards, then
  `atomic_write_json(JOBS_FILE, payload)` (+ `last_good/jobs.json`).
- Each crawler writes its **own** `jobs.json` inside its isolated shard directory
  (`.tmp_shards/<source>/`): `sync_jobs.py`, `yc_crawler.py`, `gcc_crawler.py`,
  `own_crawler.py`, `gh_lists.py`, `salary_feeds.py`, `discovery_engine.py`,
  `fast_sync.py`, `india_ats_crawler.py` (`--merge` merges into an existing file),
  `linkedin_safe.py` (merge-in-place). `merge_all.py` is an older alternative final
  writer. `company_jobs.py` writes `company_jobs.json`, `ai_opportunities_scraper.py`
  writes `ai_jobs.json` — separate feeds.
- Note the 24h recency filter in `run_pipeline.py` (`MAX_AGE_HOURS = 24`): reaching
  1–2 lakh *live* jobs needs either far more sources or a longer window (e.g. 7–14
  days for non-internship roles), not just more companies. That is a product/policy
  change, flagged here only.

Where sharding would hook in (crawler-side change, not implemented):

1. In `run_pipeline.py`, right after `merged` is sorted and guards pass, replace the
   single `atomic_write_json(JOBS_FILE, payload)` with a shard writer that emits
   e.g. `jobs/manifest.json` (small: `updated_at`, total, per-shard counts/bytes)
   plus category/role shards such as `jobs/internships.json`,
   `jobs/engineering.json`, `jobs/marketing.json`, `jobs/hr.json`, `jobs/mba.json`
   (and ideally a `jobs/fresh.json` newest-first shard for the default feed). Keep
   writing the monolithic `jobs.json` during migration, or replace it with the
   manifest once the frontend reads shards. The frontend then lazy-loads the
   personalized shard first and fetches others on demand; Cloudflare Pages serves
   each shard as a static file with its own cache headers.
2. Classification gap to fix at the same hook: `category` is missing/`None` for
   6,155 of the current 12,594 jobs, so shard assignment needs a title-based
   classifier at merge time (patterns already exist in `discovery_engine.enrich_job`
   and `generate_seo_pages.py` tracks) with an `other` shard as fallback.
3. Publish plumbing: `pipeline.yml` restore/publish file lists (data branch) and
   `deploy-pages.yml` data-fetch list must include `jobs/manifest.json` + shard
   files; keep the single-commit force-push pattern so the repo does not grow.
4. Keep each shard bounded (split by category × recency or cap ~2–5 MB/shard) so no
   single download is heavy on mobile networks.

## All-India coverage and state/city pages (documentation only)

Current SEO generators (read-only inspection; neither was run):

- `generate_seo_pages.py` (run by `pipeline.yml`, continue-on-error): builds
  `jobs/*.html` buckets from `jobs.json` — 9 role tracks × 7 place buckets
  (Bengaluru, Hyderabad, Delhi NCR Noida Gurgaon, Mumbai Pune, Uttar Pradesh
  Lucknow, India, Worldwide Remote) plus one page per company; buckets need ≥2 jobs;
  regenerates `sitemap.xml` and `jobs/index.html`; deletes and rewrites `jobs/*.html`
  each run. There are already ~1,666 files in `jobs/`.
- `build_programmatic_pages.py` (not referenced by any workflow): 12 hardcoded
  clusters (5 place clusters + role clusters), similar output, but its `BASE_URL`
  still points at the GitHub Pages host. Treat `generate_seo_pages.py` as the live
  path; do not run both into the same `jobs/` directory.

Cheap extension for state + major-city pages (clean labels only, e.g.
"Jobs in Lucknow", "Jobs in Uttar Pradesh", "Internships in Indore"):

1. Replace the hardcoded 7-entry `cities` list in `generate_seo_pages.py` with a
   gazetteer table: `(state, city, [aliases])` for all states/UTs and major cities
   (the frontend gazetteer being built separately can be the shared source), and add
   state-level buckets alongside city buckets in the same bucket loop. Matching is
   already substring-based on `location + country`, so aliases (e.g. Bangalore/
   Bengaluru, Gurgaon/Gurugram, Vizag/Visakhapatnam, Trivandrum/
   Thiruvananthapuram) are the main data work.
2. Guard against thin/duplicate pages: keep the ≥2-job threshold (consider ≥5 for
   role×city), cap role×place combinations to places with real volume, and emit a
   sitemap index if URL count grows past ~50k. District-level pages only where job
   volume exists; otherwise the state page + on-site search covers the district.
3. Location normalization is the prerequisite: ATS location strings are free text
   ("Bangalore, Karnataka, India", "Remote - India", "IN - Pune"), so a
   city/state normalizer at merge time in `run_pipeline.py` (writing structured
   `city`/`state` fields) would make both SEO buckets and frontend search exact
   instead of substring-based.

Registry/source gaps for non-metro India coverage noticed while reading code:

- India-location filters are narrow and inconsistent across crawlers:
  `yc_crawler.INDIA_RX` (also imported by `company_jobs.py`) and `gh_lists.py`
  recognize only ~11 places; `gcc_crawler.py` ~13; `discovery_engine.py` 14;
  `fast_pulse.py` ~14. A role located only in e.g. Jaipur, Kochi, Indore,
  Coimbatore, Bhubaneswar or Guwahati (without the word "India") can be dropped by
  those shards even when the board was read successfully. `india_sources.CITIES`
  (40 cities, aggregator APIs) and `sync_jobs.py` country regex are broader.
  Unifying on one shared gazetteer regex is the cheapest coverage win.
- The registries carry no location metadata per company, so coverage of a city
  depends entirely on what each ATS board prints in its location field.
- Non-metro hiring often sits on custom portals / Keka / Zoho Recruit / Naukri
  rather than Greenhouse/Lever/Ashby; `company_jobs.py` already handles
  SmartRecruiters/Workable/Recruitee/Oracle/Workday when a careers URL reveals them,
  and `fetch_ncs_india.py` + `jobspy_india.py` (limited `--pairs`) are the current
  non-ATS India sources. Expanding those (more city pairs, state job portals) is
  where district-level volume would come from; it is out of scope for this
  registry-only change.

## Verification performed

- `python3 -c json.load` equivalent on every JSON edited/read:
  `ats_boards.json` loads, 827 boards (Greenhouse 353, Ashby 326, Lever 148),
  0 duplicate `[kind, slug]` pairs case-insensitively, kinds ⊆
  {greenhouse, lever, ashby}, all 127 added slugs match `[a-z0-9][a-z0-9._-]*`.
  `companies.json` loads unchanged (1,222 companies).
- `india_companies.txt` line-format check with an own reimplementation of the
  parser (repo scripts were not run): comment headers are skipped, no added name
  contains a comma, every added name appears exactly once, 0 duplicate additions
  case-insensitively, parser-visible unique names 1,247 → 1,960 (+713).
- `git diff` confirms append-only for `india_companies.txt` (+721 / −0 lines) and a
  same-format single-line rewrite for `ats_boards.json` (+127 entries, none removed:
  verified by set comparison in the expansion script's dedupe step).
- No crawler, build, or frontend script was run; nothing was committed or pushed.
  Changes are left uncommitted in the working tree for review.
