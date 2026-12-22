(function () {
  const GH_BOARDS = [
    { slug: "stripe", company: "Stripe", country: "Global" },
    { slug: "databricks", company: "Databricks", country: "Global" },
    { slug: "anthropic", company: "Anthropic", country: "Global" },
    { slug: "razorpay", company: "Razorpay", country: "India" },
    { slug: "postman", company: "Postman", country: "India" },
    { slug: "browserstack", company: "BrowserStack", country: "India" },
    { slug: "phonepe", company: "PhonePe", country: "India" },
    { slug: "groww", company: "Groww", country: "India" }
  ];
  const LEVER_BOARDS = [
    { slug: "meesho", company: "Meesho", country: "India" },
    { slug: "zepto", company: "Zepto", country: "India" }
  ];
  const INDIA_RE = /\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|chennai)\b/i;

  async function fetchGH(b) {
    try {
      const u = ["https://", "boards-api.greenhouse.io/v1/boards/", b.slug, "/jobs"].join("");
      const r = await fetch(u);
      if (!r.ok) return [];
      const d = await r.json();
      return (d.jobs || []).slice(0, 15).map(j => {
        const loc = j.location?.name || b.country;
        const isInd = b.country === "India" || INDIA_RE.test(loc);
        return {
          id: "rt_gh_" + j.id,
          title: j.title,
          company: b.company,
          location: loc,
          country: isInd ? "India" : "Global",
          remote: /remote/i.test(loc + " " + j.title),
          level: /intern|fresher|grad/i.test(j.title) ? "intern" : /senior|lead|staff/i.test(j.title) ? "senior" : "mid",
          category: /data|ai|ml/i.test(j.title) ? "Data & AI" : /design|product/i.test(j.title) ? "Design" : "Engineering",
          source: "Greenhouse Live",
          sources: ["Greenhouse Live"],
          url: j.absolute_url,
          posted: j.updated_at || new Date().toISOString(),
          tags: ["Live Stream", "Direct ATS"].concat(isInd ? ["India"] : [])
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
      return (Array.isArray(d) ? d : []).slice(0, 15).map(j => {
        const loc = j.categories?.location || b.country;
        const isInd = b.country === "India" || INDIA_RE.test(loc);
        return {
          id: "rt_lv_" + j.id,
          title: j.text,
          company: b.company,
          location: loc,
          country: isInd ? "India" : "Global",
          remote: /remote/i.test(loc + " " + j.text),
          level: /intern|fresher|grad/i.test(j.text) ? "intern" : /senior|lead|staff/i.test(j.text) ? "senior" : "mid",
          category: /data|ai|ml/i.test(j.text) ? "Data & AI" : "Engineering",
          source: "Lever Live",
          sources: ["Lever Live"],
          url: j.hostedUrl,
          posted: j.createdAt ? new Date(j.createdAt).toISOString() : new Date().toISOString(),
          tags: ["Live Stream", "Direct ATS"].concat(isInd ? ["India"] : [])
        };
      });
    } catch (_) { return []; }
  }

  async function pullRealTimeStream() {
    const batches = await Promise.all([...GH_BOARDS.map(fetchGH), ...LEVER_BOARDS.map(fetchLever)]);
    const liveJobs = batches.flat();
    if (!liveJobs.length) return;

    const existing = Array.isArray(window.ALL_JOBS) ? window.ALL_JOBS : (Array.isArray(window.jobs) ? window.jobs : []);
    const seenUrls = new Set(existing.map(x => (x.url || "").split("?")[0].toLowerCase()));
    const brandNew = liveJobs.filter(x => x.url && !seenUrls.has(x.url.split("?")[0].toLowerCase()));

    if (brandNew.length > 0) {
      const merged = [...brandNew, ...existing];
      if (Array.isArray(window.ALL_JOBS)) window.ALL_JOBS = merged;
      if (Array.isArray(window.jobs)) window.jobs = merged;
      if (typeof window.applyFilters === "function") window.applyFilters();
      else if (typeof window.renderJobs === "function") window.renderJobs(merged);
    }

    const badge = document.querySelector("#live-sync-status, .live-pill, [data-live-status]");
    if (badge) badge.textContent = `LIVE STREAM • ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`;
  }

  setTimeout(pullRealTimeStream, 1500);
  setInterval(pullRealTimeStream, 45000);
})();
