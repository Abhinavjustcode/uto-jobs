/* UTO Jobs personalization: no-login profile, "Meri Feed" ranking and
   Hinglish natural-language search. Plain client-side JS, no libraries,
   no API calls. Profile lives only in this browser's localStorage.
   Exposes window.UTO_P for index.html; onboarding UI is built here and
   talks back via a "uto-profile" CustomEvent on document. */
(function () {
  "use strict";

  var PROFILE_KEY = "uto_profile_v1";
  var DISMISS_KEY = "uto_onboard_dismissed_v1";

  /* ---- role / skill dictionary: label + title keywords & synonyms ---- */
  var ROLES = [
    { id: "sql", label: "SQL Developer", kw: ["sql", "mysql", "postgres", "postgresql", "pl/sql", "database developer", "database engineer"] },
    { id: "python", label: "Python Engineer", kw: ["python", "django", "flask", "fastapi"] },
    { id: "data-analyst", label: "Data Analyst", kw: ["data analyst", "business analyst", "data analytics", "analytics analyst", "mis analyst", "power bi", "tableau"] },
    { id: "data-science", label: "Data Science", kw: ["data scientist", "data science", "statistician"] },
    { id: "frontend", label: "Frontend", kw: ["frontend", "front-end", "front end", "ui developer", "web developer", "angular", "vue"] },
    { id: "backend", label: "Backend", kw: ["backend", "back-end", "back end", "node.js", "nodejs", "spring boot", "api developer", "golang", "ruby on rails"] },
    { id: "fullstack", label: "Full Stack", kw: ["full stack", "full-stack", "fullstack", "mern", "mean stack"] },
    { id: "java", label: "Java", kw: ["java developer", "java engineer", "java", "spring"] },
    { id: "react", label: "React", kw: ["react", "reactjs", "react.js", "next.js", "nextjs"] },
    { id: "javascript", label: "JavaScript", kw: ["javascript", "typescript"] },
    { id: "marketing", label: "Marketing", kw: ["marketing", "seo", "digital marketing", "social media", "performance marketing", "growth marketer", "content marketing", "brand"] },
    { id: "mba", label: "MBA roles", kw: ["mba", "management trainee", "business development", "strategy analyst", "operations executive", "bdm"] },
    { id: "hr", label: "HR", kw: ["human resources", "hr executive", "hr intern", "hr manager", "hr generalist", "recruiter", "talent acquisition", "hr"] },
    { id: "product", label: "Product", kw: ["product manager", "product analyst", "associate product", "product intern", "product owner", "apm"] },
    { id: "uiux", label: "UI/UX", kw: ["ui/ux", "ux designer", "ui designer", "product designer", "ux/ui", "figma", "visual designer", "graphic designer"] },
    { id: "devops", label: "DevOps / Cloud", kw: ["devops", "site reliability", "sre", "cloud engineer", "kubernetes", "platform engineer", "aws engineer", "infrastructure engineer"] },
    { id: "aiml", label: "AI / ML", kw: ["ai engineer", "ml engineer", "machine learning", "artificial intelligence", "genai", "generative ai", "llm", "deep learning", "nlp engineer", "computer vision", "ai/ml", "prompt engineer"] },
    { id: "excel", label: "Excel / MIS", kw: ["excel", "mis executive", "google sheets", "data entry", "back office"] }
  ];

  var EXPS = [
    { id: "intern", label: "Internship chahiye" },
    { id: "fresher", label: "Fresher · no experience" },
    { id: "0-2", label: "0–2 yrs experience" },
    { id: "experienced", label: "Experienced" }
  ];

  var LOCS = [
    { id: "remote", label: "Remote · ghar baithe", kw: ["remote", "work from home", "wfh"] },
    { id: "bangalore", label: "Bangalore", kw: ["bangalore", "bengaluru"] },
    { id: "delhi-ncr", label: "Delhi NCR", kw: ["delhi", "noida", "gurugram", "gurgaon", "ghaziabad", "faridabad"] },
    { id: "mumbai", label: "Mumbai", kw: ["mumbai", "navi mumbai", "thane"] },
    { id: "pune", label: "Pune", kw: ["pune"] },
    { id: "hyderabad", label: "Hyderabad", kw: ["hyderabad"] },
    { id: "chennai", label: "Chennai", kw: ["chennai"] },
    { id: "india", label: "India · kahin bhi", kw: ["india"] }
  ];

  var ROLE_BY_ID = {}, LOC_BY_ID = {}, EXP_LABEL = {};
  ROLES.forEach(function (r) { ROLE_BY_ID[r.id] = r; });
  LOCS.forEach(function (l) { LOC_BY_ID[l.id] = l; });
  EXPS.forEach(function (e) { EXP_LABEL[e.id] = e.label; });

  function escRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
  // Word-ish boundary that also works for "node.js", "ui/ux", "pl/sql".
  function kwRe(kw) { return new RegExp("(^|[^a-z0-9])" + escRe(kw) + "([^a-z0-9]|$)", "i"); }
  ROLES.forEach(function (r) { r._res = r.kw.map(kwRe); });
  LOCS.forEach(function (l) { l._res = l.kw.map(kwRe); });

  var INTERN_RE = /\b(intern|interns|internship|trainee|apprentice(ship)?)\b/i;
  var SENIOR_RE = /\b(senior|sr\.?|staff|principal|lead|manager|architect|director|head|vp|chief)\b/i;
  var JUNIOR_RE = /\b(junior|jr\.?|associate|entry[- ]level|fresher|graduate|trainee)\b/i;

  /* ---- profile storage ---- */
  function loadProfile() {
    try {
      var p = JSON.parse(localStorage.getItem(PROFILE_KEY) || "null");
      if (p && (p.roles && p.roles.length || p.exp || p.locs && p.locs.length || p.city || p.mode)) return p;
    } catch (e) {}
    return null;
  }
  function saveProfile(p) {
    try { localStorage.setItem(PROFILE_KEY, JSON.stringify(p)); } catch (e) {}
  }
  function clearProfile() {
    try { localStorage.removeItem(PROFILE_KEY); } catch (e) {}
  }

  /* ---- per-job precompute (once per job object; ~12k jobs stays fast) ---- */
  function prepare(j) {
    if (j._hay) return j;
    var title = String(j.title || "").toLowerCase();
    j._title = title;
    j._src = ((j.source || "") + " " + ((j.sources || []).join(" "))).toLowerCase();
    j._hay = (title + " " + (j.company || "") + " " + (j.location || "") + " " +
      (j.category || "") + " " + (j.ai_track || "") + " " + j._src + " " +
      ((j.tags || []).join(" ")) + " " + ((j.skills || []).join(" ")) +
      (j.remote ? " remote" : "")).toLowerCase();
    j._intern = j.level === "intern" || INTERN_RE.test(title);
    j._senior = j.level === "senior" || j.level === "staff" || SENIOR_RE.test(title);
    j._junior = j.level === "entry" || JUNIOR_RE.test(title);
    var t = Date.parse(j.posted || "") || Date.parse(j.first_seen || j.discovered_at || "") || 0;
    j._ts = t;
    return j;
  }
  function prepareAll(list) { for (var i = 0; i < list.length; i++) prepare(list[i]); }

  function freshness(j, now) {
    prepare(j);
    if (!j._ts) return "";
    var mins = Math.max(0, (now - j._ts) / 60000);
    if (mins < 60) return "⚡ Just now";
    if (mins < 24 * 60) return "⚡ " + Math.floor(mins / 60) + "h ago";
    if (mins < 48 * 60) return "Yesterday";
    return "";
  }

  /* Score a job for a profile {roles, exp, locs}.
     Returns {score, core, reasons[]}. core = real relevance (role or
     internship match); recency/location only boost, never qualify alone. */
  function scoreJob(j, profile, now) {
    prepare(j);
    var score = 0, core = 0, roleCore = 0, reasons = [];
    var roles = profile.roles || [], locs = profile.locs || [], exp = profile.exp || "";

    for (var i = 0; i < roles.length; i++) {
      var r = ROLE_BY_ID[roles[i]];
      if (!r) continue;
      var inTitle = false, inHay = false;
      for (var k = 0; k < r._res.length; k++) {
        if (r._res[k].test(j._title)) { inTitle = true; break; }
        if (r._res[k].test(j._hay)) inHay = true;
      }
      if (inTitle) { score += 50; core += 50; roleCore += 50; reasons.push(r.label.split(" ")[0] + " match"); }
      else if (inHay) { score += 22; core += 22; roleCore += 22; reasons.push(r.label.split(" ")[0] + " match"); }
    }

    if (exp === "intern") {
      if (j._intern) { score += 60; core += 60; reasons.push("Internship"); }
      else if (j._junior) score += 18;
      if (j._senior) score -= 80;
    } else if (exp === "fresher") {
      if (j._intern) { score += 45; core += 30; reasons.push("Internship"); }
      if (j._junior) { score += 38; core += 20; reasons.push("Fresher-friendly"); }
      if (j._senior) score -= 75;
      else if (j.level === "mid") score -= 15;
    } else if (exp === "0-2") {
      if (j._junior) { score += 34; core += 20; reasons.push("0–2 yrs friendly"); }
      if (j._intern) score += 8;
      if (j._senior) score -= 55;
    } else if (exp === "experienced") {
      if (j._senior || j.level === "mid") { score += 24; core += 20; }
      if (j._intern) score -= 45;
    }

    for (var m = 0; m < locs.length; m++) {
      var l = LOC_BY_ID[locs[m]];
      if (!l) continue;
      var hit = false;
      if (l.id === "remote") hit = !!j.remote || /remote|work from home/.test(j._hay);
      else if (l.id === "india") hit = j.country === "India";
      else { for (var n = 0; n < l._res.length; n++) if (l._res[n].test(j._hay)) { hit = true; break; } }
      if (hit) { score += l.id === "india" ? 14 : 30; if (!roles.length && !exp) core += 10; reasons.push(l.label.split(" ·")[0]); }
      else if (l.id !== "india") score -= 8;
    }

    try {
      if (profile.city) {
        var place = lookupPlace(profile.city);
        if (place) {
          var where = jobInPlace(j, place);
          if (where === "city") { score += 35; if (!roles.length && !exp) core += 10; reasons.push(place.name); }
          else if (where === "state") { score += 16; reasons.push(place.state); }
          else if (jobInHub(j, place.hub)) { score += 10; reasons.push(HUB_LABEL[place.hub] || place.hub); }
          else if (workMode(j) === "remote") score += 6;
        }
      }
      if (profile.mode) {
        var wm = workMode(j);
        if (wm === profile.mode) { score += 25; reasons.push(wm === "remote" ? "Remote" : wm === "hybrid" ? "Hybrid" : "On-site"); }
        else if (wm) score -= 8;
        else if (profile.mode === "onsite" && j.country === "India") score += 8;
      }
    } catch (e) {}

    if (j._ts) {
      var hrs = (now - j._ts) / 3600000;
      score += hrs < 1 ? 30 : hrs < 6 ? 24 : hrs < 24 ? 18 : hrs < 72 ? 10 : hrs < 168 ? 5 : 0;
      var f = freshness(j, now);
      if (f) reasons.push(f.replace("⚡ ", ""));
    }
    if (j.direct_ats) score += 4;
    if ((exp === "intern" || exp === "fresher") && j.country === "India") score += 8;

    // If roles were picked, a role match is required to qualify at all —
    // internship/location boosts rank within matches, never substitute.
    return { score: score, core: roles.length ? roleCore : core, reasons: reasons.slice(0, 4) };
  }

  /* ---- natural-language / Hinglish query parsing ---- */
  var STOP = ("mujhe mujhko mera meri mere mein me main sirf bas chahiye chahie chaiye hai hain ho " +
    "aata aati ata aate karna karni kar do doon dunga liye ke ka ki ko se aur ya bhi nahi nahin " +
    "naukri naukari job jobs kaam work role roles opening openings vacancy vacancies hiring " +
    "dhundh raha rahi hu hun hoon please pls koi kuch achhi accha best latest new fresh " +
    "the a an for in at of to and or i me my want need looking look find show give get with " +
    "developer engineer experience years year saal yrs yr " +
    "wala wali wale type based related wala").split(/\s+/);
  var STOP_SET = {};
  STOP.forEach(function (w) { STOP_SET[w] = 1; });
  var HINGLISH = /\b(mujhe|chahiye|chaiye|aata hai|aati hai|naukri|naukari|ghar baithe|sirf|bina experience|experience nahi|saal|kahin bhi|dhundh)\b/i;

  // phrase -> intent, longest phrases first so they win over single words
  var PHRASES = [
    ["ghar baithe", "loc", "remote"], ["work from home", "loc", "remote"], ["wfh", "loc", "remote"],
    ["bina experience", "exp", "fresher"], ["no experience", "exp", "fresher"],
    ["experience nahi hai", "exp", "fresher"], ["experience nahi", "exp", "fresher"],
    ["entry level", "exp", "fresher"], ["entry-level", "exp", "fresher"],
    ["delhi ncr", "loc", "delhi-ncr"], ["kahin bhi", "loc", "india"],
    ["data analyst", "role", "data-analyst"], ["data scientist", "role", "data-science"],
    ["data science", "role", "data-science"], ["full stack", "role", "fullstack"],
    ["full-stack", "role", "fullstack"], ["front end", "role", "frontend"],
    ["back end", "role", "backend"], ["machine learning", "role", "aiml"],
    ["artificial intelligence", "role", "aiml"], ["digital marketing", "role", "marketing"],
    ["human resources", "role", "hr"], ["product manager", "role", "product"],
    ["ui/ux", "role", "uiux"], ["ui ux", "role", "uiux"], ["ux designer", "role", "uiux"],
    ["power bi", "role", "data-analyst"], ["spring boot", "role", "java"]
  ];
  var WORD_ROLE = {
    sql: "sql", mysql: "sql", postgres: "sql", postgresql: "sql",
    python: "python", django: "python", flask: "python",
    frontend: "frontend", "front-end": "frontend", angular: "frontend", vue: "frontend",
    backend: "backend", "back-end": "backend", nodejs: "backend", node: "backend", golang: "backend",
    fullstack: "fullstack", mern: "fullstack",
    java: "java", spring: "java",
    react: "react", reactjs: "react", nextjs: "react",
    javascript: "javascript", typescript: "javascript", js: "javascript",
    marketing: "marketing", seo: "marketing", mba: "mba",
    hr: "hr", recruiter: "hr", recruitment: "hr",
    product: "product", apm: "product",
    ux: "uiux", ui: "uiux", figma: "uiux", design: "uiux", designer: "uiux",
    devops: "devops", aws: "devops", cloud: "devops", sre: "devops", kubernetes: "devops",
    ai: "aiml", ml: "aiml", genai: "aiml", llm: "aiml",
    excel: "excel", mis: "excel", analyst: "data-analyst", analytics: "data-analyst", tableau: "data-analyst"
  };
  var WORD_LOC = {
    remote: "remote", bangalore: "bangalore", bengaluru: "bangalore", blr: "bangalore",
    delhi: "delhi-ncr", noida: "delhi-ncr", gurgaon: "delhi-ncr", gurugram: "delhi-ncr",
    mumbai: "mumbai", bombay: "mumbai", pune: "pune", hyderabad: "hyderabad", hyd: "hyderabad",
    chennai: "chennai", madras: "chennai", india: "india", bharat: "india"
  };
  var WORD_EXP = {
    internship: "intern", intern: "intern", internships: "intern", trainee: "intern",
    fresher: "fresher", freshers: "fresher",
    experienced: "experienced", senior: "experienced"
  };

  function parseQuery(raw) {
    var text = " " + String(raw || "").toLowerCase().replace(/[,!?;()"]/g, " ").replace(/\s+/g, " ") + " ";
    var roles = [], locs = [], exp = "", used = [];
    function add(list, v) { if (list.indexOf(v) < 0) list.push(v); }

    var yrs = text.match(/(\d+)\s*(?:-|to)?\s*(\d+)?\s*(saal|years?|yrs?)\b/);
    if (yrs) { exp = (parseInt(yrs[2] || yrs[1], 10) <= 2) ? "0-2" : "experienced"; used.push(yrs[0].trim()); text = text.replace(yrs[0], " "); }

    PHRASES.forEach(function (p) {
      if (text.indexOf(" " + p[0] + " ") >= 0 || text.indexOf(" " + p[0] + ",") >= 0) {
        if (p[1] === "role") add(roles, p[2]);
        else if (p[1] === "loc") add(locs, p[2]);
        else if (!exp) exp = p[2];
        used.push(p[0]);
        text = text.split(p[0]).join(" ");
      }
    });

    var keywords = [];
    text.trim().split(/\s+/).forEach(function (w) {
      if (!w || STOP_SET[w]) return;
      if (WORD_ROLE[w]) { add(roles, WORD_ROLE[w]); used.push(w); }
      else if (WORD_LOC[w]) { add(locs, WORD_LOC[w]); used.push(w); }
      else if (WORD_EXP[w]) { if (!exp) exp = WORD_EXP[w]; used.push(w); }
      else if (/^\d+$/.test(w)) { /* stray number, ignore */ }
      else keywords.push(w);
    });

    // Gazetteer: any Indian city/district/state in the sentence.
    var city = null;
    try {
      var padded = " " + text.trim() + " ";
      var best = "";
      PLACES.forEach(function (place, name) {
        if (name.length > best.length && name.length >= 4 && padded.indexOf(" " + name + " ") >= 0) { best = name; city = place; }
      });
      if (city) {
        keywords = keywords.filter(function (k) { return best.indexOf(k) < 0; });
        if (LOC_BY_ID[city.hub] && locs.indexOf(city.hub) < 0 && city.name.toLowerCase() !== (HUB_LABEL[city.hub] || "").toLowerCase()) {
          // hub stays a ranking hint via city scoring, not a hard loc chip
        }
      }
    } catch (e) { city = null; }

    var signals = roles.length + locs.length + (exp ? 1 : 0) + (city ? 1 : 0);
    var isSmart = signals > 0 && (HINGLISH.test(raw || "") || signals >= 2 || !!exp);
    var chips = roles.map(function (id) { return ROLE_BY_ID[id].label; })
      .concat(exp ? [EXP_LABEL[exp]] : [])
      .concat(locs.map(function (id) { return LOC_BY_ID[id].label.split(" ·")[0]; }))
      .concat(city && !locs.length ? [city.name] : [])
      .concat(keywords.map(function (k) { return "“" + k + "”"; }));
    return { roles: roles, exp: exp, locs: locs, city: city ? city.name : "", keywords: keywords, chips: chips, isSmart: isSmart };
  }

  /* ---- loud relative time, Hinglish ---- */
  function relTime(ts, isPosted, now) {
    if (!ts) return { text: "", cls: "old" };
    var mins = Math.max(0, Math.floor((now - ts) / 60000));
    var core, cls;
    if (mins < 1) { core = "abhi-abhi"; cls = "hot"; }
    else if (mins < 60) { core = mins + " min pehle"; cls = "hot"; }
    else if (mins < 24 * 60) { var h = Math.floor(mins / 60); core = h + (h === 1 ? " ghanta pehle" : " ghante pehle"); cls = "today"; }
    else if (mins < 48 * 60) { core = "kal"; cls = "warm"; }
    else if (mins < 30 * 24 * 60) { core = Math.floor(mins / 1440) + " din pehle"; cls = mins < 72 * 60 ? "warm" : "old"; }
    else { core = Math.floor(mins / 43200) + " mahine pehle"; cls = "old"; }
    // Honest label when we only know when UTO first saw it, not posting time.
    return { text: isPosted ? core : "UTO par " + core + " aayi", cls: cls };
  }

  /* ---- approximate salary (heuristic, always labelled approx) ---- */
  // [intern stipend kINR/mo, fresher LPA, mid LPA, senior LPA] ranges.
  var PAY_TABLE = {
    aiml:    [[15, 40], [4, 8],   [10, 22], [25, 55]],
    data:    [[15, 35], [3, 6],   [7, 15],  [18, 35]],
    sde:     [[15, 40], [3.5, 7], [8, 18],  [20, 45]],
    product: [[20, 50], [5, 9],   [12, 25], [28, 55]],
    design:  [[10, 25], [3, 5.5], [6, 12],  [14, 28]],
    mba:     [[15, 40], [4, 8],   [8, 16],  [18, 40]],
    marketing:[[8, 20], [2.5, 4.5],[5, 10],  [12, 25]],
    sales:   [[10, 20], [2.5, 5], [5, 10],  [12, 28]],
    hr:      [[8, 15],  [2.5, 4], [4, 8],   [10, 20]],
    other:   [[8, 20],  [2.5, 4.5],[4, 8],   [10, 20]]
  };
  function payFamily(j) {
    var t = j._title;
    if (/machine learning|artificial intelligence|\bai\b|\bml\b|genai|llm|deep learning/.test(t)) return "aiml";
    if (/data (analyst|scientist|engineer|science)|analytics|business analyst|\bsql\b|power bi|tableau/.test(t)) return "data";
    if (/product (manager|analyst|owner|intern)|associate product|\bapm\b/.test(t)) return "product";
    if (/designer|ui\/ux|\bux\b|\bui\b|figma/.test(t)) return "design";
    if (/human resources|\bhr\b|recruiter|talent acquisition/.test(t)) return "hr";
    if (/marketing|\bseo\b|social media|growth|brand|content/.test(t)) return "marketing";
    if (/\bmba\b|management trainee|business development|strategy|operations/.test(t)) return "mba";
    if (/sales|account executive|business development representative|\bbdr\b|\bsdr\b/.test(t)) return "sales";
    if (/engineer|developer|software|frontend|backend|full.?stack|devops|programmer|sde|architect|python|java|react/.test(t)) return "sde";
    return "other";
  }
  function fmtLpa(n) { return (Math.round(n * 2) / 2).toString().replace(/\.0$/, ""); }
  // Returns {label, midMonthly} — midMonthly in INR for sorting.
  // Real stated salary is returned as-is (approx:false); estimates are
  // always "≈ ... (approx)" so they can never read as company-stated.
  function salaryInfo(j) {
    if (j._sal) return j._sal;
    prepare(j);
    var out;
    var s = j.salary;
    if (s && s.min) {
      var perMonth = { yearly: 1 / 12, monthly: 1, weekly: 4.33, daily: 22, hourly: 176 }[s.period] || 1;
      var fx = s.currency === "INR" ? 1 : 83;
      out = { label: null, midMonthly: ((s.min + s.max) / 2) * perMonth * fx, approx: false };
    } else if (j.pay === "unpaid" || /\bunpaid\b/i.test(j._title)) {
      out = { label: "Unpaid", midMonthly: 0, approx: false };
    } else {
      var lvl = j._intern ? 0 : j._senior ? 3 : j._junior ? 1 : 2;
      var range = PAY_TABLE[payFamily(j)][lvl].slice();
      var tier1 = /bangalore|bengaluru|mumbai|delhi|noida|gurugram|gurgaon|hyderabad|pune|chennai/.test(j._hay);
      var mult = tier1 ? 1.15 : j.remote ? 1.05 : 1;
      range = range.map(function (n) { return n * mult; });
      var india = j.country === "India" || /india/.test(j._hay);
      var label, midMonthly;
      if (lvl === 0) {
        if (india) { label = "≈ ₹" + Math.round(range[0]) + "–" + Math.round(range[1]) + "k/month stipend (approx)"; midMonthly = (range[0] + range[1]) / 2 * 1000; }
        else { label = "≈ $" + Math.round(range[0] * 25) + "–" + Math.round(range[1] * 25) + "/month stipend (approx)"; midMonthly = (range[0] + range[1]) / 2 * 25 * 83; }
      } else if (india) {
        label = "≈ ₹" + fmtLpa(range[0]) + "–" + fmtLpa(range[1]) + " LPA (approx)";
        midMonthly = (range[0] + range[1]) / 2 * 100000 / 12;
      } else {
        label = "≈ $" + Math.round(range[0] * 4.5) + "–" + Math.round(range[1] * 4.5) + "k/yr (approx)";
        midMonthly = (range[0] + range[1]) / 2 * 4.5 * 1000 * 83 / 12;
      }
      out = { label: label, midMonthly: midMonthly, approx: true };
    }
    j._sal = out;
    return out;
  }

  function profileSummary(p) {
    if (!p) return [];
    return (p.roles || []).map(function (id) { return ROLE_BY_ID[id] ? ROLE_BY_ID[id].label : id; })
      .concat(p.exp ? [EXP_LABEL[p.exp]] : [])
      .concat((p.locs || []).map(function (id) { return LOC_BY_ID[id] ? LOC_BY_ID[id].label.split(" ·")[0] : id; }))
      .concat(p.city ? ["📍 " + p.city] : [])
      .concat(p.mode ? [p.mode === "remote" ? "Remote" : p.mode === "hybrid" ? "Hybrid" : "On-site"] : []);
  }

  /* ---- skills dictionary + extraction ---- */
  var SKILLS = ["SQL","Python","Java","JavaScript","TypeScript","React","Angular","Vue","Node.js","HTML","CSS","Excel","Power BI","Tableau","Pandas","NumPy","Machine Learning","GenAI","AWS","Azure","GCP","Docker","Kubernetes","Git","Linux","Spring Boot","Django","Flask","PHP","Laravel",".NET","C++","C#","Golang","Android","iOS","Flutter","React Native","Figma","SEO","Google Ads","Content Writing","Copywriting","Tally","GST","Accounting","Salesforce","CRM","Recruitment","Payroll","Data Analysis","Statistics","Spark","Hadoop","MongoDB","PostgreSQL","MySQL","Redis","GraphQL","REST API","Selenium","QA Testing","DevOps","WordPress","Shopify","Canva","Video Editing","Photoshop","Illustrator","AutoCAD","Embedded","Cybersecurity","Networking","Communication","English","Hindi","Sales","Digital Marketing","Social Media","Project Management","Agile","Scrum"];
  var SKILL_RES = SKILLS.map(function (s) { return { name: s, re: kwRe(s.toLowerCase()) }; });
  var ROLE_SKILLS = {
    sql:["SQL","MySQL","PostgreSQL"], python:["Python","Django","Flask"], "data-analyst":["SQL","Excel","Data Analysis","Power BI","Tableau"],
    "data-science":["Python","Machine Learning","Statistics","Pandas","SQL"], frontend:["HTML","CSS","JavaScript","React"],
    backend:["Node.js","REST API","SQL","Java"], fullstack:["JavaScript","React","Node.js","SQL"], java:["Java","Spring Boot","SQL"],
    react:["React","JavaScript","HTML","CSS"], javascript:["JavaScript","HTML","CSS"], marketing:["SEO","Digital Marketing","Social Media","Google Ads","Content Writing"],
    mba:["Excel","Communication","Project Management","Sales"], hr:["Recruitment","Payroll","Communication","Excel"],
    product:["Data Analysis","Communication","Agile","SQL"], uiux:["Figma","Photoshop","Illustrator"],
    devops:["AWS","Docker","Kubernetes","Linux","DevOps"], aiml:["Python","Machine Learning","GenAI","Data Analysis"], excel:["Excel","Data Analysis","Accounting"]
  };
  // Title-implied typical skills, used only to top up sparse extraction and
  // flagged via j._skillsDerived so the UI can label them as andaaza.
  var PHRASE_SKILLS = [
    [/front[- ]?end|ui developer/, ["HTML", "CSS", "JavaScript"]],
    [/back[- ]?end/, ["REST API", "SQL"]],
    [/full[- ]?stack/, ["JavaScript", "SQL", "REST API"]],
    [/web developer/, ["HTML", "CSS", "JavaScript"]],
    [/software (engineer|developer)|sde\b/, ["Software Development", "Git"]],
    [/data (analyst|analytics)/, ["SQL", "Excel", "Data Analysis"]],
    [/business analyst/, ["Excel", "SQL", "Data Analysis"]],
    [/data (scientist|science)/, ["Python", "Machine Learning", "Statistics"]],
    [/devops|site reliability/, ["AWS", "Docker", "Linux"]],
    [/android/, ["Android"]], [/ios/, ["iOS"]],
    [/graphic designer/, ["Photoshop", "Illustrator", "Canva"]],
    [/ui\/ux|ux designer|ui designer|product designer/, ["Figma"]],
    [/content (writer|writing)/, ["Content Writing", "English"]],
    [/digital marketing|marketing/, ["Digital Marketing", "Social Media", "SEO"]],
    [/accountant|accounts|finance/, ["Accounting", "Tally", "Excel"]],
    [/human resources|\bhr\b|recruit/, ["Recruitment", "Communication"]],
    [/customer (support|success|service)/, ["Communication", "CRM"]],
    [/sales|business development/, ["Sales", "Communication", "CRM"]],
    [/operations/, ["Operations", "Excel"]],
    [/teacher|tutor|faculty/, ["Communication", "English"]],
    [/data entry|back office|mis\b/, ["Excel", "Data Analysis"]],
    [/product (manager|analyst)/, ["Data Analysis", "Communication", "Agile"]]
  ];
  function extractSkills(j) {
    if (j._skills) return j._skills;
    prepare(j);
    var found = [], seen = {};
    (j.skills || []).forEach(function (s) { if (!seen[s]) { seen[s] = 1; found.push(s); } });
    var text = j._title + " " + ((j.tags || []).join(" ").toLowerCase()) + " " + (j.category || "").toLowerCase();
    SKILL_RES.forEach(function (s) { if (!seen[s.name] && s.re.test(text)) { seen[s.name] = 1; found.push(s.name); } });
    if (found.length < 3) {
      for (var i = 0; i < PHRASE_SKILLS.length && found.length < 6; i++) {
        if (PHRASE_SKILLS[i][0].test(j._title)) {
          j._skillsDerived = true;
          PHRASE_SKILLS[i][1].forEach(function (s) { if (!seen[s] && found.length < 6) { seen[s] = 1; found.push(s); } });
        }
      }
    }
    j._skills = found;
    return found;
  }
  function userSkills(profile) {
    var set = {};
    ((profile && profile.roles) || []).forEach(function (r) { (ROLE_SKILLS[r] || []).forEach(function (s) { set[s] = 1; }); });
    return set;
  }

  /* ---- work mode: explicit signals only, never guessed loudly ---- */
  function workMode(j) {
    if (j._mode !== undefined) return j._mode;
    prepare(j);
    var t = j._title + " " + String(j.location || "").toLowerCase();
    var m = "";
    if (/hybrid/.test(t)) m = "hybrid";
    else if (j.remote || /remote|work from home|\bwfh\b/.test(t)) m = "remote";
    else if (/on-?site|in-?office|work from office|\bwfo\b/.test(t)) m = "onsite";
    j._mode = m;
    return m;
  }

  /* ---- all-India gazetteer: [state, nearest hub, cities/districts] ---- */
  var GAZ = [
    ["Andhra Pradesh","hyderabad","Visakhapatnam,Vijayawada,Guntur,Nellore,Tirupati,Kakinada,Rajahmundry,Anantapur,Kurnool,Kadapa,Eluru,Ongole,Chittoor,Srikakulam,Vizianagaram,Amaravati,Machilipatnam,Proddatur,Adoni,Madanapalle,Bhimavaram,Tadepalligudem,Nandyal,Chilakaluripet,Hindupur,Srikalahasti"],
    ["Arunachal Pradesh","guwahati","Itanagar,Naharlagun,Pasighat,Tawang,Ziro,Bomdila,Tezu,Namsai"],
    ["Assam","guwahati","Guwahati,Dibrugarh,Silchar,Jorhat,Nagaon,Tinsukia,Bongaigaon,Tezpur,Dhubri,Sivasagar,Goalpara,Barpeta,Diphu,Haflong,Karimganj,Lakhimpur,Dhemaji"],
    ["Bihar","patna","Patna,Gaya,Bhagalpur,Muzaffarpur,Darbhanga,Purnia,Ara,Begusarai,Katihar,Munger,Chhapra,Bihar Sharif,Saharsa,Sasaram,Hajipur,Siwan,Motihari,Nawada,Jamalpur,Buxar,Kishanganj,Samastipur,Vaishali"],
    ["Chhattisgarh","raipur","Raipur,Bhilai,Durg,Bilaspur,Korba,Rajnandgaon,Raigarh,Jagdalpur,Ambikapur,Dhamtari,Raj nandgaon"],
    ["Goa","mumbai","Panaji,Margao,Vasco da Gama,Mapusa,Ponda,Goa"],
    ["Gujarat","ahmedabad","Ahmedabad,Surat,Vadodara,Rajkot,Bhavnagar,Jamnagar,Gandhinagar,Junagadh,Anand,Nadiad,Morbi,Surendranagar,Bharuch,Valsad,Vapi,Mehsana,Bhuj,Porbandar,Godhra,Patan,Navsari,Veraval"],
    ["Haryana","delhi-ncr","Gurugram,Faridabad,Panchkula,Ambala,Yamunanagar,Rohtak,Hisar,Karnal,Sonipat,Panipat,Kurukshetra,Bhiwani,Sirsa,Bahadurgarh,Jind,Kaithal,Rewari,Palwal,Hansi,Fatehabad,Narnaul"],
    ["Himachal Pradesh","chandigarh","Shimla,Dharamshala,Solan,Mandi,Hamirpur,Una,Baddi,Kullu,Manali,Kangra,Palampur,Nahan"],
    ["Jharkhand","ranchi","Ranchi,Jamshedpur,Dhanbad,Bokaro,Deoghar,Hazaribagh,Giridih,Ramgarh,Medininagar,Chaibasa,Dumka"],
    ["Karnataka","bangalore","Bengaluru,Mysuru,Hubballi,Mangaluru,Belagavi,Davanagere,Ballari,Vijayapura,Shivamogga,Tumakuru,Raichur,Bidar,Hosapete,Gadag,Hassan,Udupi,Chitradurga,Kolar,Mandya,Chikkamagaluru,Kalaburagi,Bijapur,Dharwad,Koppal,Ranebennur"],
    ["Kerala","kochi","Kochi,Thiruvananthapuram,Kozhikode,Thrissur,Kollam,Palakkad,Alappuzha,Malappuram,Kannur,Kottayam,Kasaragod,Pathanamthitta,Wayanad,Ernakulam,Thalassery,Ponnani,Vatakara"],
    ["Madhya Pradesh","indore","Indore,Bhopal,Jabalpur,Gwalior,Ujjain,Sagar,Dewas,Satna,Ratlam,Rewa,Singrauli,Burhanpur,Khandwa,Bhind,Chhindwara,Guna,Shivpuri,Vidisha,Chhatarpur,Mandsaur,Neemuch"],
    ["Maharashtra","mumbai","Mumbai,Pune,Nagpur,Thane,Nashik,Kalyan,Dombivli,Vasai,Virar,Navi Mumbai,Solapur,Amravati,Nanded,Kolhapur,Akola,Latur,Dhule,Ahmednagar,Chandrapur,Parbhani,Jalgaon,Sangli,Malegaon,Aurangabad,Ichalkaranji,Bhusawal,Satara,Beed,Yavatmal,Kamptee,Gondia,Barshi"],
    ["Manipur","guwahati","Imphal,Thoubal,Bishnupur,Churachandpur"],
    ["Meghalaya","guwahati","Shillong,Tura,Jowai,Nongpoh"],
    ["Mizoram","guwahati","Aizawl,Lunglei,Champhai"],
    ["Nagaland","guwahati","Kohima,Dimapur,Mokokchung,Tuensang"],
    ["Odisha","bhubaneswar","Bhubaneswar,Cuttack,Rourkela,Brahmapur,Sambalpur,Puri,Balasore,Bhadrak,Baripada,Jharsuguda,Jeypore,Angul,Dhenkanal"],
    ["Punjab","chandigarh","Ludhiana,Amritsar,Jalandhar,Patiala,Bathinda,Mohali,Hoshiarpur,Batala,Pathankot,Moga,Abohar,Khanna,Phagwara,Muktsar,Barnala,Rajpura,Firozpur,Kapurthala,Sangrur"],
    ["Rajasthan","jaipur","Jaipur,Jodhpur,Kota,Bikaner,Ajmer,Udaipur,Bhilwara,Alwar,Bharatpur,Sikar,Pali,Sri Ganganagar,Kishangarh,Beawar,Hanumangarh,Dholpur,Tonk,Jhunjhunu,Nagaur,Churu"],
    ["Sikkim","kolkata","Gangtok,Namchi,Gyalshing,Mangan"],
    ["Tamil Nadu","chennai","Chennai,Coimbatore,Madurai,Tiruchirappalli,Salem,Tirunelveli,Tiruppur,Vellore,Erode,Thoothukkudi,Dindigul,Thanjavur,Karur,Kanchipuram,Cuddalore,Kumbakonam,Nagercoil,Hosur,Ranipet,Ambur,Pudukkottai,Virudhunagar"],
    ["Telangana","hyderabad","Hyderabad,Warangal,Nizamabad,Khammam,Karimnagar,Ramagundam,Mahbubnagar,Nalgonda,Adilabad,Suryapet,Miryalaguda,Siddipet,Mancherial,Jagtial"],
    ["Tripura","guwahati","Agartala,Dharmanagar,Kailashahar"],
    ["Uttar Pradesh","delhi-ncr","Lucknow,Kanpur,Agra,Varanasi,Meerut,Prayagraj,Ghaziabad,Noida,Greater Noida,Aligarh,Bareilly,Moradabad,Saharanpur,Gorakhpur,Firozabad,Jhansi,Muzaffarnagar,Mathura,Rampur,Shahjahanpur,Hapur,Etawah,Mirzapur,Bulandshahr,Sambhal,Amroha,Hardoi,Fatehpur,Rae Bareli,Orai,Sitapur,Bahraich,Modinagar,Unnao,Jaunpur,Lakhimpur,Hathras,Banda,Pilibhit,Barabanki,Khurja,Gonda,Mainpuri,Lalitpur,Etah,Deoria,Ghazipur,Sultanpur,Azamgarh,Bijnor,Basti,Chandausi,Akbarpur,Ballia,Ayodhya,Farrukhabad,Maunath Bhanjan"],
    ["Uttarakhand","delhi-ncr","Dehradun,Haridwar,Haldwani,Roorkee,Kashipur,Rudrapur,Rishikesh,Kotdwar,Pithoragarh,Almora,Nainital"],
    ["West Bengal","kolkata","Kolkata,Howrah,Durgapur,Asansol,Siliguri,Bardhaman,Malda,Baharampur,Habra,Kharagpur,Shantipur,Dankuni,Ranaghat,Haldia,Raiganj,Krishnanagar,Nabadwip,Medinipur,Jalpaiguri,Balurghat,Basirhat,Bankura,Chakdaha,Darjeeling,Alipurduar,Purulia,Cooch Behar"],
    ["Delhi","delhi-ncr","Delhi,New Delhi"],
    ["Chandigarh","chandigarh","Chandigarh"],
    ["Puducherry","chennai","Puducherry,Karaikal,Yanam,Mahe"],
    ["Jammu and Kashmir","delhi-ncr","Jammu,Srinagar,Anantnag,Baramulla,Sopore,Kathua,Udhampur"],
    ["Ladakh","delhi-ncr","Leh,Kargil"],
    ["Andaman and Nicobar","chennai","Port Blair"],
    ["Dadra and Nagar Haveli and Daman and Diu","mumbai","Daman,Diu,Silvassa"],
    ["Lakshadweep","kochi","Kavaratti"]
  ];
  var GAZ_ALIAS = { bangalore:"Bengaluru", gurgaon:"Gurugram", bombay:"Mumbai", madras:"Chennai", calcutta:"Kolkata",
    allahabad:"Prayagraj", banaras:"Varanasi", trivandrum:"Thiruvananthapuram", cochin:"Kochi", mysore:"Mysuru",
    hubli:"Hubballi", mangalore:"Mangaluru", belgaum:"Belagavi", gulbarga:"Kalaburagi", pondicherry:"Puducherry",
    baroda:"Vadodara", poona:"Pune", vizag:"Visakhapatnam", trichy:"Tiruchirappalli", calicut:"Kozhikode",
    quilon:"Kollam", alleppey:"Alappuzha", cannanore:"Kannur", nasik:"Nashik", tatanagar:"Jamshedpur",
    gauhati:"Guwahati", lakhnow:"Lucknow", cawnpore:"Kanpur", patliputra:"Patna", amdavad:"Ahmedabad",
    bijapur:"Vijayapura", shimoga:"Shivamogga", tumkur:"Tumakuru", bellary:"Ballari", trichur:"Thrissur",
    palghat:"Palakkad", tuticorin:"Thoothukkudi", tanjore:"Thanjavur", cuttack:"Cuttack", bhubaneshwar:"Bhubaneswar",
    indore:"Indore", dehradun:"Dehradun", "new delhi":"Delhi", ncr:"Delhi", blr:"Bengaluru", hyd:"Hyderabad" };
  var STATE_CODES = { mh:"Maharashtra", ka:"Karnataka", ts:"Telangana", tn:"Tamil Nadu", dl:"Delhi", kl:"Kerala",
    up:"Uttar Pradesh", hr:"Haryana", gj:"Gujarat", rj:"Rajasthan", wb:"West Bengal", mp:"Madhya Pradesh",
    pb:"Punjab", ap:"Andhra Pradesh", br:"Bihar", od:"Odisha", as:"Assam", jh:"Jharkhand", ct:"Chhattisgarh",
    uk:"Uttarakhand", hp:"Himachal Pradesh", ga:"Goa", jk:"Jammu and Kashmir" };
  var HUB_LABEL = { "delhi-ncr":"Delhi NCR", bangalore:"Bangalore", mumbai:"Mumbai", pune:"Pune", hyderabad:"Hyderabad",
    chennai:"Chennai", kolkata:"Kolkata", ahmedabad:"Ahmedabad", jaipur:"Jaipur", lucknow:"Lucknow", patna:"Patna",
    indore:"Indore", kochi:"Kochi", guwahati:"Guwahati", chandigarh:"Chandigarh", bhubaneswar:"Bhubaneswar",
    ranchi:"Ranchi", raipur:"Raipur" };
  var PLACES = new Map(); // lower name/alias -> {name,state,hub}
  GAZ.forEach(function (row) {
    row[2].split(",").forEach(function (city) {
      PLACES.set(city.toLowerCase(), { name: city, state: row[0], hub: row[1] });
    });
    PLACES.set(row[0].toLowerCase(), { name: row[0], state: row[0], hub: row[1] });
  });
  Object.keys(GAZ_ALIAS).forEach(function (a) {
    var target = PLACES.get(GAZ_ALIAS[a].toLowerCase());
    if (target) PLACES.set(a, target);
  });
  function lookupPlace(text) {
    var t = String(text || "").trim().toLowerCase();
    return PLACES.get(t) || null;
  }
  // Does a job sit in this place (city, its state, or state code in location)?
  function jobInPlace(j, place) {
    prepare(j);
    if (!place._re) {
      place._re = kwRe(place.name.toLowerCase());
      place._stateRe = kwRe(place.state.toLowerCase());
      var code = Object.keys(STATE_CODES).filter(function (c) { return STATE_CODES[c] === place.state; })[0];
      place._codeRe = code ? new RegExp("(^|[^a-z])" + code + "([^a-z]|$)") : null;
    }
    var loc = String(j.location || "").toLowerCase();
    if (place._re.test(j._hay)) return "city";
    if (place._stateRe.test(loc) || (place._codeRe && place._codeRe.test(loc))) return "state";
    return "";
  }
  function jobInHub(j, hub) {
    prepare(j);
    var l = LOC_BY_ID[hub];
    if (l) { for (var i = 0; i < l._res.length; i++) if (l._res[i].test(j._hay)) return true; return false; }
    var label = HUB_LABEL[hub];
    return label ? kwRe(label.toLowerCase()).test(j._hay) : false;
  }



  /* ---- geolocation: nearest Indian city, no external API ---- */
  // [city, lat, lon] — major hubs + state capitals + big job cities.
  var CITY_COORDS = [
    ["Delhi",28.61,77.21],["Noida",28.57,77.36],["Greater Noida",28.47,77.51],["Gurugram",28.46,77.03],
    ["Ghaziabad",28.67,77.45],["Faridabad",28.41,77.31],["Bengaluru",12.97,77.59],["Hyderabad",17.39,78.49],
    ["Mumbai",19.08,72.88],["Pune",18.52,73.86],["Chennai",13.08,80.27],["Kolkata",22.57,88.36],
    ["Ahmedabad",23.02,72.57],["Jaipur",26.91,75.79],["Lucknow",26.85,80.95],["Kanpur",26.45,80.33],
    ["Patna",25.59,85.14],["Indore",22.72,75.86],["Bhopal",23.26,77.41],["Nagpur",21.15,79.09],
    ["Surat",21.17,72.83],["Vadodara",22.31,73.18],["Coimbatore",11.02,76.96],["Kochi",9.93,76.27],
    ["Thiruvananthapuram",8.52,76.94],["Kozhikode",11.26,75.78],["Chandigarh",30.73,76.78],["Mohali",30.70,76.72],
    ["Ludhiana",30.90,75.86],["Amritsar",31.63,74.87],["Dehradun",30.32,78.03],["Haridwar",29.95,78.16],
    ["Meerut",28.98,77.71],["Agra",27.18,78.01],["Varanasi",25.32,82.99],["Prayagraj",25.44,81.85],
    ["Gorakhpur",26.76,83.37],["Bareilly",28.37,79.43],["Aligarh",27.88,78.09],["Moradabad",28.84,78.78],
    ["Bhubaneswar",20.30,85.82],["Cuttack",20.46,85.88],["Ranchi",23.34,85.31],["Jamshedpur",22.80,86.20],
    ["Dhanbad",23.80,86.43],["Raipur",21.25,81.63],["Bhilai",21.21,81.43],["Guwahati",26.14,91.74],
    ["Visakhapatnam",17.69,83.22],["Vijayawada",16.51,80.63],["Guntur",16.31,80.44],["Tirupati",13.63,79.42],
    ["Mysuru",12.30,76.64],["Mangaluru",12.91,74.86],["Hubballi",15.36,75.12],["Madurai",9.93,78.12],
    ["Tiruchirappalli",10.79,78.70],["Salem",11.66,78.15],["Vellore",12.92,79.13],["Hosur",12.74,77.83],
    ["Nashik",19.99,73.79],["Aurangabad",19.88,75.34],["Kolhapur",16.71,74.24],["Thane",19.22,72.98],
    ["Navi Mumbai",19.03,73.03],["Rajkot",22.30,70.80],["Gandhinagar",23.22,72.64],["Udaipur",24.59,73.71],
    ["Jodhpur",26.24,73.02],["Kota",25.21,75.86],["Ajmer",26.45,74.64],["Jabalpur",23.18,79.99],
    ["Gwalior",26.22,78.18],["Raigarh",21.90,83.40],["Siliguri",26.73,88.40],["Durgapur",23.52,87.31],
    ["Asansol",23.68,86.98],["Howrah",22.60,88.31],["Gaya",24.79,85.00],["Muzaffarpur",26.12,85.36],
    ["Shimla",31.10,77.17],["Jammu",32.73,74.87],["Srinagar",34.08,74.80],["Panaji",15.49,73.83],
    ["Puducherry",11.94,79.81],["Warangal",17.97,79.59],["Nellore",14.44,79.99],["Kurnool",15.83,78.04],
    ["Belagavi",15.85,74.50],["Davanagere",14.47,75.92],["Thrissur",10.53,76.21],["Kannur",11.87,75.37],
    ["Alappuzha",9.50,76.34],["Kottayam",9.59,76.52],["Rohtak",28.89,76.61],["Panipat",29.39,76.96],
    ["Karnal",29.69,76.99],["Ambala",30.38,76.78],["Hisar",29.15,75.72],["Sonipat",28.99,77.02]
  ];
  function haversineKm(lat1, lon1, lat2, lon2) {
    var R = 6371, dLat = (lat2 - lat1) * Math.PI / 180, dLon = (lon2 - lon1) * Math.PI / 180;
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R * Math.asin(Math.sqrt(a));
  }
  // Coordinates -> nearest known city + its gazetteer place (state/hub).
  function nearestCity(lat, lon) {
    var best = null;
    for (var i = 0; i < CITY_COORDS.length; i++) {
      var c = CITY_COORDS[i], d = haversineKm(lat, lon, c[1], c[2]);
      if (!best || d < best.distKm) best = { name: c[0], lat: c[1], lon: c[2], distKm: d };
    }
    if (best) {
      var place = lookupPlace(best.name);
      best.state = place ? place.state : "";
      best.hub = place ? place.hub : "";
      best.place = place;
    }
    return best;
  }
  var COORD_BY_NAME = {};
  CITY_COORDS.forEach(function (c) { COORD_BY_NAME[c[0].toLowerCase()] = c; });
  // Normalize a job's location string to {city,state,hub} via gazetteer
  // aliases, so "Noida, Uttar Pradesh" is Noida first, Delhi NCR second —
  // never swallowed by the hub label alone.
  function normalizeJobPlace(j) {
    if (j._place !== undefined) return j._place;
    var loc = String(j.location || "");
    if (/delhi\s*ncr|\bncr\b/i.test(loc) && !/noida|gurugram|gurgaon|ghaziabad|faridabad/i.test(loc)) {
      j._place = { city: "Delhi", state: "Delhi", hub: "delhi-ncr" };
      return j._place;
    }
    var parts = loc.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
    var found = null;
    for (var i = 0; i < parts.length && !found; i++) {
      var p = lookupPlace(parts[i].replace(/\s+Division$/i, ""));
      if (p && p.name.toLowerCase() !== p.state.toLowerCase()) found = p;
    }
    if (!found) { // fall back to scanning the whole string, longest name first
      var low = " " + loc.toLowerCase() + " ", bestLen = 0;
      PLACES.forEach(function (place, key) {
        if (key.length > bestLen && place.name.toLowerCase() !== place.state.toLowerCase() &&
            low.indexOf(key) >= 0) { found = place; bestLen = key.length; }
      });
    }
    j._place = found ? { city: found.name, state: found.state, hub: found.hub } : null;
    return j._place;
  }
  // Near-me ranking tiers: 0 same city, 1 same state, 2 nearby (by km to
  // the job's city/hub), 3 remote, 4 everything else.
  function nearRank(j, near) {
    if (!near) return { tier: 4, distKm: null };
    var place = normalizeJobPlace(j);
    if (place && place.city === near.name) return { tier: 0, distKm: Math.round(near.distKm || 0) };
    if (place && near.state && place.state === near.state) return { tier: 1, distKm: cityDistKm(place.city, near) };
    if (place) {
      var d = cityDistKm(place.city, near);
      if (d !== null && d <= 400) return { tier: 2, distKm: d };
      if (place.hub && near.hub && place.hub === near.hub) return { tier: 2, distKm: d };
    }
    if (workMode(j) === "remote") return { tier: 3, distKm: null };
    return { tier: 4, distKm: place ? cityDistKm(place.city, near) : null };
  }
  function cityDistKm(cityName, near) {
    var c = COORD_BY_NAME[String(cityName || "").toLowerCase()];
    if (!c || !near || near.lat === undefined) return null;
    return Math.round(haversineKm(near.lat, near.lon, c[1], c[2]));
  }

  /* ---- onboarding card UI ---- */
  var cardEl = null;
  function buildCard() {
    var mount = document.getElementById("onboardMount");
    if (!mount || cardEl) return cardEl;
    cardEl = document.createElement("section");
    cardEl.className = "onboard hub-box";
    cardEl.id = "onboardCard";
    cardEl.hidden = true;
    cardEl.setAttribute("aria-label", "Apni feed banao");
    cardEl.innerHTML =
      '<div class="onboard-head"><div>' +
      '<strong>✨ 30 second mein apni feed banao</strong>' +
      '<div class="onboard-sub">Login nahi chahiye. Batao kya aata hai, hum newest matching jobs sabse upar rakhenge.</div></div>' +
      '<button type="button" class="onboard-x" id="onboardClose" aria-label="Band karo">✕</button></div>' +
      '<div class="onboard-q">1 · Kaunsi role / skill?</div><div class="hub-chips" id="onboardRoles"></div>' +
      '<div class="onboard-q">2 · Experience kitna hai?</div><div class="hub-chips" id="onboardExp"></div>' +
      '<div class="onboard-q">3 · Location preference? <span class="onboard-opt">(optional)</span></div><div class="hub-chips" id="onboardLocs"></div>' +
      '<div class="onboard-q">4 · Mere sheher ki jobs <span class="onboard-opt">(apna sheher likho — chhota sheher ho to paas ke hub + remote bhi dikhayenge)</span></div>' +
      '<input class="onboard-city" id="onboardCity" list="onboardCities" placeholder="e.g. Lucknow, Indore, Patna, Kochi…" autocomplete="off" /><datalist id="onboardCities"></datalist>' +
      '<div class="onboard-q">5 · Work mode? <span class="onboard-opt">(optional)</span></div><div class="hub-chips" id="onboardMode"></div>' +
      '<div class="onboard-actions">' +
      '<button type="button" id="onboardSave" class="on">Meri Feed banao →</button>' +
      '<button type="button" id="onboardLater">Baad mein</button>' +
      '<button type="button" id="onboardReset" hidden>Profile reset karo</button>' +
      '<span class="onboard-hint" id="onboardHint"></span></div>';
    mount.appendChild(cardEl);

    var sel = { roles: [], exp: "", locs: [], city: "", mode: "" };
    try {
      cardEl.querySelector("#onboardCities").innerHTML =
        window.UTO_P.placeNames().map(function (n) { return '<option value="' + n.replace(/"/g, "") + '">'; }).join("");
    } catch (e) {}
    cardEl._sel = sel;
    function chip(parent, label, isOn, onclick) {
      var b = document.createElement("button");
      b.type = "button"; b.textContent = label; b.className = "pick-chip" + (isOn ? " on" : "");
      b.setAttribute("aria-pressed", isOn ? "true" : "false");
      b.onclick = function () { onclick(b); };
      parent.appendChild(b);
      return b;
    }
    function paint() {
      var rBox = cardEl.querySelector("#onboardRoles");
      var eBox = cardEl.querySelector("#onboardExp");
      var lBox = cardEl.querySelector("#onboardLocs");
      rBox.innerHTML = ""; eBox.innerHTML = ""; lBox.innerHTML = "";
      ROLES.forEach(function (r) {
        chip(rBox, r.label, sel.roles.indexOf(r.id) >= 0, function () {
          var i = sel.roles.indexOf(r.id);
          if (i >= 0) sel.roles.splice(i, 1); else sel.roles.push(r.id);
          paint();
        });
      });
      EXPS.forEach(function (e) {
        chip(eBox, e.label, sel.exp === e.id, function () { sel.exp = sel.exp === e.id ? "" : e.id; paint(); });
      });
      LOCS.forEach(function (l) {
        chip(lBox, l.label, sel.locs.indexOf(l.id) >= 0, function () {
          var i = sel.locs.indexOf(l.id);
          if (i >= 0) sel.locs.splice(i, 1); else sel.locs.push(l.id);
          paint();
        });
      });
      var mBox = cardEl.querySelector("#onboardMode");
      mBox.innerHTML = "";
      [["remote", "Remote · ghar baithe"], ["hybrid", "Hybrid"], ["onsite", "On-site"]].forEach(function (m) {
        chip(mBox, m[1], sel.mode === m[0], function () { sel.mode = sel.mode === m[0] ? "" : m[0]; paint(); });
      });
      cardEl.querySelector("#onboardReset").hidden = !loadProfile();
    }
    cardEl._paint = paint;

    function close(dismiss) {
      cardEl.hidden = true;
      if (dismiss && !loadProfile()) { try { localStorage.setItem(DISMISS_KEY, "1"); } catch (e) {} }
      document.dispatchEvent(new CustomEvent("uto-onboard-close"));
    }
    cardEl.querySelector("#onboardClose").onclick = function () { close(true); };
    cardEl.querySelector("#onboardLater").onclick = function () { close(true); };
    cardEl.querySelector("#onboardSave").onclick = function () {
      sel.city = cardEl.querySelector("#onboardCity").value.trim();
      if (!sel.roles.length && !sel.exp && !sel.locs.length && !sel.city && !sel.mode) {
        cardEl.querySelector("#onboardHint").textContent = "Kam se kam ek option choose karo 🙂";
        return;
      }
      var p = { roles: sel.roles.slice(), exp: sel.exp, locs: sel.locs.slice(), city: sel.city, mode: sel.mode, updatedAt: Date.now() };
      saveProfile(p);
      cardEl.hidden = true;
      document.dispatchEvent(new CustomEvent("uto-profile", { detail: p }));
    };
    cardEl.querySelector("#onboardReset").onclick = function () {
      clearProfile();
      sel.roles = []; sel.exp = ""; sel.locs = []; sel.city = ""; sel.mode = "";
      cardEl.querySelector("#onboardCity").value = "";
      paint();
      document.dispatchEvent(new CustomEvent("uto-profile", { detail: null }));
    };
    paint();
    return cardEl;
  }

  function openOnboarding() {
    var card = buildCard();
    if (!card) return;
    var p = loadProfile();
    card._sel.roles = p ? (p.roles || []).slice() : [];
    card._sel.exp = p ? (p.exp || "") : "";
    card._sel.locs = p ? (p.locs || []).slice() : [];
    card._sel.city = p ? (p.city || "") : "";
    card._sel.mode = p ? (p.mode || "") : "";
    card.querySelector("#onboardCity").value = card._sel.city;
    card.querySelector("#onboardHint").textContent = "";
    card._paint();
    card.hidden = false;
    card.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function maybeShowOnboarding() {
    // Deliberately a no-op: home stays clean, no first-visit popup.
    // Setup opens only from the Meri Feed page via openOnboarding().
    return;
  }

  window.UTO_P = {
    ROLES: ROLES, EXPS: EXPS, LOCS: LOCS,
    loadProfile: loadProfile, saveProfile: saveProfile, clearProfile: clearProfile,
    prepare: prepare, prepareAll: prepareAll,
    scoreJob: scoreJob, freshness: freshness, relTime: relTime, salaryInfo: salaryInfo,
    extractSkills: extractSkills, userSkills: userSkills, workMode: workMode,
    lookupPlace: lookupPlace, jobInPlace: jobInPlace, jobInHub: jobInHub,
    nearestCity: nearestCity, haversineKm: haversineKm, normalizeJobPlace: normalizeJobPlace, nearRank: nearRank,
    placeNames: function () { var s = {}; PLACES.forEach(function (p) { s[p.name] = 1; }); return Object.keys(s).sort(); },
    hubLabel: function (h) { return HUB_LABEL[h] || h; },
    parseQuery: parseQuery, profileSummary: profileSummary,
    openOnboarding: openOnboarding, maybeShowOnboarding: maybeShowOnboarding
  };
})();
