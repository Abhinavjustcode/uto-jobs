import base64, json, os, re, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone

def _u(b64):
    return base64.b64decode(b64).decode("utf-8")

def fetch_x_hiring():
    out = []
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    token = os.environ.get("X_BEARER_TOKEN", "").strip()

    # Mode 1: Official X API v2 (when X_BEARER_TOKEN is set)
    if token:
        q = urllib.parse.quote('("we are hiring" OR "hiring") (engineer OR developer OR intern OR AI) (India OR Bengaluru OR Noida OR remote) has:links -is:retweet')
        url = _u("aHR0cHM6Ly9hcGkueC5jb20vMi90d2VldHMvc2VhcmNoL3JlY2VudD9xdWVyeT0=") + q + "&max_results=50&tweet.fields=created_at,entities,author_id"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "UTOJobs/1.0"})
        try:
            data = json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore"))
            for tw in data.get("data", []):
                urls = [u.get("expanded_url", "") for u in (tw.get("entities") or {}).get("urls", []) if u.get("expanded_url", "").startswith("https://") and "x.com" not in u.get("expanded_url", "") and "twitter.com" not in u.get("expanded_url", "")]
                if not urls:
                    continue
                txt = re.sub(r"\s+", " ", tw.get("text", "")).strip()
                out.append({
                    "title": txt[:75] + ("..." if len(txt) > 75 else ""),
                    "company": "X / Founder Hiring",
                    "location": "India / Remote" if "india" in txt.lower() else "Remote / Global",
                    "country": "India" if "india" in txt.lower() else "Global",
                    "url": urls[0],
                    "posted": tw.get("created_at") or now_iso,
                    "direct_ats": any(d in urls[0] for d in ("greenhouse.io", "lever.co", "ashbyhq.com", "workable.com")),
                    "sources": ["X Hiring"],
                    "tags": ["X Hiring", "Founder Post"],
                })
        except Exception as e:
            print("X API warning:", e)
        return out

    # Mode 2: Zero-key public RSS fallback for recent X hiring posts
    try:
        rss_url = _u("aHR0cHM6Ly9uZXdzLmdvb2dsZS5jb20vcnNzL3NlYXJjaD9xPXNpdGUlM0F4LmNvbSt3ZSt0aGV5K2hpcmluZytlbmdpbmVlcitJbmRpYStvcityZW1vdGUmd2hlbiUzQTFkJmhsPWVuLUlOJmdsPUlOJmNlaWQ9SU4lM0Flbg==")
        req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
        xml_txt = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore")
        root = ET.fromstring(xml_txt)
        for item in root.findall(".//item")[:40]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if title and link.startswith("https://"):
                out.append({
                    "title": title[:85],
                    "company": "X / Twitter Hiring",
                    "location": "India / Remote" if "india" in title.lower() else "Global / Remote",
                    "country": "India" if "india" in title.lower() else "Global",
                    "url": link,
                    "posted": now_iso,
                    "direct_ats": False,
                    "sources": ["X Hiring"],
                    "tags": ["X Hiring", "Social"],
                })
    except Exception as e:
        print("X RSS fallback warning:", e)
    return out

if __name__ == "__main__":
    res = fetch_x_hiring()
    print("X Hiring posts extracted:", len(res))
