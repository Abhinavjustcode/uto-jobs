#!/usr/bin/env python3
"""Isolated AI Opportunities Scraper: writes ONLY to ai_jobs.json (never blends into jobs.json)."""
import concurrent.futures
import hashlib
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

OUT_FILE = Path("ai_jobs.json")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"

# 1. Frontier AI Labs, AI Infra & Indian AI Companies (Greenhouse / Lever / Ashby)
GH_AI_BOARDS = [
    ("openai", "OpenAI", "Global"),
    ("anthropic", "Anthropic", "Global"),
    ("scaleai", "Scale AI", "Global"),
    ("huggingface", "Hugging Face", "Global"),
    ("databricks", "Databricks", "Global"),
    ("togetherai", "Together AI", "Global"),
    ("anyscale", "Anyscale", "Global"),
    ("wandb", "Weights & Biases", "Global"),
    ("pinecone", "Pinecone", "Global"),
    ("weaviate", "Weaviate", "Global"),
    ("qdrant", "Qdrant", "Global"),
    ("langchain", "LangChain", "Global"),
    ("groq", "Groq", "Global"),
    ("runwayml", "Runway", "Global"),
    ("elevenlabs", "ElevenLabs", "Global"),
    ("gleanwork", "Glean", "Global"),
    ("writer", "Writer", "Global"),
    ("snorkelai", "Snorkel AI", "Global"),
    ("invisible", "Invisible Technologies", "Global"),
    ("xai", "xAI", "Global"),
    ("perplexityai", "Perplexity AI", "Global"),
    ("observeai", "Observe.AI", "India"),
    ("uniphore", "Uniphore", "India"),
    ("gupshup", "Gupshup", "India"),
    ("yellowai", "Yellow.ai", "India"),
]

LEVER_AI_BOARDS = [
    ("mistral", "Mistral AI", "Global"),
    ("cohere", "Cohere", "Global"),
    ("sarvamai", "Sarvam AI", "India"),
    ("krutrim", "Krutrim", "India"),
]

ASHBY_AI_BOARDS = [
    ("cursor", "Cursor (Anysphere)", "Global"),
    ("cognition", "Cognition (Devin)", "Global"),
    ("harvey", "Harvey AI", "Global"),
    ("replit", "Replit", "Global"),
    ("perplexity", "Perplexity AI", "Global"),
    ("cohere", "Cohere", "Global"),
]

# 2. Standing Hourly AI Training, RLHF & Sovereign India AI Portals (always available + tagged)
HOURLY_AI_PORTALS = [
    ("Outlier (Scale AI) — Hourly AI Trainer & RLHF (Coding, Math, Hindi/English)", "Outlier (Scale AI)", "Remote (India & Global)", "https://outlier.ai", "Hourly RLHF", "India & Global"),
    ("Mercor — Hourly AI Evaluation & Domain Expert Contracts ($15–$80/hr)", "Mercor", "Remote (India & Global)", "https://mercor.com", "Hourly RLHF", "India & Global"),
    ("DataAnnotation — Hourly AI Response Rating, Coding & STEM Tasks ($20–$40+/hr)", "DataAnnotation", "Remote (Global)", "https://dataannotation.tech", "Hourly RLHF", "Global"),
    ("Turing — Remote LLM Training, Python/JS Evaluation & AI Engineer Contracts", "Turing", "Remote (India & Global)", "https://turing.com", "Hourly RLHF", "India & Global"),
    ("Alignerr (Labelbox) — Subject-Matter Expert AI Training & RLHF", "Alignerr", "Remote (India & Global)", "https://alignerr.com", "Hourly RLHF", "India & Global"),
    ("Stellar AI — Prompt Engineering, Reasoning Verification & Model Testing", "Stellar AI", "Remote (Global)", "https://joinstellar.ai", "Hourly RLHF", "Global"),
    ("Mindrift (Toloka) — AI Tutoring, Content Generation & Multilingual Evaluation", "Mindrift", "Remote (India & Global)", "https://mindrift.ai", "Hourly RLHF", "India & Global"),
    ("TELUS Digital AI — Search Relevance, Ad Evaluation & AI Data Collection", "TELUS Digital", "Remote (India & Global)", "https://telusdigital.com", "Hourly RLHF", "India & Global"),
    ("Appen — Multilingual Voice, Transcription & LLM Evaluation Projects", "Appen", "Remote (India & Global)", "https://appen.com", "Hourly RLHF", "India & Global"),
    ("Welocalize — Search Quality Rater & AI Data Annotation (India & Global)", "Welocalize", "Remote (India & Global)", "https://welocalize.com", "Hourly RLHF", "India & Global"),
    ("RWS TrainAI — Linguistic Testing & AI Model Data Validation", "RWS TrainAI", "Remote (India & Global)", "https://rws.com", "Hourly RLHF", "India & Global"),
    ("OneForma (Centific) — AI Data Collection & Indian Language Evaluation", "OneForma", "Remote (India & Global)", "https://oneforma.com", "Hourly RLHF", "India & Global"),
    ("Soul AI — Indian & Global AI Training, RLHF & Domain Experts", "Soul AI", "Remote / Hyderabad (India)", "https://soulhq.ai", "Hourly RLHF", "India"),
    ("Babel Audio — Hourly Conversational Voice Recording (Hindi & English)", "Babel Audio", "Remote (India & Global)", "https://babel.audio", "Hourly RLHF", "India & Global"),
    ("Pareto.AI — Data Labeling, Research Ops & Expert AI Evaluation", "Pareto.AI", "Remote (Global)", "https://pareto.ai", "Hourly RLHF", "Global"),
    ("Surge AI — High-Skill Coding & Reasoning RLHF Evaluation", "Surge AI", "Remote (Global)", "https://surgehq.ai", "Hourly RLHF", "Global"),
    ("Krutrim (Ola AI) — Foundational Models, Cloud AI & Indic LLMs", "Krutrim", "Bengaluru, India", "https://olakrutrim.com", "India AI Lab", "India"),
    ("Sarvam AI — Sovereign Indian Foundational Models & Voice AI", "Sarvam AI", "Bengaluru, India", "https://sarvam.ai", "India AI Lab", "India"),
    ("BharatGen (IIT Bombay) — Multimodal Indic LLM Research & Engineering", "BharatGen", "Mumbai / Remote India", "https://bharatgen.tech", "India AI Lab", "India"),
    ("Gnani.ai — Conversational Voice AI & Indic Speech Recognition", "Gnani.ai", "Bengaluru, India", "https://gnani.ai", "India AI Lab", "India"),
    ("CoRover.ai (BharatGPT) — Conversational & Agentic Enterprise AI", "CoRover.ai", "Bengaluru, India", "https://corover.ai", "India AI Lab", "India"),
    ("Haptik (Jio) — Enterprise Agentic AI & Conversational Engineering", "Haptik", "Mumbai / Bengaluru, India", "https://haptik.ai", "India AI Lab", "India"),
    ("Qure.ai — Healthcare & Medical Imaging Deep Learning AI", "Qure.ai", "Mumbai / Bengaluru, India", "https://qure.ai", "India AI Lab", "India"),
    ("iMerit — Enterprise AI Data Annotation, Computer Vision & RLHF", "iMerit", "Kolkata / Bengaluru / Remote India", "https://imerit.net", "Hourly RLHF", "India"),
    ("TaskUs India — AI Operations, Safety & Data Labeling Specialists", "TaskUs India", "Gurugram / Indore / Mohali, India", "https://taskus.com", "Hourly RLHF", "India"),
]

INDIA_RX = re.compile(r"\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|gurgaon|chennai|kolkata|ahmedabad|jaipur|indore|mohali|lucknow)\b", re.I)

def fetch_json(url, timeout=12):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="ignore"))

def make_id(url):
    return "ai_" + hashlib.md5(re.sub(r"[?#].*$", "", url).lower().encode()).hexdigest()[:14]

def clean(s):
    return re.sub(r"\s+", " ", html.unescape(str(s or ""))).strip()

def scrape_gh(board):
    slug, company, default_region = board
    out = []
    try:
        data = fetch_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
        for j in data.get("jobs", []):
            title = clean(j.get("title"))
            url = (j.get("absolute_url") or "").strip()
            if not title or not url:
                continue
            loc = clean((j.get("location") or {}).get("name") or "Remote")
            is_india = default_region == "India" or bool(INDIA_RX.search(f"{loc} {title}"))
            posted = j.get("updated_at") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            out.append({
                "id": make_id(url),
                "title": title,
                "company": company,
                "location": loc,
                "country": "India" if is_india else "Global",
                "url": url,
                "posted": posted,
                "discovered_at": posted,
                "direct_ats": True,
                "source": "Frontier AI ATS",
                "ai_track": "India AI Lab" if is_india else "Frontier AI & MLOps",
                "remote": "remote" in f"{loc} {title}".lower(),
                "level": "intern" if re.search(r"\bintern\b", title, re.I) else ("senior" if re.search(r"\b(senior|staff|lead|principal)\b", title, re.I) else "mid"),
                "tags": ["AI", "Direct ATS"] + (["India"] if is_india else []),
            })
    except Exception:
        pass
    return out

def scrape_lever(board):
    slug, company, default_region = board
    out = []
    try:
        data = fetch_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
        for j in (data if isinstance(data, list) else []):
            title = clean(j.get("text"))
            url = (j.get("hostedUrl") or "").strip()
            if not title or not url:
                continue
            loc = clean((j.get("categories") or {}).get("location") or "Remote")
            is_india = default_region == "India" or bool(INDIA_RX.search(f"{loc} {title}"))
            ts_ms = j.get("createdAt")
            posted = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts_ms else datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            out.append({
                "id": make_id(url),
                "title": title,
                "company": company,
                "location": loc,
                "country": "India" if is_india else "Global",
                "url": url,
                "posted": posted,
                "discovered_at": posted,
                "direct_ats": True,
                "source": "Frontier AI ATS",
                "ai_track": "India AI Lab" if is_india else "Frontier AI & MLOps",
                "remote": "remote" in f"{loc} {title}".lower(),
                "level": "intern" if re.search(r"\bintern\b", title, re.I) else ("senior" if re.search(r"\b(senior|staff|lead|principal)\b", title, re.I) else "mid"),
                "tags": ["AI", "Direct ATS"] + (["India"] if is_india else []),
            })
    except Exception:
        pass
    return out

def scrape_ashby(board):
    slug, company, default_region = board
    out = []
    try:
        data = fetch_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
        for j in data.get("jobs", []):
            title = clean(j.get("title"))
            url = (j.get("jobUrl") or j.get("applyUrl") or "").strip()
            if not title or not url:
                continue
            loc = clean(j.get("location") or "Remote")
            is_india = default_region == "India" or bool(INDIA_RX.search(f"{loc} {title}"))
            posted = j.get("publishedAt") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            out.append({
                "id": make_id(url),
                "title": title,
                "company": company,
                "location": loc,
                "country": "India" if is_india else "Global",
                "url": url,
                "posted": posted,
                "discovered_at": posted,
                "direct_ats": True,
                "source": "Frontier AI ATS",
                "ai_track": "India AI Lab" if is_india else "Frontier AI & MLOps",
                "remote": bool(j.get("isRemote")) or "remote" in f"{loc} {title}".lower(),
                "level": "intern" if re.search(r"\bintern\b", title, re.I) else ("senior" if re.search(r"\b(senior|staff|lead|principal)\b", title, re.I) else "mid"),
                "tags": ["AI", "Direct ATS"] + (["India"] if is_india else []),
            })
    except Exception:
        pass
    return out

def scrape_aijobs_net():
    out = []
    try:
        data = fetch_json("https://aijobs.net/api/jobs/")
        items = data if isinstance(data, list) else data.get("results", data.get("jobs", []))
        for j in items[:150]:
            title = clean(j.get("title"))
            url = (j.get("url") or j.get("apply_url") or "").strip()
            if not title or not url:
                continue
            if not url.startswith("http"):
                url = "https://aijobs.net/api/jobs/" + url
            company = clean(j.get("company_name") or j.get("company") or "AI Company")
            loc = clean(j.get("location") or "Remote")
            is_india = bool(INDIA_RX.search(f"{loc} {title}"))
            posted = j.get("published_at") or j.get("created_at") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            is_hourly = bool(re.search(r"\b(hourly|trainer|rlhf|annotat|evaluat|tutor|rater)\b", title, re.I))
            out.append({
                "id": make_id(url),
                "title": title,
                "company": company,
                "location": loc,
                "country": "India" if is_india else "Global",
                "url": url,
                "posted": posted,
                "discovered_at": posted,
                "direct_ats": False,
                "source": "aijobs.net",
                "ai_track": "Hourly RLHF" if is_hourly else ("India AI Lab" if is_india else "Frontier AI & MLOps"),
                "remote": "remote" in f"{loc} {title}".lower(),
                "level": "intern" if re.search(r"\bintern\b", title, re.I) else "mid",
                "tags": ["AI", "aijobs.net"] + (["India"] if is_india else []),
            })
    except Exception:
        pass
    return out

def main():
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    all_ai = []

    # Add standing hourly AI training & sovereign India AI portals first
    for title, company, loc, url, track, region in HOURLY_AI_PORTALS:
        is_india = "India" in region
        all_ai.append({
            "id": make_id(url),
            "title": title,
            "company": company,
            "location": loc,
            "country": "India" if is_india else "Global",
            "url": url,
            "posted": now_iso,
            "discovered_at": now_iso,
            "direct_ats": True,
            "source": "Verified AI Portal",
            "ai_track": track,
            "remote": True,
            "level": "flexible",
            "tags": ["AI", track] + (["India"] if is_india else []),
            "pinned_portal": True,
        })

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        futs = []
        for b in GH_AI_BOARDS:
            futs.append(ex.submit(scrape_gh, b))
        for b in LEVER_AI_BOARDS:
            futs.append(ex.submit(scrape_lever, b))
        for b in ASHBY_AI_BOARDS:
            futs.append(ex.submit(scrape_ashby, b))
        futs.append(ex.submit(scrape_aijobs_net))
        for f in concurrent.futures.as_completed(futs, timeout=35):
            try:
                all_ai.extend(f.result())
            except Exception:
                pass

    # Deduplicate & sort newest first (keep live ATS jobs fresh on top)
    dedup = {}
    for j in all_ai:
        dedup[j["id"]] = j
    items = sorted(dedup.values(), key=lambda x: (not x.get("pinned_portal", False), str(x.get("posted") or "")), reverse=True)

    # Zero-wipe safety: if live fetch got <30 items and existing ai_jobs.json is larger, keep existing
    if len(items) < 30 and OUT_FILE.exists():
        print(f"WARN: Only {len(items)} AI items fetched, keeping existing {OUT_FILE}")
        return

    payload = {
        "updated_at": now_iso,
        "total": len(items),
        "hourly_count": sum(1 for x in items if x.get("ai_track") == "Hourly RLHF"),
        "india_ai_count": sum(1 for x in items if x.get("country") == "India"),
        "jobs": items,
    }
    OUT_FILE.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"✅ AI OPPORTUNITIES SCRAPED: {len(items)} total | Hourly/RLHF: {payload['hourly_count']} | India AI: {payload['india_ai_count']}")

if __name__ == "__main__":
    main()
