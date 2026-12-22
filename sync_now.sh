#!/usr/bin/env bash
set -e
export GIT_EDITOR=true
export GIT_MERGE_AUTOEDIT=no

echo "1/4 Pulling latest remote jobs..."
git rebase --abort 2>/dev/null || true
git fetch origin
git reset --hard origin/main

echo "2/4 Running local Global & Wellfound scrapers..."
python3 global_dev_scraper.py || true
python3 wellfound_scraper.py || true
python3 finalize_jobs.py

echo "3/4 Committing & pushing safely..."
git add jobs.json global_dev_scraper.py wellfound_scraper.py finalize_jobs.py 2>/dev/null || true
if git diff --cached --quiet; then
  echo "No new job changes to push."
  exit 0
fi

git commit -m "chore(data): sync latest global & wellfound jobs [skip ci]"
if ! git push origin main; then
  echo "Remote updated mid-run, re-merging cleanly..."
  git fetch origin
  git reset --soft origin/main
  git checkout --theirs jobs.json
  python3 global_dev_scraper.py || true
  python3 wellfound_scraper.py || true
  python3 finalize_jobs.py
  git add jobs.json
  git commit -m "chore(data): re-merged latest jobs cleanly [skip ci]"
  git push origin main
fi

echo "4/4 Done! Live site updated without hitting Vercel build limits."
