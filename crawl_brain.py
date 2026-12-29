#!/usr/bin/env python3
"""UTO crawl brain — lightweight online ML for crawl-budget allocation.

No heavy training, no external deps (stdlib only), runs in seconds on
GitHub Actions free tier. Three learned models, all updated online from
real crawl outcomes and persisted in crawl_state.json (data branch):

1. Beta-Bernoulli bandit per (layer): each discovery/fetch layer
   (greenhouse, lever, ashby, smartrecruiters, workable, breezy,
   recruitee, personio, workday, careers_jsonld, sitemap, rss) keeps
   alpha/beta success counts. Expected yield = alpha/(alpha+beta);
   UCB bonus keeps exploring layers that might start working.
   -> crawl budget automatically flows to layers that actually produce
      jobs for THIS company list, and away from dead ones.

2. Company hiring-velocity model: per company we track jobs seen, new
   jobs per check, intern/junior/data share, India share, last check,
   last new-job time. Priority = velocity * relevance * staleness,
   so a company that posted 5 internships yesterday is re-checked
   before a company silent for 6 months — new openings are caught in
   the first run after they appear, not days later.

3. Naive-Bayes-style job classifier: token log-odds weights (seeded
   priors, online-updated from confirmed board jobs) score every job
   for intern / junior / data-analyst / India relevance. Used to rank
   the feed and to decide which companies deserve more budget.

Plus a simhash-style fingerprint for near-duplicate detection across
sources (same job on Greenhouse + careers page + sitemap = one entry).
"""
import hashlib
import json
import math
import re
import time
from pathlib import Path

STATE_PATH = Path("crawl_state.json")
LAYERS = ("greenhouse", "lever", "ashby", "smartrecruiters", "workable",
          "breezy", "recruitee", "personio", "workday",
          "careers_jsonld", "sitemap", "rss")

# Seeded priors from measured hit-rates on this list (Dec 2026 probes):
# greenhouse/ashby/lever find most boards; the rest start near-neutral
# and the bandit corrects them from real outcomes within a few runs.
_LAYER_PRIOR = {  # layer: (alpha, beta)
    "greenhouse": (14, 86), "ashby": (12, 88), "lever": (6, 94),
    "smartrecruiters": (2, 98), "workable": (2, 98), "breezy": (2, 60),
    "recruitee": (2, 60), "personio": (1, 60), "workday": (3, 60),
    "careers_jsonld": (18, 82), "sitemap": (10, 90), "rss": (4, 96),
}

# Token log-odds seeds for the classifier (positive = evidence for class).
_CLASS_SEED = {
    "intern": {"intern": 3.0, "internship": 3.0, "trainee": 2.2, "apprentice": 2.2,
               "summer": 0.8, "stipend": 1.2, "senior": -2.5, "staff": -2.0,
               "principal": -2.0, "manager": -1.2, "director": -2.0, "lead": -1.0},
    "junior": {"junior": 2.6, "fresher": 2.6, "entry": 1.8, "associate": 1.2,
               "graduate": 1.6, "new": 0.5, "senior": -2.6, "staff": -2.2,
               "principal": -2.2, "architect": -1.6, "director": -2.2},
    "data": {"data": 1.6, "analyst": 1.8, "analytics": 1.8, "sql": 1.4,
             "tableau": 1.6, "power": 0.8, "scientist": 1.2, "ml": 1.0,
             "machine": 0.8, "business": 0.4, "intelligence": 0.8},
    "india": {"india": 2.4, "bengaluru": 2.4, "bangalore": 2.4, "hyderabad": 2.2,
              "pune": 2.2, "mumbai": 2.2, "delhi": 2.2, "gurugram": 2.2,
              "gurgaon": 2.2, "noida": 2.2, "chennai": 2.2, "kolkata": 2.0,
              "ahmedabad": 2.0, "jaipur": 2.0, "kochi": 2.0, "lucknow": 2.0,
              "remote": 0.4, "germany": -2.4, "berlin": -2.4, "london": -1.6,
              "york": -1.6, "francisco": -1.6, "singapore": -1.2},
}
_TOKEN = re.compile(r"[a-z0-9+#.]+")


def tokens(text):
    return _TOKEN.findall((text or "").lower())


class Brain:
    def __init__(self, path=STATE_PATH):
        self.path = Path(path)
        self.state = {"layers": {}, "companies": {}, "classifier": {},
                      "runs": 0, "updated": 0}
        if self.path.exists():
            try:
                saved = json.loads(self.path.read_text())
                if isinstance(saved, dict):
                    self.state.update(saved)
            except Exception:
                pass
        for layer in LAYERS:
            self.state["layers"].setdefault(
                layer, {"a": _LAYER_PRIOR[layer][0], "b": _LAYER_PRIOR[layer][1]})
        for cls, seed in _CLASS_SEED.items():
            w = self.state["classifier"].setdefault(cls, {})
            for tok, val in seed.items():
                w.setdefault(tok, val)

    # ---------------------------------------------------------- bandit
    def layer_yield(self, layer):
        s = self.state["layers"].get(layer, {"a": 1, "b": 50})
        return s["a"] / max(1.0, s["a"] + s["b"])

    def layer_ucb(self, layer):
        """Expected yield + exploration bonus (decays as evidence grows)."""
        s = self.state["layers"].get(layer, {"a": 1, "b": 50})
        n = s["a"] + s["b"]
        total = sum(v["a"] + v["b"] for v in self.state["layers"].values()) or 1
        return self.layer_yield(layer) + 0.35 * math.sqrt(math.log(total + 1) / n)

    def layer_order(self, layers=LAYERS):
        return sorted(layers, key=self.layer_ucb, reverse=True)

    def record_layer(self, layer, success, jobs=0):
        s = self.state["layers"].setdefault(layer, {"a": 1, "b": 50})
        if success:
            s["a"] += 1 + min(jobs, 20) * 0.1   # more jobs = stronger signal
        else:
            s["b"] += 1
        # Slow forgetting so the model tracks reality as boards open/close.
        if s["a"] + s["b"] > 4000:
            s["a"] = max(1.0, s["a"] * 0.9)
            s["b"] = max(1.0, s["b"] * 0.9)

    # ---------------------------------------------------- company model
    def _company(self, name):
        return self.state["companies"].setdefault(name, {
            "checks": 0, "jobs_seen": 0, "new_jobs": 0, "intern": 0,
            "india": 0, "last_check": 0, "last_new": 0, "last_count": 0,
            "fails": 0})

    def record_company(self, name, job_count, new_count, intern_count,
                       india_count, ok=True):
        c = self._company(name)
        now = time.time()
        c["checks"] += 1
        c["last_check"] = now
        if not ok:
            c["fails"] += 1
            return
        c["fails"] = 0
        c["jobs_seen"] += job_count
        c["new_jobs"] += new_count
        c["intern"] += intern_count
        c["india"] += india_count
        c["last_count"] = job_count
        if new_count > 0:
            c["last_new"] = now

    def company_priority(self, name, now=None):
        """Higher = check sooner. Never-checked companies get a boost so
        fresh batches are covered first; proven hirers stay near the top;
        long-silent companies decay but never reach zero (miss-na-ho)."""
        now = now or time.time()
        c = self.state["companies"].get(name)
        if not c or c["checks"] == 0:
            return 100.0
        hours_since = max(0.0, (now - c["last_check"]) / 3600.0)
        velocity = (c["new_jobs"] + 1) / (c["checks"] + 2)          # new/check
        relevance = 1.0 + 2.0 * (c["intern"] / max(1, c["jobs_seen"])) \
            + 1.0 * (c["india"] / max(1, c["jobs_seen"]))
        recent_new = 2.0 if now - c["last_new"] < 3 * 86400 else 1.0
        staleness = 1.0 + math.log1p(hours_since)                   # grows slowly
        fail_penalty = 1.0 / (1.0 + 0.5 * c["fails"])
        return velocity * relevance * recent_new * staleness * fail_penalty * 10

    def order_companies(self, names):
        return sorted(names, key=self.company_priority, reverse=True)

    # ------------------------------------------------------ classifier
    def classify(self, title, location=""):
        """Return {intern, junior, data, india} probabilities in [0,1]."""
        toks = tokens(title) + tokens(location)
        out = {}
        for cls, weights in self.state["classifier"].items():
            score = sum(weights.get(t, 0.0) for t in toks)
            out[cls] = round(1.0 / (1.0 + math.exp(-score)), 3)
        return out

    def learn_job(self, title, location, labels):
        """Online update: nudge token weights toward confirmed labels.
        labels: {'intern': bool, 'junior': bool, 'data': bool, 'india': bool}"""
        toks = set(tokens(title) + tokens(location))
        for cls, is_true in labels.items():
            w = self.state["classifier"].setdefault(cls, {})
            pred = self.classify(title, location).get(cls, 0.5)
            grad = (1.0 if is_true else 0.0) - pred
            for t in toks:
                w[t] = max(-4.0, min(4.0, w.get(t, 0.0) + 0.05 * grad))
            if len(w) > 4000:  # keep state file small: drop weakest tokens
                for t in sorted(w, key=lambda k: abs(w[k]))[:500]:
                    if t not in _CLASS_SEED.get(cls, {}):
                        del w[t]

    # ----------------------------------------------------------- dedupe
    @staticmethod
    def fingerprint(title, company, location=""):
        """64-bit simhash of title+company tokens; near-dupes differ by
        only a few bits even when wording/order changes across sources."""
        toks = tokens(title) + tokens(company)
        vec = [0] * 64
        for t in toks:
            h = int(hashlib.md5(t.encode()).hexdigest()[:16], 16)
            for i in range(64):
                vec[i] += 1 if (h >> i) & 1 else -1
        bits = 0
        for i, v in enumerate(vec):
            if v > 0:
                bits |= 1 << i
        return bits

    @staticmethod
    def is_near_duplicate(fp_a, fp_b, max_bits=6):
        return bin(fp_a ^ fp_b).count("1") <= max_bits

    def dedupe(self, jobs):
        """Keep first occurrence; drop near-dupes (same role reposted by
        another layer/source). Exact-URL dupes dropped too."""
        seen_urls, seen_fps, out = set(), [], []
        for j in jobs:
            url = (j.get("url") or "").split("?")[0].rstrip("/").lower()
            if url and url in seen_urls:
                continue
            fp = self.fingerprint(j.get("title", ""), j.get("company", ""))
            if any(self.is_near_duplicate(fp, s) for s in seen_fps):
                continue
            seen_urls.add(url)
            seen_fps.append(fp)
            out.append(j)
        return out

    # ------------------------------------------------------------ state
    def save(self):
        self.state["runs"] += 1
        self.state["updated"] = int(time.time())
        # Cap company records: keep the 12k most recently checked.
        comps = self.state["companies"]
        if len(comps) > 12000:
            keep = sorted(comps, key=lambda n: comps[n]["last_check"],
                          reverse=True)[:12000]
            self.state["companies"] = {n: comps[n] for n in keep}
        # Resolve first: in pipeline shards the state file is a symlink
        # back to repo root, and os.replace would replace the symlink
        # itself instead of persisting through it.
        target = self.path.resolve()
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, separators=(",", ":")))
        tmp.replace(target)

    def report(self):
        lines = ["layer yields (learned):"]
        for layer in self.layer_order():
            s = self.state["layers"][layer]
            lines.append(f"  {layer:16s} yield={self.layer_yield(layer):.3f} "
                         f"evidence={int(s['a'] + s['b'])}")
        return "\n".join(lines)


if __name__ == "__main__":
    b = Brain()
    print(b.report())
    for t, loc in [("Software Engineering Intern", "Bengaluru, India"),
                   ("Senior Staff Engineer", "Berlin, Germany"),
                   ("Data Analyst", "Pune, India"),
                   ("Junior Python Developer", "Remote, India")]:
        print(t, "|", loc, "->", b.classify(t, loc))
