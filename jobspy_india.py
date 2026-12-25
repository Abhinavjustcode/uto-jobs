"""India Indeed collector (python-jobspy). Real posting dates, rolling window, many queries per run."""
import argparse, hashlib, json, random, re, time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROLES = ["software engineer", "developer", "data analyst", "fresher", "intern", "backend developer",
         "frontend developer", "full stack developer", "qa engineer", "devops engineer", "product manager",
         "business analyst", "technical support", "sales executive", "operations executive", "java developer",
         "python developer", "customer support", "digital marketing", "accountant", "hr recruiter",
         "graphic designer", "data scientist", "android developer"]
CITIES = ["Bengaluru", "Hyderabad", "Noida", "Lucknow", "Gurugram", "Delhi", "Mumbai", "Pune", "Chennai",
          "Kolkata", "Ahmedabad", "Jaipur", "Chandigarh", "Indore", "Kochi", "India"]

RX = lambda p: re.compile(p)  # noqa: E731
R_INTERN = RX(r"\b(intern|interns|internship|trainee|apprentice)\b")
R_ENTRY = RX(r"\b(fresher|freshers|junior|jr|entry[- ]level|graduate|associate)\b")
R_12 = RX(r"\b(1[- ]2 ?years?|2 years?|sde[- ]?(2|ii))\b")
R_STAFF = RX(r"\b(staff|principal|director|vp|head)\b")
R_SENIOR = RX(r"\b(senior|sr|lead|manager)\b")
R_DATA = RX(r"\b(ai|ml|machine learning|data|analyst|analytics)\b")
R_DESIGN = RX(r"\b(design|designer|ux|ui|product)\b")
R_SALES = RX(r"\b(sales|marketing|growth|bdm)\b")
R_OPS = RX(r"\b(hr|finance|operations|recruiter|accountant)\b")


def map_level(t):
    t = t.lower()
    for rx, v in ((R_INTERN, "intern"), (R_ENTRY, "entry"), (R_12, "1-2yrs"), (R_STAFF, "staff"), (R_SENIOR, "senior")):
        if rx.search(t):
            return v
    return "mid"


def map_cat(t):
    t = t.lower()
    for rx, v in ((R_DATA, "Data & AI"), (R_DESIGN, "Design"), (R_SALES, "Sales & Growth"), (R_OPS, "Ops & HR")):
        if rx.search(t):
            return v
    return "Engineering"


def parse_posted(v, now):
    """-> iso string or None. Never invents a date."""
    s = str(v).strip() if v is not None else ""
    if not s or s.lower() in ("nan", "nat", "none"):
        return None
    try:
        if hasattr(v, "hour"):
            d = v.to_pydatetime() if hasattr(v, "to_pydatetime") else v
            d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        else:
            x = v if isinstance(v, date) else date.fromisoformat(s[:10])
            d = datetime(x.year, x.month, x.day, tzinfo=timezone.utc)
    except Exception:
        return None
    return min(d, now).isoformat()


SKILLS = [(n, re.compile(rx, re.I)) for n, rx in (
    ("HTML", r"\bhtml5?\b"), ("CSS", r"\bcss3?\b"), ("JavaScript", r"\bjava ?script\b|\bjs\b"),
    ("React", r"\breact(\.?js)?\b(?! native)"), ("Spring Boot", r"\bspring ?boot\b"), ("Java", r"\bjava\b(?! ?script)"),
    ("DSA", r"\bdsa\b|data structures"), ("Python", r"\bpython\b"), ("NumPy", r"\bnumpy\b"), ("Pandas", r"\bpandas\b"),
    ("Excel", r"\b(ms|microsoft|advanced) excel\b|\bExcel\b(?! (in|at)\b)"), ("Google Sheets", r"google sheets?"),
    ("Tableau", r"\btableau\b"))]


def find_skills(text):
    return [n for n, rx in SKILLS if rx.search(text)]


UNPAID_RX = re.compile(r"\bunpaid (internship|position|role|opportunity)\b|\b(internship|position|role) is unpaid\b|\bstipend\s*[:\-]\s*(unpaid|nil|none)\b", re.I)


def pay_info(row, title):
    """Only what the listing itself says. Never a guess."""
    def num(v):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return None
        return round(x) if x == x and x > 0 else None
    out = {}
    lo, hi = num(row.get("min_amount")), num(row.get("max_amount"))
    period = str(row.get("interval") or "").lower()
    if (lo or hi) and period in ("yearly", "monthly", "weekly", "daily", "hourly"):
        cur = str(row.get("currency") or "")
        out["salary"] = {"min": lo or hi, "max": hi or lo, "period": period, "currency": "INR" if cur in ("", "nan", "None") else cur}
        out["pay"] = "paid"
    elif "unpaid" in title.lower() or UNPAID_RX.search(str(row.get("description") or "")):
        out["pay"] = "unpaid"
    return out


def row_to_job(row, loc, now):
    title = str(row.get("title") or "").strip()
    url = str(row.get("job_url_direct") or row.get("job_url") or "").strip()
    if not title or title == "nan" or not url or url == "nan":
        return None
    posted = parse_posted(row.get("date_posted"), now)
    if not posted:
        return None
    comp = str(row.get("company") or "").strip()
    if not comp or comp == "nan":
        comp = "Hiring Company"
    raw_loc = str(row.get("location") or f"{loc}, India").strip()
    if "india" not in raw_loc.lower():
        raw_loc += ", India"
    jid = hashlib.md5(f"{comp}::{title}::{raw_loc}".lower().encode()).hexdigest()[:16]
    skills = find_skills(f"{title} {row.get('description') or ''}")
    return {**pay_info(row, title), "skills": skills, "id": jid, "title": title, "company": comp, "location": raw_loc, "country": "India",
            "remote": bool(row.get("is_remote")) or "remote" in f"{title} {raw_loc}".lower(),
            "level": map_level(title), "category": map_cat(title), "source": "Indeed India",
            "sources": ["Indeed India"], "url": url, "posted": posted,
            "direct_ats": bool(row.get("job_url_direct")), "lang": "en", "tags": [loc, "India", "Indeed"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", type=int, default=24)
    ap.add_argument("--results", type=int, default=50)
    ap.add_argument("--hours", type=int, default=72, help="Indeed window and rolling retention")
    ap.add_argument("--out", default="jobs.json")
    a = ap.parse_args()
    from jobspy import scrape_jobs
    now = datetime.now(timezone.utc)
    p = Path("jobs.json")
    cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"jobs": []}
    if isinstance(cur, list):
        cur = {"jobs": cur}
    cutoff = now - timedelta(hours=a.hours)
    by_id, pruned = {}, 0
    for j in cur.get("jobs", []):
        if "news.google" in (j.get("url") or ""):
            continue
        if j.get("source") == "Indeed India":
            try:
                if datetime.fromisoformat(j["posted"].replace("Z", "+00:00")) < cutoff:
                    pruned += 1
                    continue
            except Exception:
                pruned += 1
                continue
        if not j.get("id"):
            j["id"] = hashlib.md5((j.get("url") or json.dumps(j, sort_keys=True)).encode()).hexdigest()[:16]
        by_id[j["id"]] = j
    pairs = [(random.choice(ROLES), c) for c in random.sample(CITIES, min(len(CITIES), a.pairs))]
    if a.pairs > len(CITIES):
        pairs += [(random.choice(ROLES), random.choice(CITIES)) for _ in range(a.pairs - len(CITIES))]
    added = skipped = errors = 0
    for term, loc in pairs:
        try:
            df = scrape_jobs(site_name=["indeed"], search_term=term, location=loc, results_wanted=a.results,
                             hours_old=a.hours, country_indeed="India", verbose=0)
            for _, row in df.iterrows():
                j = row_to_job(row, loc, now)
                if j is None:
                    skipped += 1
                elif j["id"] not in by_id:
                    by_id[j["id"]] = j
                    added += 1
        except Exception as e:
            errors += 1
            print(f"skip [{term} / {loc}]: {str(e)[:80]}")
        time.sleep(random.uniform(2, 4))
    jobs = sorted(by_id.values(), key=lambda x: x.get("posted", ""), reverse=True)
    cur.update({"generated_at": now.isoformat(), "total": len(jobs), "count": len(jobs), "jobs": jobs})
    cur["india_count"] = sum(1 for j in jobs if j.get("country") == "India")
    tmp = Path(a.out + ".tmp")
    tmp.write_text(json.dumps(cur, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    tmp.replace(a.out)
    print(f"INDEED INDIA: +{added} new | pruned {pruned} older than {a.hours}h | skipped {skipped} undated | "
          f"query errors {errors}/{len(pairs)} | India total {cur['india_count']} | total {len(jobs)}")


if __name__ == "__main__":
    main()
