# UTO Jobs — Real-Time Global & India Startup Job Aggregator

A fast, zero-framework job aggregator that crawls company ATS boards (Greenhouse, Lever, Ashby, SmartRecruiters, Workable), Indian startup directories, and developer job feeds every few minutes and serves them through a live-updating web UI.

## Features
- **Real-Time Auto-Polling UI (`index.html`)**: Single-page dark UI that polls `jobs.json` automatically, supports instant keyword/natural-language search, level/country/work-mode filters, saved bookmarks, and optional local Ollama LLM query parsing.
- **India Hubs & Startup Booster**: One-click city and ecosystem filters (**Bengaluru**, **Hyderabad**, **Noida / Delhi NCR**, **Mumbai / Pune**, **Uttar Pradesh**, **AI / ML India**) plus direct launchers for Hirist, Michael Page India, Wellfound, and live X/Twitter hiring posts.
- **Automated ATS & Startup Discovery (`sync_jobs.py` + `india_sources.py`)**:
  - Probes Greenhouse, Lever, Ashby, SmartRecruiters, and Workable boards across global and Indian companies (`india_companies.txt` + NSE-listed companies).
  - Extracts newly funded Indian startups from startup directories (`TopStartups.io`, `LeadMagic`, `WorldStartupMap`) and pulls live Indian tech roles from HasGeek (`HasJob`).
  - Optional licensed aggregator hooks for **Adzuna**, **Jooble**, and **JSearch** via environment variables.

## Project Structure
- `index.html` — Live frontend UI & India Hub Booster
- `sync_jobs.py` — Main async multi-source job crawler
- `india_sources.py` — India startup discovery, HasGeek & API integrations
- `india_companies.txt` — Curated list of Indian & global-India tech companies
- `requirements.txt` — Python dependencies

## Quick Start

1. **Install Dependencies**: `pip install -r requirements.txt`
2. **Sync Fresh Jobs**: `python3 sync_jobs.py --region all`
3. **Auto-Refresh Loop (Every 5 Minutes)**: `while true; do python3 sync_jobs.py --region all; sleep 300; done`
4. **Start the Local Web Server**: `python3 -m http.server 8000` and open `http://localhost:8000`

## Optional: Broad Indian Job Board APIs
Set any of these environment variables before running `sync_jobs.py` to pull listings from Naukri, Indeed, and LinkedIn India:
- `ADZUNA_APP_ID` & `ADZUNA_APP_KEY`
- `JOOBLE_KEY`
- `RAPIDAPI_KEY`

<!-- LIVE_STATS_START -->
## 📊 Live Hiring Pulse (Updated `2026-12-19 UTC`)
- **Total Verified Fresh Roles:** `1269`
- **Active Hiring Companies:** `419`

| Hub / Region | Live Open Roles |
| :--- | :---: |
| Bengaluru | **30** |
| Hyderabad | **0** |
| Noida | **0** |
| Delhi | **0** |
| Mumbai | **0** |
| Pune | **0** |
| Uttar Pradesh | **0** |
| Remote | **329** |
| India | **40** |

**Top Hiring Companies Right Now:** Gitlab (198), Fivetran (95), Dropbox India (45), MY Humancapital (39), Anthropic (29), Airbnb (19), Databricks (18), Roadsurfer (14), The Exploration Company (12), Elastic (12)
<!-- LIVE_STATS_END -->
