import ssl, json, urllib.request

ctx = ssl._create_unverified_context()
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Accept": "application/json, text/html",
    "Content-Type": "application/json"
}

# Probe NCS public vacancy page / API
url = "https://ncs.gov.in"
req = urllib.request.Request(url, headers=HEADERS)
try:
    html = urllib.request.urlopen(req, timeout=15, context=ctx).read().decode("utf-8", errors="ignore")
    print(f"✅ Connected to NCS Portal ({len(html)} bytes received)")
    import re
    titles = re.findall(r'class="[^"]*job[^"]*"[^>]*>(.*?)<', html, re.I)
    print("Sample matches:", titles[:10])
except Exception as e:
    print("NCS connection note:", e)
