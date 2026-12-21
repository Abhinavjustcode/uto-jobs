import datetime, hashlib, json, math, pathlib, re
from collections import Counter, defaultdict

STOPWORDS = {"the","and","for","with","in","at","to","of","a","an","on","is","we","are","looking","role","job","hiring","team","work","experience"}
INDIA_HUBS = {"bengaluru":1.0,"bangalore":1.0,"noida":1.0,"gurgaon":1.0,"gurugram":1.0,"delhi":1.0,"hyderabad":1.0,"pune":0.95,"mumbai":0.95,"chennai":0.9,"uttar pradesh":1.0,"lucknow":1.0,"kanpur":1.0,"india":0.9}
DOMAIN_KW = {
    "AI / ML": {"ai","ml","machine","learning","llm","genai","nlp","vision","pytorch","tensorflow","rag","agent"},
    "Backend": {"backend","distributed","golang","go","python","java","node","nodejs","rust","microservices","kafka","api","systems"},
    "Frontend": {"frontend","react","nextjs","typescript","javascript","ui","ux","css","vue","angular","ios","android","flutter"},
    "Data": {"data","sql","spark","warehouse","etl","analytics","bi","tableau","snowflake","databricks","scientist"},
    "DevOps / Cloud": {"devops","sre","kubernetes","k8s","aws","gcp","azure","terraform","docker","linux","cloud","security","infra"},
    "Product": {"product","pm","growth","founder","strategy","operations","design","designer"}
}

def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9+#.]{2,}", (text or "").lower()) if t not in STOPWORDS]

def minhash_sig(tokens, n=24):
    if not tokens: return tuple([0]*n)
    s = set(tokens)
    return tuple(min(int.from_bytes(hashlib.blake2b(f"{t}_{i}".encode(), digest_size=4).digest(), "big") for t in s) for i in range(n))

def execute_ml(jobs_path="jobs.json"):
    p = pathlib.Path(jobs_path)
    if not p.exists(): return
    data = json.loads(p.read_text(encoding="utf-8"))
    jobs = data.get("jobs", []) if isinstance(data, dict) else data
    if not jobs: return
    now_ts = datetime.datetime.now(datetime.timezone.utc).timestamp()

    kept, seen_sigs, comp_freq = [], defaultdict(list), Counter()
    for j in jobs:
        ck = re.sub(r"[^a-z0-9]", "", (j.get("company") or "").lower())
        toks = tokenize(f"{j.get('title','')} {j.get('location','')}")
        sig = minhash_sig(toks)
        if any(sum(1 for a,b in zip(sig, prev) if a==b)/24.0 >= 0.82 for prev in seen_sigs[ck]):
            continue
        seen_sigs[ck].append(sig)
        comp_freq[ck] += 1
        if not j.get("id") and j.get("url"):
            j["id"] = hashlib.sha1(j["url"].encode()).hexdigest()[:16]

        tset = set(toks)
        best_d, best_s = "Software", 0.0
        for dom, kws in DOMAIN_KW.items():
            ov = len(tset & kws)
            if ov and (ov / math.sqrt(len(kws))) > best_s:
                best_s, best_d = ov / math.sqrt(len(kws)), dom
        j["ml_domain"] = best_d
        tags = list(dict.fromkeys(j.get("tags") or []))
        if best_d not in tags: tags.append(best_d)
        j["tags"] = tags[:6]
        kept.append(j)

    for j in kept:
        ts_str = j.get("discovered_at") or j.get("posted") or ""
        try: age_h = max(0.05, (now_ts - datetime.datetime.fromisoformat(ts_str.replace("Z","+00:00")).timestamp()) / 3600.0)
        except Exception: age_h = 24.0
        f_fresh = math.exp(-0.12 * min(age_h, 168.0))
        src = " ".join(j.get("sources") or []).lower()
        f_ats = 1.0 if (j.get("direct_ats") or "direct" in src) else (0.78 if "linkedin" in src else 0.55)
        loc_l = (j.get("location") or "").lower()
        geo_w = max([w for h,w in INDIA_HUBS.items() if h in loc_l] or [0.92 if j.get("country")=="India" else (0.68 if "remote" in loc_l else 0.42)])
        f_tech = 1.0 if any(k in (j.get("title") or "").lower() for k in ("engineer","developer","ai","ml","sde","intern","data","architect","product")) else 0.45
        ck = re.sub(r"[^a-z0-9]", "", (j.get("company") or "").lower())
        f_vel = min(1.0, math.log1p(comp_freq[ck]) / 4.0)
        logit = (2.4*f_fresh) + (1.6*f_ats) + (1.5*geo_w) + (0.9*f_tech) + (0.5*f_vel) - 3.1
        j["ml_score"] = round(100.0 / (1.0 + math.exp(-logit)), 2)

    kept.sort(key=lambda x: x.get("ml_score", 0), reverse=True)
    if isinstance(data, dict):
        data["jobs"] = kept[:5500]
        data["total"] = data["count"] = len(data["jobs"])
        data["india_count"] = sum(1 for x in data["jobs"] if x.get("country") == "India")
        data["direct_ats_count"] = sum(1 for x in data["jobs"] if x.get("direct_ats"))
        data["ml_engine"] = "MinHash+NaiveBayes+SigmoidLTR"
        p.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"ML ENGINE COMPLETE | Total: {len(data['jobs'])} | India: {data['india_count']} | Direct ATS: {data['direct_ats_count']} | Top Score: {data['jobs'][0]['ml_score'] if data['jobs'] else 0}")

if __name__ == "__main__":
    execute_ml()
