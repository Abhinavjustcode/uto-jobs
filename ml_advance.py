#!/usr/bin/env python3
"""UTO ML advance — dusri parat, crawl_brain ke upar.

Stdlib only, seconds mein chalta hai, GitHub Actions free tier ke liye.
Chaar model, sab asal data se seekhte hain, state ml_state.json mein:

1. Skill-graph matching: jobs ke title/tags se skill co-occurrence graph
   banta hai (python ke saath django/flask kitni baar aata hai). User ke
   skills se job ka match score sirf exact shabd par nahi, graph par
   phailkar (1-hop propagation) nikalta hai — "sirf SQL aata hai" wale ko
   data-analyst jobs bhi upar milti hain. Meri Feed ke liye.

2. Stipend/salary prediction: ridge regression log(monthly INR) par.
   Features: intern/junior/mid/senior, category, city tier, remote,
   company tier, skill count. Jab asal stated salary dikhti hai model
   online seekhta hai; shuruaat seeded priors se. Output hamesha
   andaaza label ke saath — company ka bola hua kabhi nahi banaya jata,
   schema mein kabhi nahi jata.

3. Ghost-job score: band/purani/fake job ki sambhavna — umar, wahi job
   kitni baar repost hui (simhash cluster size), source bharosa,
   location/title adhoora, apply URL ka pattern. Zyada score wali job
   feed mein neeche dhakelti hai, delete nahi hoti (galat delete se
   asal job miss hogi).

4. Hiring-season prediction: har company ke first_seen mahino ka
   histogram + global internship season (Jan-Mar peak). Agle 30 din
   mein internship khulne ki sambhavna — crawl priority aur
   "jald khul sakti hai" signal ke liye. Pattern kam ho to model
   khud kam confidence deta hai, jhootha vaada nahi.
"""
import json
import math
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

STATE_PATH = Path("ml_state.json")
_TOKEN = re.compile(r"[a-z0-9+#.]+")

SKILLS = {
    "python", "java", "javascript", "typescript", "react", "angular", "vue",
    "node", "sql", "mysql", "postgres", "mongodb", "django", "flask",
    "spring", "aws", "azure", "gcp", "docker", "kubernetes", "git",
    "html", "css", "c++", "c#", "golang", "rust", "php", "laravel",
    "android", "kotlin", "swift", "flutter", "react native", "excel",
    "tableau", "power bi", "pandas", "numpy", "tensorflow", "pytorch",
    "machine learning", "data analysis", "seo", "marketing", "figma",
    "ui", "ux", "sales", "hr", "recruitment", "finance", "accounting",
    "communication", "content", "writing", "testing", "selenium",
    "devops", "linux", "rest", "api", "graphql", "redis", "kafka",
    "spark", "hadoop", "etl", "statistics", "r", "matlab", "solidity",
}
# Haath se diye sambandh — graph seekhne se pehle bhi kaam karein.
_SKILL_SEED_EDGES = [
    ("sql", "data analysis", .8), ("sql", "excel", .6), ("sql", "python", .5),
    ("python", "django", .7), ("python", "flask", .7), ("python", "pandas", .8),
    ("javascript", "react", .8), ("javascript", "node", .7),
    ("react", "html", .6), ("react", "css", .6), ("java", "spring", .8),
    ("excel", "data analysis", .7), ("tableau", "data analysis", .7),
    ("machine learning", "python", .8), ("aws", "docker", .6),
    ("docker", "kubernetes", .7), ("figma", "ui", .8), ("ui", "ux", .8),
]
_TIER1_CITY = ("bengaluru", "bangalore", "mumbai", "delhi", "gurugram",
               "gurgaon", "hyderabad", "pune", "noida")
_TIER2_CITY = ("chennai", "kolkata", "ahmedabad", "jaipur", "kochi",
               "lucknow", "indore", "coimbatore", "chandigarh")
_BIG_CO = ("google", "microsoft", "amazon", "meta", "apple", "netflix",
           "flipkart", "swiggy", "zomato", "razorpay", "cred", "phonepe",
           "paytm", "tcs", "infosys", "wipro", "hcl", "accenture",
           "adobe", "salesforce", "oracle", "sap", "uber", "airbnb")


def tokens(text):
    return _TOKEN.findall((text or "").lower())


def extract_skills(job):
    hay = " ".join([job.get("title", ""), " ".join(job.get("tags") or []),
                    " ".join(job.get("skills") or [])]).lower()
    return {s for s in SKILLS
            if re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", hay)}


def _level(job):
    t = (job.get("title") or "").lower()
    lv = (job.get("level") or "").lower()
    if "intern" in t or "trainee" in t or "apprentice" in t or lv == "intern":
        return "intern"
    if any(w in t for w in ("senior", "staff", "principal", "lead", "manager", "director")):
        return "senior"
    if any(w in t for w in ("junior", "fresher", "entry", "associate", "graduate")):
        return "junior"
    return "mid"


class Advance:
    """State: skill graph counts, salary ridge weights, company mahina
    histogram, repost clusters. Sab online update, file chhoti rehti hai."""

    # Salary features ka order tay hai; weights log(monthly INR) mein.
    _FEATS = ("bias", "intern", "junior", "senior", "tier1", "tier2",
              "remote", "bigco", "data", "eng", "skills")
    # Seed: intern ~15k/mo, junior ~35k, mid ~70k, senior ~150k (India).
    _SEED_W = {"bias": math.log(55000), "intern": -1.35, "junior": -0.55,
               "senior": 0.55, "tier1": 0.18, "tier2": 0.04, "remote": 0.08,
               "bigco": 0.3, "data": 0.1, "eng": 0.1, "skills": 0.02}

    def __init__(self, path=STATE_PATH):
        self.path = Path(path)
        self.state = {"skill_co": {}, "skill_n": {}, "salary_w": {},
                      "salary_n": 0, "company_months": {}, "runs": 0}
        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text())
                if isinstance(saved, dict):
                    self.state.update(saved)
            except Exception:
                pass
        for k, v in self._SEED_W.items():
            self.state["salary_w"].setdefault(k, v)

    # ---------------------------------------------- 1. skill matching
    def learn_skills(self, jobs):
        co, n = self.state["skill_co"], self.state["skill_n"]
        for j in jobs:
            sk = sorted(extract_skills(j))
            for s in sk:
                n[s] = n.get(s, 0) + 1
            for i, a in enumerate(sk):
                row = co.setdefault(a, {})
                for b in sk[i + 1:]:
                    row[b] = row.get(b, 0) + 1
                    brow = co.setdefault(b, {})
                    brow[a] = brow.get(a, 0) + 1

    def _skill_neighbours(self, skill):
        """PMI-jaisa sambandh 0..1, seed edges ke saath mila hua."""
        out = {}
        n = self.state["skill_n"]
        total = max(1, sum(n.values()))
        for other, c in self.state["skill_co"].get(skill, {}).items():
            pmi = math.log((c * total) / max(1, n.get(skill, 1) * n.get(other, 1)))
            out[other] = max(0.0, min(1.0, pmi / 3.0)) if c >= 3 else 0.0
        for a, b, w in _SKILL_SEED_EDGES:
            if a == skill:
                out[b] = max(out.get(b, 0), w)
            elif b == skill:
                out[a] = max(out.get(a, 0), w)
        return {k: v for k, v in out.items() if v > 0.05}

    def match_score(self, user_skills, job):
        """0..100. Exact skill = poora number, graph padosi = aadha.
        Saath mein wajah (matched/missing) taaki UI dikha sake."""
        user = {s.lower().strip() for s in user_skills if s.strip()}
        job_sk = extract_skills(job)
        if not job_sk:
            return {"score": 0, "matched": [], "near": [], "missing": []}
        spread = {}
        for s in user:
            spread[s] = 1.0
            for nb, w in self._skill_neighbours(s).items():
                spread[nb] = max(spread.get(nb, 0), 0.55 * w)
        matched = sorted(job_sk & user)
        near = sorted(s for s in job_sk if s not in user and spread.get(s, 0) > 0.2)
        missing = sorted(job_sk - user - set(near))
        got = sum(spread.get(s, 0) for s in job_sk)
        score = round(100 * got / len(job_sk))
        return {"score": score, "matched": matched, "near": near,
                "missing": missing}

    # ------------------------------------------- 2. stipend prediction
    def _salary_features(self, job):
        loc = (job.get("location") or "").lower()
        title = (job.get("title") or "").lower()
        co = (job.get("company") or "").lower()
        lv = _level(job)
        return {
            "bias": 1.0, "intern": lv == "intern", "junior": lv == "junior",
            "senior": lv == "senior",
            "tier1": any(c in loc for c in _TIER1_CITY),
            "tier2": any(c in loc for c in _TIER2_CITY),
            "remote": "remote" in loc or bool(job.get("remote")),
            "bigco": any(c in co for c in _BIG_CO),
            "data": any(w in title for w in ("data", "analyst", "analytics")),
            "eng": any(w in title for w in ("engineer", "developer", "software")),
            "skills": min(len(extract_skills(job)), 6),
        }

    @staticmethod
    def parse_stated_salary(job):
        """Asal stated salary monthly INR mein, warna None. Andaaza
        kabhi yahan se nahi aata — sirf company ka bola hua."""
        raw = job.get("salary") or job.get("stipend") or ""
        if isinstance(raw, (int, float)) and raw > 0:
            return float(raw) if raw < 300000 else float(raw) / 12
        s = str(raw).lower().replace(",", "")
        m = re.search(r"₹?\s*(\d+(?:\.\d+)?)\s*(k|lpa|lakh|lac)?", s)
        if not m or float(m.group(1)) <= 0:
            return None
        val, unit = float(m.group(1)), m.group(2)
        if unit == "k":
            val *= 1000
        elif unit in ("lpa", "lakh", "lac"):
            val = val * 100000 / 12
        elif val > 300000:            # saal ka lagta hai
            val /= 12
        return val if 1000 <= val <= 1000000 else None

    def learn_salary(self, jobs, lr=0.02):
        """Online ridge-ish update sirf asal stated salary par."""
        w = self.state["salary_w"]
        learnt = 0
        for j in jobs:
            y = self.parse_stated_salary(j)
            if not y:
                continue
            f = self._salary_features(j)
            pred = sum(w[k] * float(f[k]) for k in self._FEATS)
            err = math.log(y) - pred
            for k in self._FEATS:
                if f[k]:
                    reg = 0.001 * (w[k] - self._SEED_W[k])   # seed ki taraf kheench
                    w[k] += lr * (err * float(f[k]) - reg)
            learnt += 1
        self.state["salary_n"] += learnt
        return learnt

    def predict_stipend(self, job):
        """Andaaza range, saaf label ke saath. Confidence asal data
        ki matra par — data kam to range chaudi, daava chhota."""
        stated = self.parse_stated_salary(job)
        if stated:
            return {"monthly_inr": round(stated), "approx": False,
                    "label": f"₹{round(stated):,}/month"}
        f = self._salary_features(job)
        w = self.state["salary_w"]
        mid = math.exp(sum(w[k] * float(f[k]) for k in self._FEATS))
        spread = 0.35 if self.state["salary_n"] < 200 else 0.25
        lo, hi = mid * (1 - spread), mid * (1 + spread)
        return {"monthly_inr": round(mid), "lo": round(lo), "hi": round(hi),
                "approx": True,
                "label": f"≈ ₹{round(lo/1000)}–{round(hi/1000)}k/month (andaaza)"}

    # ------------------------------------------------ 3. ghost score
    def ghost_scores(self, jobs, now=None):
        """Har job ko 0..1 ghost sambhavna. Repost cluster simhash se
        (crawl_brain wala tareeka, yahan halka roop)."""
        now = now or time.time()
        clusters = Counter()
        keys = []
        for j in jobs:
            key = " ".join(sorted(set(tokens(j.get("title", ""))))) + "|" + \
                  (j.get("company") or "").lower().strip()
            keys.append(key)
            clusters[key] += 1
        out = []
        for j, key in zip(jobs, keys):
            score, reasons = 0.0, []
            posted = j.get("posted") or j.get("first_seen") or ""
            try:
                age_d = (now - time.mktime(time.strptime(
                    posted[:19], "%Y-%m-%dT%H:%M:%S"))) / 86400
            except Exception:
                age_d = 999
            if age_d > 30:
                score += 0.35; reasons.append("30 din se purani")
            elif age_d > 14:
                score += 0.18; reasons.append("2 hafte se purani")
            if clusters[key] >= 5:
                score += 0.3; reasons.append(f"{clusters[key]} baar repost")
            elif clusters[key] >= 3:
                score += 0.15; reasons.append(f"{clusters[key]} baar repost")
            if not (j.get("location") or "").strip():
                score += 0.1; reasons.append("location nahi")
            if len(tokens(j.get("title", ""))) <= 1:
                score += 0.15; reasons.append("title adhoora")
            if not j.get("direct_ats"):
                score += 0.08
            out.append({"ghost": round(min(score, 1.0), 2), "reasons": reasons})
        return out

    # --------------------------------------- 4. hiring-season model
    _SEASON = [1.5, 1.5, 1.4, 1.0, 0.9, 0.9, 0.8, 0.9, 1.0, 1.0, 0.8, 0.7]

    def learn_seasons(self, jobs):
        cm = self.state["company_months"]
        for j in jobs:
            if _level(j) != "intern":
                continue
            co = (j.get("company") or "").strip()
            seen = (j.get("first_seen") or j.get("posted") or "")[:7]
            if not co or len(seen) < 7:
                continue
            try:
                month = int(seen[5:7])
            except ValueError:
                continue
            hist = cm.setdefault(co, [0] * 12)
            hist[month - 1] += 1

    def internship_soon(self, company, now=None):
        """Agle 30 din internship khulne ki sambhavna 0..1 + confidence.
        Company ka apna pattern + global season; data kam to confidence
        kam — number phir bhi imaandari se chhota rahega."""
        now = now or time.time()
        month = time.gmtime(now).tm_mon
        season = self._SEASON[month - 1] / 1.5
        hist = self.state["company_months"].get((company or "").strip())
        if not hist or sum(hist) < 3:
            return {"prob": round(0.25 * season, 2), "confidence": "kam",
                    "basis": "sirf season pattern, company data kam hai"}
        total = sum(hist)
        nxt = (hist[month - 1] + hist[month % 12]) / total   # ye + agla mahina
        prob = min(0.9, 0.15 + 0.75 * nxt * season)
        return {"prob": round(prob, 2),
                "confidence": "theek" if total >= 10 else "kam",
                "basis": f"company ke {total} pichhle intern posts ka pattern"}

    # ------------------------------------------------------------ misc
    def enrich(self, jobs):
        """Pipeline ke liye: seekho, phir har job par andaaza stipend,
        ghost score aur company hiring signal lagao. Home card par
        kuch nahi badalta — ye fields Meri Feed/ranking ke liye hain."""
        self.learn_skills(jobs)
        learnt = self.learn_salary(jobs)
        self.learn_seasons(jobs)
        ghosts = self.ghost_scores(jobs)
        for j, g in zip(jobs, ghosts):
            _p = self.predict_stipend(j)
            j["stipend_est"] = {"label": _p["label"], "approx": _p["approx"],
                                "monthly_inr": _p["monthly_inr"]}
            j["ghost"] = g["ghost"]
            j["hiring_soon"] = self.internship_soon(j.get("company", ""))["prob"]
        return {"salary_learnt": learnt, "jobs": len(jobs)}

    def save(self):
        self.state["runs"] += 1
        # State chhota rakho: kamzor skill sambandh aur purani companies hatao.
        for a in list(self.state["skill_co"]):
            row = {b: c for b, c in self.state["skill_co"][a].items() if c >= 2}
            if row:
                self.state["skill_co"][a] = row
            else:
                del self.state["skill_co"][a]
        cm = self.state["company_months"]
        if len(cm) > 8000:
            keep = sorted(cm, key=lambda c: sum(cm[c]), reverse=True)[:8000]
            self.state["company_months"] = {c: cm[c] for c in keep}
        target = self.path.resolve()
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, separators=(",", ":")))
        tmp.replace(target)


if __name__ == "__main__":
    jobs = json.loads(Path("jobs.json").read_text())
    jobs = jobs if isinstance(jobs, list) else jobs.get("jobs", [])
    adv = Advance(Path("/tmp/ml_state_test.json"))
    t0 = time.time()
    print(adv.enrich(jobs))
    print(f"{len(jobs)} jobs enrich hue {time.time()-t0:.1f}s mein")
    for j in jobs[:3]:
        print(j["title"][:45], "|", j["company"][:20], "|",
              j["stipend_est"]["label"], "| ghost", j["ghost"])
    demo = {"title": "Data Analyst Intern", "company": "Razorpay",
            "location": "Bengaluru, India", "tags": ["SQL", "Excel"]}
    print("match SQL-only user:", adv.match_score(["sql"], demo))
    print("hiring soon Razorpay:", adv.internship_soon("Razorpay"))
