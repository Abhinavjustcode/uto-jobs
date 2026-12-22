(function () {
  const LIVE_BOARDS = [
    { type: "gh", slug: "stripe", company: "Stripe", country: "Global" },
    { type: "gh", slug: "databricks", company: "Databricks", country: "Global" },
    { type: "gh", slug: "anthropic", company: "Anthropic", country: "Global" },
    { type: "gh", slug: "razorpay", company: "Razorpay", country: "India" },
    { type: "gh", slug: "postman", company: "Postman", country: "India" },
    { type: "gh", slug: "browserstack", company: "BrowserStack", country: "India" },
    { type: "gh", slug: "phonepe", company: "PhonePe", country: "India" },
    { type: "gh", slug: "groww", company: "Groww", country: "India" },
    { type: "lever", slug: "meesho", company: "Meesho", country: "India" },
    { type: "lever", slug: "zepto", company: "Zepto", country: "India" }
  ];

  async function fetchBoard(b) {
    try {
      if (b.type === "gh") {
        const r = await fetch(`https://greenhouse.io{b.slug}/jobs`);
        if (!r.ok) return [];
        const d = await r.json();
        return (d.jobs || []).slice(0, 15).map(j => {
          const loc = j.location?.name || b.country;
          const isInd = b.country === "India" || /\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|chennai)\b/i.test(loc);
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
      }
      if (b.type === "lever") {
        const r = await fetch(`https://lever.co{b.slug}?mode=json`);
        if (!r.ok) return [];
        const d = await r.json();
        return (Array.isArray(d) ? d : []).slice(0, 15).map(j => {
          const loc = j.categories?.location || b.country;
          const isInd = b.country === "India" || /\b(india|bengaluru|bangalore|hyderabad|mumbai|pune|delhi|noida|gurugram|chennai)\b/i.test(loc);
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
      }
    } catch (_) {}
    return [];
  }

  async function pullRealTimeStream() {
    const batches = await Promise.all(LIVE_BOARDS.map(fetchBoard));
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

  setTimeout(pullRealTimeStream, 2000);
  setInterval(pullRealTimeStream, 45000);
})();
