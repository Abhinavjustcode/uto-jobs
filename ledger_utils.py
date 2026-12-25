#!/usr/bin/env python3
"""Single source of truth for URL normalization and immutable first_seen timestamps."""
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

LEDGER_FILE = Path("discovered_ledger.json")
STRIP_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "ref", "source", "gh_src", "lever-source"}

def normalize_url(url: str) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
        scheme = (parts.scheme or "https").lower()
        netloc = parts.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        path = re.sub(r"/+$", "", parts.path or "")
        q = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False) if k.lower() not in STRIP_PARAMS]
        q.sort()
        return urlunsplit((scheme, netloc, path, urlencode(q), ""))
    except Exception:
        return re.sub(r"[?#].*$", "", raw).rstrip("/").lower()

def load_ledger(path: Path = LEDGER_FILE) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}
        clean = {}
        for k, v in data.items():
            if not isinstance(v, str) or not v:
                continue
            nk = normalize_url(k) if str(k).startswith("http") else str(k)
            if nk and (nk not in clean or v < clean[nk]):
                clean[nk] = v
        return clean
    except Exception:
        return {}

def save_ledger_atomic(ledger: dict, path: Path = LEDGER_FILE) -> None:
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(ledger, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)

def rebuild_first_seen_from_git(max_commits: int = 120) -> dict:
    """Reconstruct earliest known timestamp per normalized URL from git history of jobs.json."""
    ledger = load_ledger()
    try:
        res = subprocess.run(
            ["git", "log", f"-n{max_commits}", "--format=%H %cI", "--", "jobs.json"],
            capture_output=True, text=True, check=False
        )
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        for ln in reversed(lines):  # oldest to newest
            sha, commit_iso = ln.split(" ", 1)
            blob = subprocess.run(["git", "show", f"{sha}:jobs.json"], capture_output=True, text=True, check=False)
            if blob.returncode != 0 or not blob.stdout:
                continue
            try:
                raw = json.loads(blob.stdout)
                items = raw.get("jobs", raw) if isinstance(raw, dict) else raw
                for j in items:
                    if not isinstance(j, dict):
                        continue
                    nu = normalize_url(j.get("url") or "")
                    if not nu:
                        continue
                    cand = str(j.get("first_seen") or j.get("posted") or commit_iso)
                    if nu not in ledger or cand < ledger[nu]:
                        ledger[nu] = cand
            except Exception:
                continue
    except Exception:
        pass
    return ledger

if __name__ == "__main__":
    rebuilt = rebuild_first_seen_from_git(120)
    save_ledger_atomic(rebuilt)
    print(f"LEDGER REBUILT: {len(rebuilt)} unique normalized URLs preserved")


def is_recent(job: dict, hours: int) -> bool:
    """True if the job was posted (or, with no publish date, first seen) within `hours`."""
    from datetime import datetime, timedelta, timezone
    for key in ("posted", "first_seen"):
        raw = str(job.get(key) or "").strip()
        if not raw:
            continue
        try:
            when = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        # Some sites give only the day (stored as midnight). Count such a job from the end of that day.
        if "T00:00:00" in raw:
            when += timedelta(hours=24)
        return datetime.now(timezone.utc) - when <= timedelta(hours=hours)
    return False
