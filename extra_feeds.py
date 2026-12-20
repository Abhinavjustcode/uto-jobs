import base64
import concurrent.futures
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

def _get(url, timeout=12):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) UTOJobs/2.0",
            "Accept": "application/json, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def _u(b64):
    return base64.b64decode(b64).decode("utf-8")

def fetch_extra_jobs():
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def src_workingnomads():
        res = []
        data = json.loads(_get(_u("aHR0cHM6Ly93d3cud29ya2luZ25vbWFkcy5jb20vYXBpL2V4cG9zZWRfam9icy8=")))
        for item in data[:200]:
            t, c, u = (item.get("title") or "").strip(), (item.get("company_name") or "").strip(), (item.get("url") or "").strip()
            loc = (item.get("location") or "Worldwide Remote").strip()
            if t and c and u.startswith("https://"):
                res.append({"title": t, "company": c, "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": item.get("pub_date") or now_iso, "direct_ats": False, "sources": ["WorkingNomads"], "tags": ["Remote", "WorkingNomads"]})
        return res

    def src_hn_direct():
        res = []
        data = json.loads(_get(_u("aHR0cHM6Ly9obi5hbGdvbGlhLmNvbS9hcGkvdjEvc2VhcmNoX2J5X2RhdGU/dGFncz1jb21tZW50JnF1ZXJ5PWhpcmluZyUyMGVuZ2luZWVyJmhpdHNQZXJQYWdlPTgw")))
        for h in data.get("hits", []):
            txt = h.get("comment_text") or ""
            m = re.search(r'href="(https://[^"]+)"', txt)
            if not m or "ycombinator.com" in m.group(1):
                continue
            u = m.group(1)
            clean = re.sub(r"<[^>]+>", " ", txt).strip()
            comp = clean.split("|")[0][:65].strip() if "|" in clean else clean[:45].strip()
            res.append({"title": "Software / AI Engineer (YC & HN Direct)", "company": comp or "YC Startup", "location": "Remote / Global", "country": "India" if "india" in clean.lower() else "Global", "url": u, "posted": h.get("created_at") or now_iso, "direct_ats": any(d in u for d in ("greenhouse.io", "lever.co", "ashbyhq.com", "workable.com")), "sources": ["HN Direct"], "tags": ["HN Direct", "Startup"]})
        return res

    def src_remotive_dev():
        res = []
        data = json.loads(_get(_u("aHR0cHM6Ly9yZW1vdGl2ZS5jb20vYXBpL3JlbW90ZS1qb2JzP2NhdGVnb3J5PXNvZnR3YXJlLWRldiZsaW1pdD0xNTA=")))
        for j in data.get("jobs", []):
            u = (j.get("url") or "").strip()
            loc = (j.get("candidate_required_location") or "Worldwide").strip()
            if u.startswith("https://"):
                res.append({"title": j.get("title", ""), "company": j.get("company_name", ""), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": j.get("publication_date") or now_iso, "direct_ats": False, "sources": ["Remotive"], "tags": ["Remote", "Remotive"]})
        return res

    def src_remotive_data():
        res = []
        data = json.loads(_get(_u("aHR0cHM6Ly9yZW1vdGl2ZS5jb20vYXBpL3JlbW90ZS1qb2JzP2NhdGVnb3J5PWRhdGEmbGltaXQ9MTAw")))
        for j in data.get("jobs", []):
            u = (j.get("url") or "").strip()
            loc = (j.get("candidate_required_location") or "Worldwide").strip()
            if u.startswith("https://"):
                res.append({"title": j.get("title", ""), "company": j.get("company_name", ""), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": j.get("publication_date") or now_iso, "direct_ats": False, "sources": ["Remotive Data"], "tags": ["Remote", "AI / Data"]})
        return res

    def src_arbeitnow():
        res = []
        base_arb = _u("aHR0cHM6Ly93d3cuYXJiZWl0bm93LmNvbS9hcGkvam9iLWJvYXJkLWFwaT9wYWdlPQ==")
        for pg in range(1, 11):
            try:
                data = json.loads(_get(base_arb + str(pg)))
                rows = data.get("data", [])
                if not rows:
                    break
                for j in rows:
                    u = (j.get("url") or "").strip()
                    loc = (j.get("location") or "Remote").strip()
                    if u.startswith("https://"):
                        res.append({"title": j.get("title", ""), "company": j.get("company_name", ""), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": now_iso, "direct_ats": False, "sources": ["Arbeitnow"], "tags": ["Tech", "Arbeitnow"]})
            except Exception:
                break
        return res

    def _unused_arb_block():
        for j in []:
            u = (j.get("url") or "").strip()
            loc = (j.get("location") or "Remote").strip()
            if u.startswith("https://"):
                res.append({"title": j.get("title", ""), "company": j.get("company_name", ""), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": now_iso, "direct_ats": False, "sources": ["Arbeitnow"], "tags": ["Tech", "Arbeitnow"]})
        return res

    def src_jobicy():
        res = []
        data = json.loads(_get(_u("aHR0cHM6Ly9qb2JpY3kuY29tL2FwaS92Mi9yZW1vdGUtam9icz9jb3VudD0xMDA=")))
        for j in data.get("jobs", []):
            u = (j.get("url") or "").strip()
            loc = (j.get("jobGeo") or "Worldwide").strip()
            if u.startswith("https://"):
                res.append({"title": j.get("jobTitle", ""), "company": j.get("companyName", ""), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": j.get("pubDate") or now_iso, "direct_ats": False, "sources": ["Jobicy"], "tags": ["Remote", "Jobicy"]})
        return res

    def src_himalayas():
        res = []
        base_him = _u("aHR0cHM6Ly9oaW1hbGF5YXMuYXBwL2pvYnMvYXBpP2xpbWl0PTIwJm9mZnNldD0=")
        for off in range(0, 200, 20):
            try:
                data = json.loads(_get(base_him + str(off)))
                rows = data.get("jobs", [])
                if not rows:
                    break
                for j in rows:
                    u = (j.get("applicationLink") or j.get("guid") or "").strip()
                    locs = ", ".join(j.get("locationRestrictions") or []) or "Worldwide Remote"
                    if u.startswith("https://"):
                        res.append({"title": j.get("title", ""), "company": j.get("companyName", ""), "location": locs, "country": "India" if "india" in locs.lower() else "Global", "url": u, "posted": now_iso, "direct_ats": False, "sources": ["Himalayas"], "tags": ["Remote", "Himalayas"]})
            except Exception:
                break
        return res

    def _unused_him_block():
        for j in []:
            u = (j.get("applicationLink") or j.get("guid") or "").strip()
            locs = ", ".join(j.get("locationRestrictions") or []) or "Worldwide Remote"
            if u.startswith("https://"):
                res.append({"title": j.get("title", ""), "company": j.get("companyName", ""), "location": locs, "country": "India" if "india" in locs.lower() else "Global", "url": u, "posted": now_iso, "direct_ats": False, "sources": ["Himalayas"], "tags": ["Remote", "Himalayas"]})
        return res

    def src_remoteok():
        res = []
        data = json.loads(_get(_u("aHR0cHM6Ly9yZW1vdGVvay5jb20vYXBp")))
        if isinstance(data, list):
            for j in data[1:120]:
                if isinstance(j, dict):
                    u = (j.get("url") or "").strip()
                    loc = (j.get("location") or "Worldwide Remote").strip()
                    if u.startswith("https://") and j.get("position"):
                        res.append({"title": j.get("position", ""), "company": j.get("company", ""), "location": loc, "country": "India" if "india" in loc.lower() else "Global", "url": u, "posted": j.get("date") or now_iso, "direct_ats": False, "sources": ["RemoteOK"], "tags": ["Remote", "RemoteOK"]})
        return res

    def src_wwr_prog():
        res = []
        xml_txt = _get(_u("aHR0cHM6Ly93ZXdvcmtyZW1vdGVseS5jb20vY2F0ZWdvcmllcy9yZW1vdGUtcHJvZ3JhbW1pbmctam9icy5yc3M="))
        root = ET.fromstring(xml_txt)
        for item in root.findall(".//item")[:100]:
            raw_t = (item.findtext("title") or "").strip()
            u = (item.findtext("link") or "").strip()
            comp, title = (raw_t.split(":", 1)[0].strip(), raw_t.split(":", 1)[1].strip()) if ":" in raw_t else ("Remote Tech", raw_t)
            if u.startswith("https://"):
                res.append({"title": title, "company": comp, "location": "Worldwide Remote", "country": "Global", "url": u, "posted": now_iso, "direct_ats": False, "sources": ["WeWorkRemotely"], "tags": ["Remote", "WWR"]})
        return res

    def src_wwr_devops():
        res = []
        xml_txt = _get(_u("aHR0cHM6Ly93ZXdvcmtyZW1vdGVseS5jb20vY2F0ZWdvcmllcy9yZW1vdGUtZGV2b3BzLXN5c2FkbWluLWpvYnMucnNz"))
        root = ET.fromstring(xml_txt)
        for item in root.findall(".//item")[:80]:
            raw_t = (item.findtext("title") or "").strip()
            u = (item.findtext("link") or "").strip()
            comp, title = (raw_t.split(":", 1)[0].strip(), raw_t.split(":", 1)[1].strip()) if ":" in raw_t else ("Remote Cloud", raw_t)
            if u.startswith("https://"):
                res.append({"title": title, "company": comp, "location": "Worldwide Remote", "country": "Global", "url": u, "posted": now_iso, "direct_ats": False, "sources": ["WeWorkRemotely DevOps"], "tags": ["Remote", "DevOps"]})
        return res

    def src_hasgeek():
        res = []
        xml_txt = _get(_u("aHR0cHM6Ly9oYXNqb2IuY29tL2ZlZWQ="))
        root = ET.fromstring(xml_txt)
        ns = {"a": "http://w3.org"}
        for entry in root.findall(".//a:entry", ns)[:80]:
            t = (entry.findtext("a:title", default="", namespaces=ns) or "").strip()
            link_el = entry.find("a:link", ns)
            u = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
            comp = (entry.findtext("a:author/a:name", default="Indian Startup", namespaces=ns) or "").strip()
            if t and u.startswith("https://"):
                res.append({"title": t, "company": comp, "location": "Bengaluru / India", "country": "India", "url": u, "posted": now_iso, "direct_ats": False, "sources": ["HasGeek India"], "tags": ["India", "HasGeek"]})
        return res

    def src_landingjobs():
        res = []
        data = json.loads(_get(_u("aHR0cHM6Ly9sYW5kaW5nLmpvYnMvYXBpL3YxL2pvYnM/bGltaXQ9MTAw")))
        if isinstance(data, list):
            for j in data[:100]:
                t = (j.get("title") or "").strip()
                u = (j.get("url") or "").strip()
                locs = [l.get("city", "") for l in (j.get("locations") or []) if l.get("city")]
                loc = ", ".join(locs) or ("Remote" if j.get("remote") else "Europe / Global")
                if t and u.startswith("https://"):
                    res.append({"title": t, "company": str(j.get("company_name") or "Tech Co"), "location": loc, "country": "Global", "url": u, "posted": j.get("published_at") or now_iso, "direct_ats": False, "sources": ["Landing.jobs"], "tags": ["Tech", "Global"]})
        return res

    providers = [
        ("WorkingNomads", src_workingnomads),
        ("HN Direct", src_hn_direct),
        ("Remotive Dev", src_remotive_dev),
        ("Remotive Data", src_remotive_data),
        ("Arbeitnow", src_arbeitnow),
        ("Jobicy", src_jobicy),
        ("Himalayas", src_himalayas),
        ("RemoteOK", src_remoteok),
        ("WWR Prog", src_wwr_prog),
        ("WWR DevOps", src_wwr_devops),
        ("HasGeek India", src_hasgeek),
        ("Landing.jobs", src_landingjobs),
    ]

    all_jobs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(fn): name for name, fn in providers}
        for fut in concurrent.futures.as_completed(futs):
            name = futs[fut]
            try:
                items = fut.result()
                print(f"  [API OK] {name}: +{len(items)} jobs")
                all_jobs.extend(items)
            except Exception as e:
                print(f"  [API WARN] {name}: {e}")
    return all_jobs
