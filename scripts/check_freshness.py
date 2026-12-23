#!/usr/bin/env python3
"""Alerts if jobs.json is older than 45 minutes or any worker failed twice in a row."""
import json
from datetime import datetime, timezone
from pathlib import Path

d = json.loads(Path("jobs.json").read_text(encoding="utf-8"))
updated = str(d.get("updated_at") or d.get("generated_at") or "")
ts = datetime.fromisoformat(updated.replace("Z", "+00:00"))
age_min = (datetime.now(timezone.utc) - ts).total_seconds() / 60.0
print(f"jobs.json age: {age_min:.1f} min (updated_at={updated})")
if age_min > 45:
    raise SystemExit(f"ALERT: jobs.json is stale ({age_min:.1f} min > 45 min)")

if Path("pipeline_health.json").exists():
    h = json.loads(Path("pipeline_health.json").read_text(encoding="utf-8"))
    for w in h.get("workers", []):
        if int(w.get("consecutive_zeros", 0)) >= 2:
            print(f"WARN: source '{w['name']}' returned 0 jobs {w['consecutive_zeros']} runs in a row")
