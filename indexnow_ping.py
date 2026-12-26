#!/usr/bin/env python3
"""Ping IndexNow (Bing/Yandex/etc.) with URLs from child sitemaps.
Key lives in indexnow_key.txt and is hosted at /<key>.txt (build_site.sh
copies it). Safe to run repeatedly; failures never break CI (exit 0 with
--soft). Google does not use IndexNow — Google finds pages via sitemap +
robots.txt; Search Console verification is a one-time manual step."""
import json, os, re, sys, urllib.request
from pathlib import Path

SITE = os.environ.get("UTO_SITE_URL", "https://uto-jobs.pages.dev").rstrip("/")
host = re.sub(r"^https?://", "", SITE)
key_file = Path("indexnow_key.txt")
if not key_file.exists():
    print("IndexNow: no key file, skipping"); sys.exit(0)
key = key_file.read_text().strip()
urls = []
for name in ["sitemap-pages.xml", "sitemap-jobs-1.xml"]:
    p = Path(name)
    if p.exists():
        urls += re.findall(r"<loc>([^<]+)</loc>", p.read_text(encoding="utf-8"))
urls = urls[:10000]
if not urls:
    print("IndexNow: no URLs, skipping"); sys.exit(0)
payload = json.dumps({"host": host, "key": key,
                      "keyLocation": f"{SITE}/{key}.txt", "urlList": urls}).encode()
req = urllib.request.Request("https://api.indexnow.org/indexnow", data=payload,
                             headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=20) as r:
        print(f"IndexNow: submitted {len(urls)} URLs, HTTP {r.status}")
except Exception as e:
    print(f"IndexNow: ping failed ({e}) — will retry next run")
    if "--soft" not in sys.argv:
        sys.exit(1)
