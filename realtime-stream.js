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
    { slug: "scaleai", company: "Scale AI", country: "Global" }
  ];

  const LEVER_BOARDS = [
    { slug: "meesho", company: "Meesho", country: "India" },
    { slug: "zepto", company: "Zepto", country: "India" },
    { slug: "cred", company: "CRED", country: "India" },
    { slug: "udaan", company: "Udaan", country: "India" },
    { slug: "paytm", company: "Paytm", country: "India" },
    { slug: "plaid", company: "Plaid", country: "Global" },
    { slug: "mistral", company: "Mistral AI", country: "Global" }
  ];

  const INDIA_RE = /\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|gurgaon|chennai|kolkata|ahmedabad|jaipur|kochi|indore|lucknow)\b/i;
  let liveStreamCache = [];
  let initialFetchPromise = null;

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
          posted: j.updated_at || new Date().toISOString(),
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
          posted: j.createdAt ? new Date(j.createdAt).toISOString() : new Date().toISOString(),
          tags: ["⚡ Live Stream", "Direct ATS"].concat(isInd ? ["India"] : [])
        };
      });
    } catch (_) { return []; }
  }

  async function refreshLiveCache() {
    const res = await Promise.all([...GH_BOARDS.map(fetchGH), ...LEVER_BOARDS.map(fetchLever)]);
    const all = res.flat().filter(x => x && x.url && x.title);
    all.sort((a, b) => new Date(b.posted) - new Date(a.posted));
    if (all.length) liveStreamCache = all;
    window.__UTO_LIVE_STREAM__ = liveStreamCache;
    updateStatusBadge(liveStreamCache.length);
    return liveStreamCache;
  }

  function updateStatusBadge(count) {
    const ts = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const pill = document.querySelector("#live-sync-status, .live-pill, [data-live-status]");
    if (pill) {
      pill.style.color = "#34d399";
      pill.textContent = `● LIVE STREAM (${count} ATS roles) • ${ts}`;
    }
  }

  initialFetchPromise = refreshLiveCache();

  const origFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const urlStr = typeof input === "string" ? input : (input && input.url) || "";
    const response = await origFetch(input, init);
    if (urlStr.includes("jobs.json") && response.ok) {
      try {
        const clone = response.clone();
        const data = await clone.json();
        const baseJobs = Array.isArray(data) ? data : (Array.isArray(data.jobs) ? data.jobs : []);
        if (!liveStreamCache.length && initialFetchPromise) {
          await Promise.race([initialFetchPromise, new Promise(r => setTimeout(r, 1200))]);
        }
        const seen = new Set(baseJobs.map(j => (j.url || "").split("?")[0].toLowerCase()));
        const freshOnly = liveStreamCache.filter(j => !seen.has((j.url || "").split("?")[0].toLowerCase()));
        const merged = [...freshOnly, ...baseJobs];
        const payload = Array.isArray(data)
          ? merged
          : { ...data, jobs: merged, total: merged.length, count: merged.length, generated_at: new Date().toISOString() };
        setTimeout(() => updateStatusBadge(liveStreamCache.length), 300);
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

  setInterval(async () => {
    await refreshLiveCache();
    if (typeof window.syncLiveHealth === "function") {
      window.syncLiveHealth(true);
    } else {
      const activeBtn = document.querySelector(".time-pill.active, [data-range].active");
      if (activeBtn) activeBtn.click();
    }
  }, 30000);
})();
