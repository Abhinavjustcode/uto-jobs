#!/usr/bin/env bash
# Puts only the public website into dist/ (used by Cloudflare Pages: build command "bash build_site.sh", output "dist").
set -euo pipefail
rm -rf dist && mkdir dist
shopt -s nullglob
for f in *.html *.css *.js *.svg *.png *.ico *.webmanifest manifest.json companies.json robots.txt sitemap.xml sitemap-*.xml llms.txt indexnow_key.txt [0-9a-f]*.txt; do cp "$f" dist/; done
cp -r jobs dist/
# Fallback copy of the data; the page itself reads the newest data straight from GitHub.
for f in jobs.json ai_jobs.json pipeline_health.json; do
  curl -fsSL -m 60 "https://raw.githubusercontent.com/Abhinavjustcode/uto-jobs/data/$f" -o "dist/$f" || cp "$f" dist/
done
