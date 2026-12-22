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
    { slug: "clevertap", company: "CleverTap", country: "India" },
    { slug: "moengage", company: "MoEngage", country: "India" },
    { slug: "whatfix", company: "Whatfix", country: "India" },
    { slug: "highradius", company: "HighRadius", country: "India" },
    { slug: "juspay", company: "Juspay", country: "India" },
    { slug: "cashfree", company: "Cashfree Payments", country: "India" },
    { slug: "stripe", company: "Stripe", country: "USA" },
    { slug: "databricks", company: "Databricks", country: "USA" },
    { slug: "anthropic", company: "Anthropic", country: "USA" },
    { slug: "openai", company: "OpenAI", country: "USA" },
    { slug: "gitlab", company: "GitLab", country: "Global" },
    { slug: "cloudflare", company: "Cloudflare", country: "USA" },
    { slug: "figma", company: "Figma", country: "USA" },
    { slug: "airbnb", company: "Airbnb", country: "USA" },
    { slug: "coinbase", company: "Coinbase", country: "USA" },
    { slug: "scaleai", company: "Scale AI", country: "USA" },
    { slug: "vercel", company: "Vercel", country: "USA" },
    { slug: "supabase", company: "Supabase", country: "Global" },
    { slug: "datadog", company: "Datadog", country: "USA" },
    { slug: "atlassian", company: "Atlassian", country: "Australia" },
    { slug: "canva", company: "Canva", country: "Australia" },
    { slug: "careem", company: "Careem", country: "UAE / Middle East" },
    { slug: "talabat", company: "Talabat", country: "UAE / Middle East" },
    { slug: "noon", company: "Noon", country: "UAE / Middle East" },
    { slug: "booking", company: "Booking.com", country: "Europe" },
    { slug: "adyen", company: "Adyen", country: "Europe" },
    { slug: "spotify", company: "Spotify", country: "Europe" },
    { slug: "revolut", company: "Revolut", country: "Europe" },
    { slug: "wise", company: "Wise", country: "Europe" },
    { slug: "monzo", company: "Monzo", country: "Europe" },
    { slug: "flutterwave", company: "Flutterwave", country: "Africa" },
    { slug: "paystack", company: "Paystack", country: "Africa" }
  ];

  const LEVER_BOARDS = [
    { slug: "meesho", company: "Meesho", country: "India" },
    { slug: "zepto", company: "Zepto", country: "India" },
    { slug: "cred", company: "CRED", country: "India" },
    { slug: "paytm", company: "Paytm", country: "India" },
    { slug: "darwinbox", company: "Darwinbox", country: "India" },
    { slug: "plaid", company: "Plaid", country: "USA" },
    { slug: "mistral", company: "Mistral AI", country: "Europe" }
  ];

  const INDIA_RE = /\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|gurgaon|chennai|kolkata|ahmedabad|jaipur|lucknow)\b/i;
  const ARAB_RE = /\b(uae|dubai|abu dhabi|saudi|riyadh|jeddah|qatar|doha|kuwait|oman|muscat|bahrain|manama|middle east|mena|arab)\b/i;
  const EUROPE_RE = /\b(uk|united kingdom|london|germany|berlin|munich|netherlands|amsterdam|france|paris|ireland|dublin|switzerland|zurich|spain|madrid|barcelona|sweden|stockholm|poland|warsaw|europe|emea)\b/i;
  const AUS_RE = /\b(australia|sydney|melbourne|brisbane|perth|new zealand|auckland|anz)\b/i;
  const AFRICA_RE = /\b(africa|south africa|johannesburg|cape town|nigeria|lagos|kenya|nairobi|egypt|cairo|ghana|morocco)\b/i;
  const ASIA_RE = /\b(singapore|japan|tokyo|south korea|seoul|hong kong|taiwan|malaysia|kuala lumpur|indonesia|jakarta|vietnam|thailand|philippines|asia|apac)\b/i;
  const US_RE = /\b(usa|united states|new york|san francisco|seattle|austin|boston|chicago|california|texas|remote us|north america|canada|toronto|vancouver)\b/i;

  const CACHE_KEY = "uto_rt_stream_v9";
  const BASE_TITLE = document.title || "UTO Jobs — Fresh Direct-ATS Jobs & Internships";

  let atomicOffsetMs = 0;
  let atomicSynced = false;
  let activeRegionFilter = "ALL";
  let activeStackFilter = "";

  async function syncAtomicWorldClock() {
    const endpoints = [
      ["https://", "timeapi.io/api/Time/", "current/zone?timeZone=UTC"].join(""),
      ["https://", "worldtimeapi.org/api/", "timezone/Etc/UTC"].join("")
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

  function atomicNow() { return new Date(Date.now() + atomicOffsetMs); }
  function formatZone(date, timeZone, hour12) {
    return new Intl.DateTimeFormat("en-GB", {
      timeZone, hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: Boolean(hour12)
    }).format(date);
  }

  function getWorldClocks() {
    const now = atomicNow();
    return {
      ist: formatZone(now, "Asia/Kolkata", true),
      utc: formatZone(now, "UTC", false),
      nyc: formatZone(now, "America/New_York", false),
      lon: formatZone(now, "Europe/London", false),
      tyo: formatZone(now, "Asia/Tokyo", false)
    };
  }

  function detectRegion(loc, fallback) {
    const s = `${loc} ${fallback}`;
    if (INDIA_RE.test(s)) return { country: "India", region: "India" };
    if (ARAB_RE.test(s)) return { country: "UAE / Middle East", region: "Arab" };
    if (AUS_RE.test(s)) return { country: "Australia", region: "Australia" };
    if (AFRICA_RE.test(s)) return { country: "Africa", region: "Africa" };
    if (EUROPE_RE.test(s)) return { country: "Europe", region: "Europe" };
    if (ASIA_RE.test(s)) return { country: "Asia-Pacific", region: "Asia" };
    if (US_RE.test(s)) return { country: "USA", region: "USA" };
    return { country: fallback || "Global", region: "Global" };
  }

  function detectStackTags(text) {
    const tags = ["⚡ Live Stream", "Direct ATS"];
    const rules = [
      [/\baws\b|amazon web services/i, "AWS"],
      [/\bazure\b/i, "Azure"],
      [/\bgcp\b|google cloud/i, "GCP"],
      [/\bsql\b|postgres|mysql|oracle db/i, "SQL"],
      [/\bpython\b|django|fastapi|flask/i, "Python"],
      [/\bmern\b|mongodb.*react|react.*node/i, "MERN"],
      [/\bmean\b|angular.*node/i, "MEAN"],
      [/\bjava\b(?!script)/i, "Java"],
      [/java.*full\s*stack|spring\s*boot.*react|spring\s*boot.*angular/i, "Java Full Stack"],
      [/\breact\b|next\.?js|frontend/i, "React"],
      [/\bnode\.?js\b|express|backend/i, "Node.js"],
      [/\bdevops\b|kubernetes|docker|terraform/i, "DevOps"],
      [/\bai\b|\bml\b|machine learning|llm|data scientist/i, "AI / ML"]
    ];
    for (const [rx, label] of rules) {
      if (rx.test(text)) tags.push(label);
    }
    return tags;
  }

  function inferLevel(t) {
    if (/\b(intern|internship|fresher|graduate|trainee|apprentice|entry)\b/i.test(t)) return "intern";
    if (/\b(staff|principal|director|vp|head|architect|distinguished)\b/i.test(t)) return "staff";
    if (/\b(senior|sr\.?|lead|manager|iii|3)\b/i.test(t)) return "senior";
    return "mid";
  }

  function inferCat(t) {
    if (/\b(ai|ml|machine learning|data|llm|nlp|vision|analytics|sql)\b/i.test(t)) return "Data & AI";
    if (/\b(design|ux|ui|product manager|pm)\b/i.test(t)) return "Design";
    if (/\b(sales|growth|marketing|account|bdm|business development)\b/i.test(t)) return "Sales & Growth";
    if (/\b(hr|recruiter|talent|people|operations|ops|finance)\b/i.test(t)) return "Ops & HR";
    return "Engineering";
  }

  async function fetchGH(b) {
    try {
      const u = ["https://", "boards-api.greenhouse.io/v1/", "boards/", b.slug, "/jobs"].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.jobs || []).slice(0, 8).map(j => {
        const loc = j.location?.name || b.country;
        const reg = detectRegion(loc, b.country);
        const tags = [...detectStackTags(`${j.title} ${loc}`), reg.country, reg.region];
        return {
          id: "rt_gh_" + j.id,
          title: j.title,
          company: b.company,
          location: loc,
          country: reg.country,
          remote: /remote/i.test(loc + " " + j.title),
          level: inferLevel(j.title),
          category: inferCat(j.title),
          source: "⚡ Live ATS",
          sources: ["Greenhouse Live"],
          url: j.absolute_url,
          posted: j.updated_at || atomicNow().toISOString(),
          tags: Array.from(new Set(tags))
        };
      });
    } catch (_) { return []; }
  }

  async function fetchLever(b) {
    try {
      const u = ["https://", "api.lever.co/v0/", "postings/", b.slug, "?mode=json"].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (Array.isArray(d) ? d : []).slice(0, 8).map(j => {
        const loc = j.categories?.location || b.country;
        const reg = detectRegion(loc, b.country);
        const tags = [...detectStackTags(`${j.text} ${loc}`), reg.country, reg.region];
        return {
          id: "rt_lv_" + j.id,
          title: j.text,
          company: b.company,
          location: loc,
          country: reg.country,
          remote: /remote/i.test(loc + " " + j.text),
          level: inferLevel(j.text),
          category: inferCat(j.text),
          source: "⚡ Live ATS",
          sources: ["Lever Live"],
          url: j.hostedUrl,
          posted: j.createdAt ? new Date(j.createdAt).toISOString() : atomicNow().toISOString(),
          tags: Array.from(new Set(tags))
        };
      });
    } catch (_) { return []; }
  }

  async function fetchArbeitnow() {
    try {
      const u = ["https://", "arbeitnow.com", "job-board-api"].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.data || []).slice(0, 25).map(j => {
        const loc = j.location || "Europe";
        const reg = detectRegion(loc, "Europe");
        const tags = [...detectStackTags(`${j.title} ${(j.tags || []).join(" ")}`), "Europe", reg.country];
        return {
          id: "rt_arb_" + (j.slug || Math.random()),
          title: j.title,
          company: j.company_name,
          location: loc,
          country: reg.country,
          remote: Boolean(j.remote) || /remote/i.test(loc),
          level: inferLevel(j.title),
          category: inferCat(j.title),
          source: "⚡ Europe Live",
          sources: ["Arbeitnow Live"],
          url: j.url,
          posted: j.created_at ? new Date(j.created_at * 1000).toISOString() : atomicNow().toISOString(),
          tags: Array.from(new Set(tags))
        };
      });
    } catch (_) { return []; }
  }

  async function fetchJobicy() {
    try {
      const u = ["https://", "jobicy.com", "v2/remote-jobs?count=25"].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.jobs || []).map(j => {
        const loc = j.jobGeo || "Worldwide";
        const reg = detectRegion(loc, "Global");
        const tags = [...detectStackTags(`${j.jobTitle} ${j.jobIndustry || ""}`), reg.country, reg.region];
        return {
          id: "rt_jbc_" + j.id,
          title: j.jobTitle,
          company: j.companyName,
          location: loc,
          country: reg.country,
          remote: true,
          level: inferLevel(j.jobTitle),
          category: inferCat(j.jobTitle),
          source: "⚡ Global Live",
          sources: ["Jobicy Live"],
          url: j.url,
          posted: j.pubDate ? new Date(j.pubDate).toISOString() : atomicNow().toISOString(),
          tags: Array.from(new Set(tags))
        };
      });
    } catch (_) { return []; }
  }

  let liveStreamCache = [];
  try {
    const saved = JSON.parse(localStorage.getItem(CACHE_KEY) || "[]");
    if (Array.isArray(saved)) liveStreamCache = saved;
  } catch (_) {}

  let knownUrls = new Set(liveStreamCache.map(j => (j.url || "").split("?")[0].toLowerCase()));
  let pendingNewCount = 0;

  function applyGlobalRadarFilter(list) {
    return list.filter(j => {
      const blob = `${j.title || ""} ${j.location || ""} ${j.country || ""} ${(j.tags || []).join(" ")}`;
      if (activeRegionFilter !== "ALL") {
        if (activeRegionFilter === "India" && !INDIA_RE.test(blob) && j.country !== "India") return false;
        if (activeRegionFilter === "Arab" && !ARAB_RE.test(blob)) return false;
        if (activeRegionFilter === "Europe" && !EUROPE_RE.test(blob)) return false;
        if (activeRegionFilter === "USA" && !US_RE.test(blob)) return false;
        if (activeRegionFilter === "Australia" && !AUS_RE.test(blob)) return false;
        if (activeRegionFilter === "Asia" && !ASIA_RE.test(blob) && !INDIA_RE.test(blob)) return false;
        if (activeRegionFilter === "Africa" && !AFRICA_RE.test(blob)) return false;
      }
      if (activeStackFilter) {
        const rx = new RegExp("\\b" + activeStackFilter.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b", "i");
        if (!rx.test(blob)) return false;
      }
      return true;
    });
  }

  function injectGlobalRadarBar() {
    if (document.getElementById("uto-global-radar-bar")) return;
    const anchor = document.querySelector("#search, input[type='search'], .filters, main");
    if (!anchor) return;

    const bar = document.createElement("div");
    bar.id = "uto-global-radar-bar";
    bar.style.cssText = "margin:12px auto;padding:12px;border-radius:12px;background:rgba(15,23,42,0.85);border:1px solid rgba(52,211,153,0.25);max-width:1200px;";

    const regions = [
      { id: "ALL", label: "🌍 All Globe" },
      { id: "India", label: "🇮🇳 India" },
      { id: "Arab", label: "🇦🇪 Arab / UAE / Saudi" },
      { id: "Europe", label: "🇪🇺 Europe / UK" },
      { id: "USA", label: "🇺🇸 USA & Canada" },
      { id: "Australia", label: "🇦🇺 Australia" },
      { id: "Asia", label: "🇸🇬 Asia-Pacific" },
      { id: "Africa", label: "🇿🇦 Africa" }
    ];

    const stacks = ["AWS", "Azure", "SQL", "Python", "MERN", "MEAN", "Java", "Java Full Stack", "React", "Node.js", "DevOps", "AI / ML"];

    const mkBtn = (text, isActive, onClick) => {
      const b = document.createElement("button");
      b.textContent = text;
      b.style.cssText = `margin:3px;padding:5px 11px;border-radius:999px;font-size:12px;font-weight:600;cursor:pointer;border:1px solid ${isActive ? "#10b981" : "rgba(148,163,184,0.25)"};background:${isActive ? "#10b981" : "rgba(30,41,59,0.8)"};color:${isActive ? "#052e16" : "#e2e8f0"};`;
      b.onclick = onClick;
      return b;
    };

    const renderBar = () => {
      bar.innerHTML = "";
      const rRow = document.createElement("div");
      rRow.style.marginBottom = "6px";
      regions.forEach(r => {
        rRow.appendChild(mkBtn(r.label, activeRegionFilter === r.id, () => {
          activeRegionFilter = r.id;
          renderBar();
          if (typeof window.syncLiveHealth === "function") window.syncLiveHealth(true);
        }));
      });

      const sRow = document.createElement("div");
      stacks.forEach(st => {
        sRow.appendChild(mkBtn(st, activeStackFilter === st, () => {
          activeStackFilter = activeStackFilter === st ? "" : st;
          renderBar();
          if (typeof window.syncLiveHealth === "function") window.syncLiveHealth(true);
        }));
      });

      bar.appendChild(rRow);
      bar.appendChild(sRow);
    };

    renderBar();
    anchor.parentNode.insertBefore(bar, anchor);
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
    toast.textContent = `⚡ +${count} New Global Live Roles • Click to view`;
  }

  function updateStatusBadge(count) {
    const { ist, utc, nyc, lon, tyo } = getWorldClocks();
    const syncTag = atomicSynced ? "ATOMIC SYNC" : "LIVE CLOCK";
    const pill = document.querySelector("#live-sync-status, .live-pill, [data-live-status]");
    if (pill) {
      pill.style.color = "#34d399";
      pill.textContent = `● ${syncTag} (${count} Global Live) • IND ${ist} | UTC ${utc} | NYC ${nyc} | LON ${lon} | TYO ${tyo}`;
    }
  }

  async function refreshLiveCache(isPoll) {
    if (document.visibilityState === "hidden" && isPoll) return liveStreamCache;
    const res = await Promise.all([
      ...GH_BOARDS.map(fetchGH),
      ...LEVER_BOARDS.map(fetchLever),
      fetchArbeitnow(),
      fetchJobicy()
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
      try { localStorage.setItem(CACHE_KEY, JSON.stringify(all.slice(0, 300))); } catch (_) {}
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
        const cleanBase = baseJobs.filter(j => !/^(about fake|hiring - x|log in to x|x help center)/i.test((j.title || "").trim()));
        const nonX = cleanBase.filter(j => !/x\s*\/\s*twitter/i.test(j.company || j.source || ""));
        const xOnly = cleanBase.filter(j => /x\s*\/\s*twitter/i.test(j.company || j.source || ""));
        const merged = applyGlobalRadarFilter([...freshOnly, ...nonX, ...xOnly]);
        const payload = Array.isArray(data)
          ? merged
          : { ...data, jobs: merged, total: merged.length, count: merged.length, generated_at: atomicNow().toISOString() };
        setTimeout(() => {
          injectGlobalRadarBar();
          updateStatusBadge(liveStreamCache.length);
        }, 200);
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

  document.addEventListener("DOMContentLoaded", injectGlobalRadarBar);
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
