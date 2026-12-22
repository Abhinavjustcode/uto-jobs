(function () {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.getRegistrations().then(regs => regs.forEach(r => r.unregister())).catch(() => {});
  }

  const GH_BOARDS = [
    { slug: "razorpay", company: "Razorpay", country: "India" },
    { slug: "postman", company: "Postman", country: "India" },
    { slug: "browserstack", company: "BrowserStack", country: "India" },
    { slug: "phonepe", company: "PhonePe", country: "India" },
    { slug: "groww", company: "Groww", country: "India" },
    { slug: "chargebee", company: "Chargebee", country: "India" },
    { slug: "druva", company: "Druva", country: "India" },
    { slug: "inmobi", company: "InMobi", country: "India" },
    { slug: "gupshup", company: "Gupshup", country: "India" },
    { slug: "clevertap", company: "CleverTap", country: "India" },
    { slug: "moengage", company: "MoEngage", country: "India" },
    { slug: "whatfix", company: "Whatfix", country: "India" },
    { slug: "highradius", company: "HighRadius", country: "India" },
    { slug: "hasura", company: "Hasura", country: "India" },
    { slug: "juspay", company: "Juspay", country: "India" },
    { slug: "cashfree", company: "Cashfree Payments", country: "India" },
    { slug: "coindcx", company: "CoinDCX", country: "India" },
    { slug: "stripe", company: "Stripe", country: "Global" },
    { slug: "databricks", company: "Databricks", country: "Global" },
    { slug: "anthropic", company: "Anthropic", country: "Global" },
    { slug: "openai", company: "OpenAI", country: "Global" },
    { slug: "gitlab", company: "GitLab", country: "Global" },
    { slug: "cloudflare", company: "Cloudflare", country: "Global" },
    { slug: "figma", company: "Figma", country: "Global" },
    { slug: "discord", company: "Discord", country: "Global" },
    { slug: "airbnb", company: "Airbnb", country: "Global" },
    { slug: "coinbase", company: "Coinbase", country: "Global" },
    { slug: "scaleai", company: "Scale AI", country: "Global" },
    { slug: "vercel", company: "Vercel", country: "Global" },
    { slug: "supabase", company: "Supabase", country: "Global" },
    { slug: "datadog", company: "Datadog", country: "Global" }
  ];

  const LEVER_BOARDS = [
    { slug: "meesho", company: "Meesho", country: "India" },
    { slug: "zepto", company: "Zepto", country: "India" },
    { slug: "cred", company: "CRED", country: "India" },
    { slug: "udaan", company: "Udaan", country: "India" },
    { slug: "paytm", company: "Paytm", country: "India" },
    { slug: "darwinbox", company: "Darwinbox", country: "India" },
    { slug: "plaid", company: "Plaid", country: "Global" },
    { slug: "mistral", company: "Mistral AI", country: "Global" }
  ];

  const ASHBY_BOARDS = [
    { slug: "perplexity", company: "Perplexity AI", country: "Global" },
    { slug: "linear", company: "Linear", country: "Global" },
    { slug: "cohere", company: "Cohere", country: "Global" },
    { slug: "elevenlabs", company: "ElevenLabs", country: "Global" },
    { slug: "ramp", company: "Ramp", country: "Global" },
    { slug: "deel", company: "Deel", country: "Global" },
    { slug: "notion", company: "Notion", country: "Global" },
    { slug: "vanta", company: "Vanta", country: "Global" },
    { slug: "cursor", company: "Cursor (Anysphere)", country: "Global" }
  ];

  const INDIA_RE = /\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|gurgaon|chennai|kolkata|ahmedabad|jaipur|kochi|indore|lucknow)\b/i;
  const CACHE_KEY = "uto_rt_stream_v7";
  const BASE_TITLE = document.title || "UTO Jobs — Fresh Direct-ATS Jobs & Internships";

  let atomicOffsetMs = 0;
  let atomicSynced = false;

  async function syncAtomicWorldClock() {
    const endpoints = [
      ["https://", "timeapi.io/api/Time/current/zone?timeZone=UTC"].join(""),
      ["https://", "worldtimeapi.org/api/timezone/Etc/UTC"].join("")
    ];
    for (const url of endpoints) {
      try {
        const t0 = performance.now();
        const r = await fetch(url, { cache: "no-store" });
        const t1 = performance.now();
        if (!r.ok) continue;
        const d = await r.json();
        const serverIso = d.dateTime ? d.dateTime + "Z" : d.utc_datetime;
        if (serverIso) {
          const serverMs = new Date(serverIso).getTime() + (t1 - t0) / 2;
          if (!Number.isNaN(serverMs)) {
            atomicOffsetMs = serverMs - Date.now();
            atomicSynced = true;
            break;
          }
        }
      } catch (_) {}
    }
  }

  function atomicNow() {
    return new Date(Date.now() + atomicOffsetMs);
  }

  function formatZone(date, timeZone, hour12) {
    return new Intl.DateTimeFormat("en-GB", {
      timeZone,
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: Boolean(hour12)
    }).format(date);
  }

  function getWorldClocks() {
    const now = atomicNow();
    const ist = formatZone(now, "Asia/Kolkata", true);
    const utc = formatZone(now, "UTC", false);
    const nyc = formatZone(now, "America/New_York", false);
    const lon = formatZone(now, "Europe/London", false);
    const tyo = formatZone(now, "Asia/Tokyo", false);
    return { ist, utc, nyc, lon, tyo };
  }

  let liveStreamCache = [];
  try {
    const saved = JSON.parse(localStorage.getItem(CACHE_KEY) || "[]");
    if (Array.isArray(saved)) liveStreamCache = saved;
  } catch (_) {}

  let knownUrls = new Set(liveStreamCache.map(j => (j.url || "").split("?")[0].toLowerCase()));
  let pendingNewCount = 0;

  function inferLevel(t) {
    if (/\b(intern|internship|fresher|graduate|trainee|apprentice|entry)\b/i.test(t)) return "intern";
    if (/\b(staff|principal|director|vp|head|architect|distinguished)\b/i.test(t)) return "staff";
    if (/\b(senior|sr\.?|lead|manager|iii|3)\b/i.test(t)) return "senior";
    return "mid";
  }

  function inferCat(t) {
    if (/\b(ai|ml|machine learning|data|llm|nlp|vision|analytics)\b/i.test(t)) return "Data & AI";
    if (/\b(design|ux|ui|product manager|pm)\b/i.test(t)) return "Design";
    if (/\b(sales|growth|marketing|account|bdm|business development)\b/i.test(t)) return "Sales & Growth";
    if (/\b(hr|recruiter|talent|people|operations|ops|finance)\b/i.test(t)) return "Ops & HR";
    return "Engineering";
  }

  async function fetchGH(b) {
    try {
      const u = ["https://", "boards-api.greenhouse.io/v1/boards/", b.slug, "/jobs"].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.jobs || []).slice(0, 10).map(j => {
        const loc = j.location?.name || b.country;
        const isInd = b.country === "India" || INDIA_RE.test(loc);
        return {
          id: "rt_gh_" + j.id,
          title: j.title,
          company: b.company,
          location: loc,
          country: isInd ? "India" : "Global",
          remote: /remote/i.test(loc + " " + j.title),
          level: inferLevel(j.title),
          category: inferCat(j.title),
          source: "⚡ Live ATS",
          sources: ["Greenhouse Live"],
          url: j.absolute_url,
          posted: j.updated_at || atomicNow().toISOString(),
          tags: ["⚡ Live Stream", "Direct ATS"].concat(isInd ? ["India"] : [])
        };
      });
    } catch (_) { return []; }
  }

  async function fetchLever(b) {
    try {
      const u = ["https://", "api.lever.co/v0/postings/", b.slug, "?mode=json"].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (Array.isArray(d) ? d : []).slice(0, 10).map(j => {
        const loc = j.categories?.location || b.country;
        const isInd = b.country === "India" || INDIA_RE.test(loc);
        return {
          id: "rt_lv_" + j.id,
          title: j.text,
          company: b.company,
          location: loc,
          country: isInd ? "India" : "Global",
          remote: /remote/i.test(loc + " " + j.text),
          level: inferLevel(j.text),
          category: inferCat(j.text),
          source: "⚡ Live ATS",
          sources: ["Lever Live"],
          url: j.hostedUrl,
          posted: j.createdAt ? new Date(j.createdAt).toISOString() : atomicNow().toISOString(),
          tags: ["⚡ Live Stream", "Direct ATS"].concat(isInd ? ["India"] : [])
        };
      });
    } catch (_) { return []; }
  }

  async function fetchAshby(b) {
    try {
      const u = ["https://", "ashbyhq.com", b.slug].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.jobs || []).slice(0, 10).map(j => {
        const loc = j.location || b.country;
        const isInd = b.country === "India" || INDIA_RE.test(loc);
        return {
          id: "rt_ab_" + j.id,
          title: j.title,
          company: b.company,
          location: loc,
          country: isInd ? "India" : "Global",
          remote: Boolean(j.isRemote) || /remote/i.test(loc + " " + j.title),
          level: inferLevel(j.title),
          category: inferCat(j.title),
          source: "⚡ Live ATS",
          sources: ["Ashby Live"],
          url: j.jobUrl,
          posted: j.publishedAt || atomicNow().toISOString(),
          tags: ["⚡ Live Stream", "Direct ATS"].concat(isInd ? ["India"] : [])
        };
      });
    } catch (_) { return []; }
  }

  async function fetchRemotive() {
    try {
      const u = ["https://", "remotive.com"].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.jobs || []).slice(0, 15).map(j => {
        const loc = j.candidate_required_location || "Worldwide Remote";
        const isInd = INDIA_RE.test(loc);
        return {
          id: "rt_rm_" + j.id,
          title: j.title,
          company: j.company_name,
          location: loc,
          country: isInd ? "India" : "Global",
          remote: true,
          level: inferLevel(j.title),
          category: inferCat(j.title),
          source: "⚡ Live Remote",
          sources: ["Remotive Live"],
          url: j.url,
          posted: j.publication_date || atomicNow().toISOString(),
          tags: ["⚡ Live Stream", "Remote"].concat(isInd ? ["India"] : [])
        };
      });
    } catch (_) { return []; }
  }

  function showToast(count) {
    if (count <= 0) return;
    document.title = `(${count} New) ${BASE_TITLE}`;
    let toast = document.getElementById("uto-live-toast");
    if (!toast) {
      toast = document.createElement("button");
      toast.id = "uto-live-toast";
      toast.style.cssText = "position:fixed;bottom:20px;right:20px;z-index:9999;background:#10b981;color:#052e16;font-weight:700;padding:10px 16px;border-radius:999px;border:none;box-shadow:0 8px 25px rgba(16,185,129,0.45);cursor:pointer;font-size:13px;";
      toast.onclick = () => {
        pendingNewCount = 0;
        document.title = BASE_TITLE;
        toast.remove();
        window.scrollTo({ top: 0, behavior: "smooth" });
        if (typeof window.syncLiveHealth === "function") window.syncLiveHealth(true);
      };
      document.body.appendChild(toast);
    }
    toast.textContent = `⚡ +${count} New Live ATS Roles • Click to view`;
  }

  function updateStatusBadge(count) {
    const { ist, utc, nyc, lon, tyo } = getWorldClocks();
    const syncTag = atomicSynced ? "ATOMIC SYNC" : "LIVE CLOCK";
    const pill = document.querySelector("#live-sync-status, .live-pill, [data-live-status]");
    if (pill) {
      pill.style.color = "#34d399";
      pill.textContent = `● ${syncTag} (${count} ATS) • IND ${ist} | UTC ${utc} | NYC ${nyc} | LON ${lon} | TYO ${tyo}`;
    }
  }

  async function refreshLiveCache(isPoll) {
    if (document.visibilityState === "hidden" && isPoll) return liveStreamCache;
    const res = await Promise.all([
      ...GH_BOARDS.map(fetchGH),
      ...LEVER_BOARDS.map(fetchLever),
      ...ASHBY_BOARDS.map(fetchAshby),
      fetchRemotive()
    ]);
    const all = res.flat().filter(x => x && x.url && x.title);
    all.sort((a, b) => new Date(b.posted) - new Date(a.posted));
    if (all.length) {
      if (isPoll && knownUrls.size > 0) {
        const newlyArrived = all.filter(j => !knownUrls.has((j.url || "").split("?")[0].toLowerCase()));
        if (newlyArrived.length > 0) {
          pendingNewCount += newlyArrived.length;
          showToast(pendingNewCount);
        }
      }
      all.forEach(j => knownUrls.add((j.url || "").split("?")[0].toLowerCase()));
      liveStreamCache = all;
      try { localStorage.setItem(CACHE_KEY, JSON.stringify(all.slice(0, 250))); } catch (_) {}
    }
    window.__UTO_LIVE_STREAM__ = liveStreamCache;
    updateStatusBadge(liveStreamCache.length);
    return liveStreamCache;
  }

  syncAtomicWorldClock();
  const initialFetchPromise = refreshLiveCache(false);

  const origFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const urlStr = typeof input === "string" ? input : (input && input.url) || "";
    const response = await origFetch(input, init);
    if (urlStr.includes("jobs.json") && response.ok) {
      try {
        const clone = response.clone();
        const data = await clone.json();
        const baseJobs = Array.isArray(data) ? data : (Array.isArray(data.jobs) ? data.jobs : []);
        if (!liveStreamCache.length) {
          await Promise.race([initialFetchPromise, new Promise(r => setTimeout(r, 1200))]);
        }
        const seen = new Set(baseJobs.map(j => (j.url || "").split("?")[0].toLowerCase()));
        const freshOnly = liveStreamCache.filter(j => !seen.has((j.url || "").split("?")[0].toLowerCase()));
        const merged = [...freshOnly, ...baseJobs];
        const payload = Array.isArray(data)
          ? merged
          : { ...data, jobs: merged, total: merged.length, count: merged.length, generated_at: atomicNow().toISOString() };
        setTimeout(() => updateStatusBadge(liveStreamCache.length), 200);
        return new Response(JSON.stringify(payload), {
          status: 200,
          headers: { "Content-Type": "application/json" }
        });
      } catch (_) {
        return response;
      }
    }
    return response;
  };

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      syncAtomicWorldClock();
      updateStatusBadge(liveStreamCache.length);
      refreshLiveCache(true);
    }
  });

  setInterval(() => updateStatusBadge(liveStreamCache.length), 1000);
  setInterval(syncAtomicWorldClock, 60000);
  setInterval(async () => {
    await refreshLiveCache(true);
    if (typeof window.syncLiveHealth === "function") {
      window.syncLiveHealth(true);
    }
  }, 15000);
})();
