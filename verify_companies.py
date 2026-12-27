#!/usr/bin/env python3
"""Drops company links that are clearly dead (404, 410 or a domain that does not resolve)."""
import json, socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; UTOJobs/1.0; link check)"}


def alive(c):
    if not c["url"]:
        return True
    try:
        socket.getaddrinfo(urlparse(c["url"]).hostname, 443)
    except (OSError, UnicodeError, TypeError, ValueError):
        return False
    try:
        with requests.get(c["url"], headers=UA, timeout=10, stream=True) as r:
            return r.status_code not in (404, 410)
    except requests.RequestException:
        return True  # slow or bot-shy sites stay listed


path = Path("companies.json")
rows = json.loads(path.read_text())["companies"]
with ThreadPoolExecutor(32) as pool:
    ok = list(pool.map(alive, rows))
kept = [c for c, good in zip(rows, ok) if good]
assert len(kept) > len(rows) // 2, "too many links failed: the check itself is probably broken"
path.write_text(json.dumps({"companies": kept}, ensure_ascii=False, indent=0))
print(f"links: kept {len(kept)}, removed {len(rows) - len(kept)} dead")
