#!/bin/bash
cd "$(dirname "$0")"

while true; do
  date
  python3 jobspy_india.py
  git add jobspy_india.py jobs.json
  git diff --staged --quiet || git commit -m "chore: live India jobs update"
  git pull --rebase --autostash origin main
  git push origin main
  sleep 150
done
