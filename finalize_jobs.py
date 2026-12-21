"""finalize_jobs.py - last step before commit. Makes every job usable by the site.
The site silently drops jobs without `id`, and its level filter only knows
intern / entry / 1-2yrs / mid / senior. Idempotent, safe to run repeatedly."""
import hashlib, json, re
from pathlib import Path
from jobspy_india import map_cat, map_level

p = Path("jobs.json")
d = json.loads(p.read_text(encoding="utf-8"))
jobs = d["jobs"] if isinstance(d, dict) else d
out, seen, fixed = [], set(), 0
for j in jobs:
    title, url = (j.get("title") or "").strip(), (j.get("url") or "").strip()
    if not title or not url.lower().startswith("http") or not j.get("posted"):
        continue
    if not j.get("id"):
        j["id"] = hashlib.md5(re.sub(r"[?#].*$", "", url).lower().encode()).hexdigest()[:16]
        fixed += 1
    if j["id"] in seen:
        continue
    seen.add(j["id"])
    j["source"] = j.get("source") or (j.get("sources") or ["Direct"])[0]
    j["sources"] = j.get("sources") or [j["source"]]
    j["level"] = map_level(title)
    j["category"] = j.get("category") if j.get("category") in ("Engineering", "Data & AI", "Design", "Sales & Growth", "Ops & HR") else map_cat(title)
    j["remote"] = bool(j.get("remote")) or "remote" in f"{title} {j.get('location') or ''} {' '.join(j.get('tags') or [])}".lower()
    out.append(j)
if isinstance(d, dict):
    d.update({"jobs": out, "total": len(out), "count": len(out), "india_count": sum(1 for x in out if x.get("country") == "India")})
else:
    d = {"jobs": out, "total": len(out)}
p.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
print(f"FINALIZE: {len(out)} jobs ok | ids added {fixed} | dropped {len(jobs) - len(out)}")
