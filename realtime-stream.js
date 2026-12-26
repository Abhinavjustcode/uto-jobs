(function () {
  const s = String.fromCharCode(47);
  const API_COMMIT = "https:" + s + s + "github.com" + s + "repos" + s + "Abhinavjustcode" + s + "uto-jobs" + s + "commits" + s + "main";
  const RAW_BASE   = "https:" + s + s + "githubusercontent.com" + s + "Abhinavjustcode" + s + "uto-jobs";
  const GH_API     = "https:" + s + s + "boards-api.greenhouse.io" + s + "v1" + s + "boards" + s;
  const ASH_API    = "https:" + s + s + "ashbyhq.com" + s + "posting-api" + s + "job-board" + s;
  const ROK_API    = "https:" + s + s + "remoteok.com" + s + "api";
  const HIM_API    = "https:" + s + s + "himalayas.app" + s + "jobs" + s + "api?limit=30";

  async function timedJson(url, ms) {
    const ctrl = new AbortController();
    const tid = setTimeout(() => ctrl.abort(), ms);
    try {
      const r = await fetch(url, { cache: "no-store", signal: ctrl.signal });
      clearTimeout(tid);
      if (!r.ok) return null;
      return await r.json();
    } catch (e) {
      clearTimeout(tid);
      return null;
    }
  }

  window.fetchZeroLagLive = async function (nowIso) {
    const feeds = [
      ["GH", "databricks", GH_API + "databricks/jobs"],
      ["GH", "stripe", GH_API + "stripe/jobs"],
      ["GH", "anthropic", GH_API + "anthropic/jobs"],
      ["GH", "razorpay", GH_API + "razorpay/jobs"],
      ["GH", "cloudflare", GH_API + "cloudflare/jobs"],
      ["GH", "gitlab", GH_API + "gitlab/jobs"],
      ["GH", "swiggy", GH_API + "swiggy/jobs"],
      ["ASH", "openai", ASH_API + "openai"],
      ["ASH", "perplexity", ASH_API + "perplexity"],
      ["ASH", "linear", ASH_API + "linear"],
      ["ROK", "remoteok", ROK_API],
      ["HIM", "himalayas", HIM_API]
    ];
    const live = [];
    await Promise.allSettled(feeds.map(async ([t, slug, u]) => {
      const d = await timedJson(u, 3500);
      if (!d) return;
      if (t === "GH") {
        (d.jobs || []).slice(0, 15).forEach((j) => {
          const loc = (j.location && j.location.name) || "Remote";
          live.push({
            id: "zl-gh-" + j.id,
            title: j.title,
            company: slug[0].toUpperCase() + slug.slice(1),
            location: loc,
            country: /india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|noida/i.test(loc) ? "India" : "Global",
            remote: /remote/i.test(loc),
            level: /senior|staff|lead/i.test(j.title) ? "senior" : (/intern/i.test(j.title) ? "intern" : "mid"),
            category: "Engineering",
            source: "Greenhouse Live",
            url: j.absolute_url,
            posted: j.updated_at || nowIso,
            discovered_at: j.updated_at || nowIso
          });
        });
      } else if (t === "ASH") {
        (d.jobs || []).slice(0, 12).forEach((j) => {
          live.push({
            id: "zl-ash-" + j.id,
            title: j.title,
            company: slug[0].toUpperCase() + slug.slice(1),
            location: j.location || "Remote",
            country: j.isRemote ? "Remote" : "Global",
            remote: !!j.isRemote,
            level: /senior/i.test(j.title) ? "senior" : "mid",
            category: j.department || "Engineering",
            source: "Ashby Live",
            url: j.jobUrl,
            posted: j.publishedAt || nowIso,
            discovered_at: j.publishedAt || nowIso
          });
        });
      } else if (t === "ROK" && Array.isArray(d)) {
        d.slice(1, 20).forEach((j) => {
          if (j && j.url) {
            live.push({
              id: "zl-rok-" + j.id,
              title: j.position,
              company: j.company,
              location: j.location || "Remote",
              country: "Remote",
              remote: true,
              level: /senior/i.test(j.position) ? "senior" : "mid",
              category: "Engineering",
              source: "RemoteOK Live",
              url: j.url,
              posted: j.date || nowIso,
              discovered_at: j.date || nowIso
            });
          }
        });
      } else if (t === "HIM" && Array.isArray(d.jobs)) {
        d.jobs.slice(0, 15).forEach((j) => {
          if (j && j.applicationLink) {
            live.push({
              id: "zl-him-" + (j.guid || j.applicationLink),
              title: j.title,
              company: j.companyName,
              location: "Remote",
              country: "Remote",
              remote: true,
              level: "mid",
              category: "Engineering",
              source: "Himalayas Live",
              url: j.applicationLink,
              posted: nowIso,
              discovered_at: nowIso
            });
          }
        });
      }
    }));
    return live;
  };

  window.fetchLatestJobsJson = async function () {
    let sha = "main";
    const meta = await timedJson(API_COMMIT + "?t=" + Date.now(), 2500);
    if (meta && meta.sha) sha = meta.sha;
    for (const url of [RAW_BASE + s + sha + s + "jobs.json", RAW_BASE + s + "main" + s + "jobs.json", "." + s + "jobs.json"]) {
      const data = await timedJson(url + "?t=" + Date.now(), 6500);
      if (data) return data;
    }
    return null;
  };
})();
