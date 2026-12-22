(() => {
  const KEY = "uto_pro_v2";
  const state = JSON.parse(localStorage.getItem(KEY) || JSON.stringify({
    resume: "",
    pipeline: {},
    profile: { name: "", role: "", skills: "", links: "", hub: "Bengaluru / Remote" }
  }));
  const save = () => localStorage.setItem(KEY, JSON.stringify(state));

  let sharedCard = null;
  if (location.hash.startsWith("#card=")) {
    try { sharedCard = JSON.parse(decodeURIComponent(atob(location.hash.slice(6)))); } catch (_) {}
  }

  const esc = (s) => String(s || "").replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  const tokenize = (s) => new Set((s || "").toLowerCase().replace(/[^a-z0-9+#.\s]/g, " ").split(/\s+/).filter(w => w.length > 2));

  function detectATS(url = "") {
    const u = url.toLowerCase();
    if (u.includes("greenhouse.io")) return "Greenhouse Direct";
    if (u.includes("ashbyhq.com")) return "Ashby Direct";
    if (u.includes("lever.co")) return "Lever Direct";
    if (u.includes("smartrecruiters.com")) return "SmartRecruiters";
    if (u.includes("workable.com")) return "Workable Direct";
    return "Direct Apply";
  }

  function calcScore(text, resumeSet) {
    if (!resumeSet.size) return null;
    const words = tokenize(text);
    let hits = 0;
    words.forEach(w => { if (resumeSet.has(w)) hits++; });
    return Math.min(99, Math.round((hits / Math.max(4, words.size)) * 100));
  }

  function makePitch(title, company) {
    const name = state.profile.name || "an engineer";
    const skills = state.profile.skills || "building high-scale products";
    const link = state.profile.links ? ` Portfolio/GitHub: ${state.profile.links}` : "";
    return `Hi — I just applied directly for the ${title} role at ${company}. I'm ${name} (${skills}) and would love to connect briefly.${link}`;
  }

  function recruiterSearchUrl(company, title) {
    const q = encodeURIComponent(`"${company}" ("hiring" OR "recruiter" OR "engineering manager" OR "founder") "${title.split(" ")[0]}"`);
    return `https://google.com{q}`;
  }

  const style = document.createElement("style");
  style.textContent = `
    #uto-dock { position:fixed; bottom:16px; right:16px; z-index:99998; display:flex; gap:8px; flex-wrap:wrap; font-family:system-ui,-apple-system,sans-serif; }
    .uto-btn { background:#0f172a; color:#f8fafc; border:1px solid #334155; padding:9px 14px; border-radius:999px; font-size:12.5px; font-weight:600; cursor:pointer; box-shadow:0 8px 24px rgba(0,0,0,.3); transition:.15s; }
    .uto-btn:hover { background:#2563eb; border-color:#3b82f6; transform:translateY(-1px); }
    #uto-modal { display:none; position:fixed; inset:0; background:rgba(2,6,23,.78); backdrop-filter:blur(5px); z-index:99999; align-items:center; justify-content:center; padding:14px; }
    #uto-sheet { background:#0f172a; color:#f8fafc; width:min(920px,100%); max-height:88vh; overflow-y:auto; border-radius:16px; border:1px solid #1e293b; padding:20px; font-family:system-ui,-apple-system,sans-serif; }
    .uto-tabs { display:flex; gap:8px; border-bottom:1px solid #1e293b; padding-bottom:12px; margin-bottom:14px; flex-wrap:wrap; }
    .uto-tab { background:#1e293b; color:#cbd5e1; border:none; padding:7px 12px; border-radius:8px; cursor:pointer; font-size:12.5px; font-weight:600; }
    .uto-tab.active { background:#2563eb; color:#fff; }
    .uto-row { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; padding:12px; border:1px solid #1e293b; border-radius:10px; margin-bottom:9px; background:#020617; }
    .uto-tag { display:inline-block; font-size:11px; padding:2px 8px; border-radius:999px; background:#1e293b; color:#38bdf8; margin-right:5px; font-weight:600; }
    .uto-tag.hi { background:#064e3b; color:#34d399; }
    .uto-in { width:100%; box-sizing:border-box; background:#020617; color:#f8fafc; border:1px solid #334155; border-radius:8px; padding:9px 11px; font-size:13px; margin-bottom:9px; }
    .uto-inline-strip { display:flex; gap:6px; flex-wrap:wrap; align-items:center; margin-top:8px; padding-top:8px; border-top:1px dashed rgba(148,163,184,.25); font-family:system-ui,sans-serif; }
    .uto-mini { font-size:11px; padding:3px 8px; border-radius:6px; border:1px solid rgba(148,163,184,.3); background:rgba(15,23,42,.85); color:#e2e8f0; cursor:pointer; text-decoration:none; }
    .uto-mini:hover { border-color:#38bdf8; color:#38bdf8; }
    .uto-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:10px; margin-bottom:14px; }
    .uto-stat { background:#020617; border:1px solid #1e293b; border-radius:10px; padding:12px; }
  `;
  document.head.appendChild(style);

  function enhanceDomCards() {
    const resumeSet = tokenize(state.resume);
    document.querySelectorAll("a[href]").forEach(a => {
      const href = a.href || "";
      if (!/greenhouse|ashbyhq|lever\.co|smartrecruiters|workable|jobs|careers|apply/i.test(href)) return;
      const card = a.closest("article, li, .job-card, .card, div");
      if (!card || card.dataset.utoEnhanced || card.innerText.length < 25 || card.innerText.length > 1500) return;
      card.dataset.utoEnhanced = "1";

      const lines = card.innerText.split("\n").map(l => l.trim()).filter(Boolean);
      const title = lines[0] || "Role";
      const company = lines[1] || "Company";
      const pct = calcScore(card.innerText, resumeSet);
      const ats = detectATS(href);

      const strip = document.createElement("div");
      strip.className = "uto-inline-strip";
      strip.innerHTML = `
        <span class="uto-tag hi">✓ ${esc(ats)}</span>
        ${pct !== null ? `<span class="uto-tag hi">${pct}% Resume Match</span>` : ""}
        <button type="button" class="uto-mini" data-inline-pitch>✉️ Cold Pitch</button>
        <a class="uto-mini" href="${recruiterSearchUrl(company, title)}" target="_blank" rel="noopener">🔍 Find Hiring Manager</a>
      `;
      strip.querySelector("[data-inline-pitch]").onclick = (e) => {
        e.preventDefault();
        navigator.clipboard?.writeText(makePitch(title, company));
        e.target.textContent = "✓ Pitch Copied";
        setTimeout(() => (e.target.textContent = "✉️ Cold Pitch"), 1600);
      };
      card.appendChild(strip);
    });
  }

  const observer = new MutationObserver(() => enhanceDomCards());
  observer.observe(document.body, { childList: true, subtree: true });
  setTimeout(enhanceDomCards, 800);

  const dock = document.createElement("div");
  dock.id = "uto-dock";
  dock.innerHTML = `
    <button class="uto-btn" data-open="match">🎯 Match & Radar (⌘K)</button>
    <button class="uto-btn" data-open="pulse">📊 India & Global Pulse</button>
    <button class="uto-btn" data-open="pipeline">📋 Tracker (${Object.keys(state.pipeline).length})</button>
    <button class="uto-btn" data-open="card">🪪 Candidate Card</button>
  `;
  document.body.appendChild(dock);

  const modal = document.createElement("div");
  modal.id = "uto-modal";
  modal.innerHTML = `<div id="uto-sheet"></div>`;
  document.body.appendChild(modal);
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.style.display = "none"; });

  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      openModal("match");
    } else if (e.key === "Escape") {
      modal.style.display = "none";
    }
  });

  async function loadJobs() {
    for (const p of ["https://raw.githubusercontent.com/Abhinavjustcode/uto-jobs/main/jobs.json", "jobs.json", "./data/jobs.json"]) {
      try {
        const r = await fetch(p);
        if (r.ok) {
          const d = await r.json();
          return Array.isArray(d) ? d : (d.jobs || []);
        }
      } catch (_) {}
    }
    return [];
  }

  async function openModal(tab = "match") {
    const sheet = document.getElementById("uto-sheet");
    modal.style.display = "flex";
    const jobs = await loadJobs();
    const resumeSet = tokenize(state.resume);

    const enriched = jobs.map((j, i) => {
      const id = j.url || `${j.company}-${j.title}-${i}`;
      const text = `${j.title} ${j.company} ${(j.tags || []).join(" ")} ${j.location || ""}`;
      return { ...j, _id: id, _pct: calcScore(text, resumeSet), _ats: detectATS(j.url) };
    }).sort((a, b) => (b._pct ?? -1) - (a._pct ?? -1));

    const header = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <strong style="font-size:16px;">⚡ UTO Career OS — Direct ATS Engine</strong>
        <button class="uto-tab" id="uto-x">✕</button>
      </div>
      <div class="uto-tabs">
        <button class="uto-tab ${tab === "match" ? "active" : ""}" data-t="match">🎯 Smart Match (${enriched.length})</button>
        <button class="uto-tab ${tab === "pulse" ? "active" : ""}" data-t="pulse">📊 Live Market Pulse</button>
        <button class="uto-tab ${tab === "pipeline" ? "active" : ""}" data-t="pipeline">📋 Tracker (${Object.keys(state.pipeline).length})</button>
        <button class="uto-tab ${tab === "card" ? "active" : ""}" data-t="card">🪪 Candidate Card</button>
      </div>
    `;

    if (tab === "pulse") {
      const hubs = ["Bengaluru", "Hyderabad", "Delhi", "Noida", "Mumbai", "Pune", "Remote", "India"];
      const hubCounts = hubs.map(h => ({
        name: h,
        count: jobs.filter(j => `${j.location} ${j.country}`.toLowerCase().includes(h.toLowerCase())).length
      }));
      const directCount = jobs.filter(j => j.direct_ats || /greenhouse|ashby|lever|smartrecruiters|workable/i.test(j.url || "")).length;

      sheet.innerHTML = header + `
        <div class="uto-grid">
          <div class="uto-stat"><div style="font-size:12px;color:#94a3b8;">Total Live Jobs</div><div style="font-size:24px;font-weight:800;">${jobs.length}</div></div>
          <div class="uto-stat"><div style="font-size:12px;color:#94a3b8;">Direct ATS Links</div><div style="font-size:24px;font-weight:800;color:#34d399;">${directCount}</div></div>
          <div class="uto-stat"><div style="font-size:12px;color:#94a3b8;">Tracked Applications</div><div style="font-size:24px;font-weight:800;color:#38bdf8;">${Object.keys(state.pipeline).length}</div></div>
        </div>
        <h4 style="margin:8px 0;">Hiring Velocity by Hub</h4>
        ${hubCounts.map(h => `
          <div class="uto-row" style="padding:8px 12px;">
            <span>${esc(h.name)}</span>
            <span class="uto-tag hi">${h.count} open roles</span>
          </div>
        `).join("")}
      `;
    } else if (tab === "card") {
      const p = sharedCard || state.profile;
      const shareUrl = `${location.origin}${location.pathname}#card=${btoa(encodeURIComponent(JSON.stringify(state.profile)))}`;
      sheet.innerHTML = header + `
        ${sharedCard ? `<div class="uto-row" style="border-color:#2563eb;"><div><span class="uto-tag hi">Shared Candidate Profile</span><h3>${esc(p.name)} — ${esc(p.role)}</h3><p style="font-size:13px;">Hub: ${esc(p.hub)} | Skills: ${esc(p.skills)}</p><p style="font-size:13px;color:#93c5fd;">${esc(p.links)}</p></div></div>` : ""}
        <input class="uto-in" id="cp-name" placeholder="Full Name" value="${esc(state.profile.name)}">
        <input class="uto-in" id="cp-role" placeholder="Target Role (e.g., Backend / AI Engineer)" value="${esc(state.profile.role)}">
        <input class="uto-in" id="cp-hub" placeholder="Preferred Hub (e.g., Bengaluru / Noida / Remote)" value="${esc(state.profile.hub)}">
        <input class="uto-in" id="cp-skills" placeholder="Core Stack (e.g., Python, React, FastAPI, AWS)" value="${esc(state.profile.skills)}">
        <input class="uto-in" id="cp-links" placeholder="GitHub / Portfolio / X URL" value="${esc(state.profile.links)}">
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="uto-btn" id="cp-save">Save Profile</button>
          <button class="uto-btn" id="cp-copy">Copy Recruiter Link</button>
        </div>
        <p id="cp-link" style="font-size:11px;color:#64748b;word-break:break-all;margin-top:10px;">${esc(shareUrl)}</p>
      `;
      document.getElementById("cp-save").onclick = () => {
        state.profile = {
          name: document.getElementById("cp-name").value,
          role: document.getElementById("cp-role").value,
          hub: document.getElementById("cp-hub").value,
          skills: document.getElementById("cp-skills").value,
          links: document.getElementById("cp-links").value
        };
        save();
        openModal("card");
      };
      document.getElementById("cp-copy").onclick = () => {
        navigator.clipboard?.writeText(document.getElementById("cp-link").textContent);
        alert("Recruiter profile link copied!");
      };
    } else {
      const rows = (tab === "pipeline" ? enriched.filter(j => state.pipeline[j._id]) : enriched).slice(0, 60);
      sheet.innerHTML = header + (tab === "match" ? `
        <textarea class="uto-in" id="uto-res" rows="3" placeholder="Paste your resume or skills here — scores every card on the site + ranks top matches below...">${esc(state.resume)}</textarea>
        <button class="uto-btn" id="uto-rank" style="margin-bottom:12px;">Score & Rank All Jobs</button>
      ` : "") + (rows.map(j => `
        <div class="uto-row">
          <div>
            <div style="font-weight:700;font-size:14px;">${esc(j.title)} @ <span style="color:#93c5fd;">${esc(j.company)}</span></div>
            <div style="margin-top:5px;">
              <span class="uto-tag hi">${esc(j._ats)}</span>
              ${j._pct !== null ? `<span class="uto-tag hi">${j._pct}% Match</span>` : ""}
              <span class="uto-tag">${esc(j.location || "Remote / India")}</span>
            </div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button class="uto-tab" data-pitch="${encodeURIComponent(JSON.stringify({ t: j.title, c: j.company }))}">✉️ Pitch</button>
            <a class="uto-tab" style="text-decoration:none;" href="${recruiterSearchUrl(j.company || "", j.title || "")}" target="_blank" rel="noopener">🔍 Manager</a>
            <select class="uto-tab" data-st="${encodeURIComponent(j._id)}">
              <option value="">+ Track</option>
              ${["Saved", "Applied", "Interview", "Offer"].map(s => `<option value="${s}" ${state.pipeline[j._id] === s ? "selected" : ""}>${s}</option>`).join("")}
            </select>
            <a class="uto-tab" style="text-decoration:none;background:#2563eb;color:#fff;" href="${esc(j.url || "#")}" target="_blank" rel="noopener">Apply ↗</a>
          </div>
        </div>
      `).join("") || `<p style="color:#94a3b8;">No tracked jobs yet.</p>`);

      if (tab === "match") {
        document.getElementById("uto-rank").onclick = () => {
          state.resume = document.getElementById("uto-res").value;
          save();
          document.querySelectorAll("[data-uto-enhanced]").forEach(el => {
            delete el.dataset.utoEnhanced;
            el.querySelector(".uto-inline-strip")?.remove();
          });
          enhanceDomCards();
          openModal("match");
        };
      }
      sheet.querySelectorAll("[data-pitch]").forEach(b => {
        b.onclick = () => {
          const d = JSON.parse(decodeURIComponent(b.dataset.pitch));
          navigator.clipboard?.writeText(makePitch(d.t, d.c));
          b.textContent = "✓ Copied";
          setTimeout(() => (b.textContent = "✉️ Pitch"), 1500);
        };
      });
      sheet.querySelectorAll("[data-st]").forEach(sel => {
        sel.onchange = () => {
          const id = decodeURIComponent(sel.dataset.st);
          if (sel.value) state.pipeline[id] = sel.value;
          else delete state.pipeline[id];
          save();
          dock.querySelector('[data-open="pipeline"]').textContent = `📋 Tracker (${Object.keys(state.pipeline).length})`;
          openModal(tab);
        };
      });
    }

    document.getElementById("uto-x").onclick = () => (modal.style.display = "none");
    sheet.querySelectorAll("[data-t]").forEach(b => (b.onclick = () => openModal(b.dataset.t)));
  }

  dock.querySelectorAll("[data-open]").forEach(b => (b.onclick = () => openModal(b.dataset.open)));
  if (sharedCard) openModal("card");
})();

// --- RECRUITER DIRECT-POST INTAKE (#post-job) ---
(() => {
  const dock = document.getElementById("uto-dock");
  if (!dock || document.getElementById("uto-post-btn")) return;

  const btn = document.createElement("button");
  btn.id = "uto-post-btn";
  btn.className = "uto-btn";
  btn.style.background = "#059669";
  btn.style.borderColor = "#10b981";
  btn.textContent = "+ Post Job (Free)";
  dock.appendChild(btn);

  btn.onclick = () => {
    const modal = document.getElementById("uto-modal");
    const sheet = document.getElementById("uto-sheet");
    if (!modal || !sheet) return;
    modal.style.display = "flex";
    sheet.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <strong style="font-size:16px;">🚀 Post a Direct-Apply Role on UTO Jobs (Free)</strong>
        <button class="uto-tab" id="uto-post-close">✕</button>
      </div>
      <p style="font-size:13px;color:#94a3b8;margin-bottom:12px;">
        Reach engineers across India & Worldwide with zero middleman fees. Direct ATS links (Greenhouse, Ashby, Lever, Workable, or company career URLs) go live immediately after verification.
      </p>
      <input class="uto-in" id="pj-company" placeholder="Company Name (e.g., Razorpay, Sarvam AI)">
      <input class="uto-in" id="pj-title" placeholder="Role Title (e.g., Founding AI Engineer)">
      <input class="uto-in" id="pj-loc" placeholder="Location / Mode (e.g., Bengaluru / Remote India)">
      <input class="uto-in" id="pj-url" placeholder="Direct Apply URL (https://...)">
      <input class="uto-in" id="pj-ats" placeholder="ATS Slug if applicable (e.g., greenhouse:companyname)">
      <button class="uto-btn" id="pj-submit" style="background:#2563eb;">Submit Role to UTO Index ↗</button>
    `;
    document.getElementById("uto-post-close").onclick = () => (modal.style.display = "none");
    document.getElementById("pj-submit").onclick = () => {
      const c = document.getElementById("pj-company").value.trim() || "Startup";
      const t = document.getElementById("pj-title").value.trim() || "Software Engineer";
      const l = document.getElementById("pj-loc").value.trim() || "India / Remote";
      const u = document.getElementById("pj-url").value.trim();
      const a = document.getElementById("pj-ats").value.trim();
      const title = encodeURIComponent(`[Job Submission] ${t} @ ${c} (${l})`);
      const body = encodeURIComponent(`**Company:** ${c}\n**Role:** ${t}\n**Location:** ${l}\n**Direct Apply URL:** ${u}\n**ATS Board Slug:** ${a || "N/A"}\n\n_Submitted via UTO Jobs Live Intake_`);
      window.open(`https://github.com{title}&body=${body}`, "_blank", "noopener");
    };
  };
})();

// --- COMPANY DIRECTORY & INSTANT ALERTS MODULE ---
(() => {
  const dock = document.getElementById("uto-dock");
  if (!dock || document.getElementById("uto-dir-btn")) return;

  const btn = document.createElement("button");
  btn.id = "uto-dir-btn";
  btn.className = "uto-btn";
  btn.textContent = "🏢 Companies & Alerts";
  dock.appendChild(btn);

  btn.onclick = async () => {
    const modal = document.getElementById("uto-modal");
    const sheet = document.getElementById("uto-sheet");
    if (!modal || !sheet) return;
    modal.style.display = "flex";

    let jobs = [];
    for (const p of ["https://raw.githubusercontent.com/Abhinavjustcode/uto-jobs/main/jobs.json", "jobs.json", "./data/jobs.json"]) {
      try {
        const r = await fetch(p);
        if (r.ok) {
          const d = await r.json();
          jobs = Array.isArray(d) ? d : (d.jobs || []);
          break;
        }
      } catch (_) {}
    }

    const byCompany = {};
    jobs.forEach(j => {
      const c = (j.company || "Unknown").trim();
      if (!byCompany[c]) byCompany[c] = { name: c, count: 0, url: j.url || "#", loc: j.location || "Global / India" };
      byCompany[c].count++;
    });
    const companies = Object.values(byCompany).sort((a, b) => b.count - a.count);
    const jsonApiUrl = `${location.origin}${location.pathname.replace(/\/$/, "")}/jobs.json`;

    sheet.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <strong style="font-size:16px;">🏢 Live Hiring Companies (${companies.length}) & Developer API</strong>
        <button class="uto-tab" id="uto-dir-close">✕</button>
      </div>

      <div class="uto-row" style="border-color:#2563eb;flex-direction:column;">
        <div style="font-weight:700;font-size:13px;">⚡ Open Developer & Bot Feed (Live JSON Endpoint)</div>
        <div style="font-size:12px;color:#94a3b8;margin:4px 0;">Connect UTO Jobs directly to your own scripts, Raycast, or Telegram/Discord bots:</div>
        <div style="display:flex;gap:8px;width:100%;align-items:center;flex-wrap:wrap;">
          <code style="background:#020617;padding:6px 10px;border-radius:6px;border:1px solid #334155;font-size:11.5px;color:#38bdf8;flex:1;">${jsonApiUrl}</code>
          <button class="uto-tab" id="uto-copy-api">Copy API URL</button>
        </div>
      </div>

      <input class="uto-in" id="uto-co-search" placeholder="Filter ${companies.length} active hiring companies (e.g., Zepto, Razorpay, OpenAI, Sarvam)...">
      <div id="uto-co-list"></div>
    `;

    const renderList = (q = "") => {
      const filtered = companies.filter(c => c.name.toLowerCase().includes(q.toLowerCase())).slice(0, 80);
      document.getElementById("uto-co-list").innerHTML = filtered.map(c => `
        <div class="uto-row" style="padding:10px 12px;">
          <div>
            <strong style="font-size:14px;">${c.name}</strong>
            <div style="font-size:12px;color:#94a3b8;margin-top:2px;">${c.loc}</div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            <span class="uto-tag hi">${c.count} live role${c.count > 1 ? "s" : ""}</span>
            <a class="uto-tab" style="text-decoration:none;background:#2563eb;color:#fff;" href="${c.url}" target="_blank" rel="noopener">View Board ↗</a>
          </div>
        </div>
      `).join("") || `<p style="color:#94a3b8;">No matching companies found.</p>`;
    };

    renderList();
    document.getElementById("uto-co-search").oninput = (e) => renderList(e.target.value);
    document.getElementById("uto-dir-close").onclick = () => (modal.style.display = "none");
    document.getElementById("uto-copy-api").onclick = (e) => {
      navigator.clipboard?.writeText(jsonApiUrl);
      e.target.textContent = "✓ Copied!";
      setTimeout(() => (e.target.textContent = "Copy API URL"), 1500);
    };
  };
})();

// --- GOOGLE JOBS JSON-LD SCHEMA INJECTOR ---
(() => {
  if (document.getElementById("uto-jsonld")) return;
  const s = document.createElement("script");
  s.id = "uto-jsonld";
  s.type = "application/ld+json";
  s.textContent = JSON.stringify({
    "@context": "https://schema.org",
    "@type": "WebSite",
    "name": "UTO Jobs",
    "url": "https://github.io",
    "description": "Real-time direct-ATS job board for India and global remote roles.",
    "potentialAction": {
      "@type": "SearchAction",
      "target": "https://github.io{search_term_string}",
      "query-input": "required name=search_term_string"
    }
  });
  document.head.appendChild(s);
})();

// --- PWA INSTALLER + CTC/SALARY BENCHMARK & INTERVIEW PREP ENGINE ---
(() => {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  }

  let deferredPrompt = null;
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredPrompt = e;
    const dock = document.getElementById("uto-dock");
    if (dock && !document.getElementById("uto-install-btn")) {
      const ib = document.createElement("button");
      ib.id = "uto-install-btn";
      ib.className = "uto-btn";
      ib.style.background = "#ffffff";
      ib.style.borderColor = "#ffffff";
      ib.textContent = "📲 Install App";
      ib.onclick = async () => {
        if (!deferredPrompt) return;
        deferredPrompt.prompt();
        await deferredPrompt.userChoice;
        deferredPrompt = null;
        ib.remove();
      };
      dock.appendChild(ib);
    }
  });

  function estimateComp(title = "", loc = "") {
    const t = title.toLowerCase();
    const isIndia = /india|bengaluru|bangalore|hyderabad|delhi|ncr|noida|gurgaon|gurugram|mumbai|pune|chennai|uttar pradesh|lucknow/i.test(loc);
    let tier = "Mid-Level";
    let inr = "₹14L – ₹28L LPA";
    let usd = "$90k – $145k";

    if (/intern|trainee|graduate|fresher/i.test(t)) {
      tier = "Entry / Intern";
      inr = "₹25k–₹80k/mo or ₹6L–₹14L LPA";
      usd = "$35k – $75k";
    } else if (/staff|principal|architect|director|head|vp/i.test(t)) {
      tier = "Staff / Leadership";
      inr = "₹45L – ₹95L+ LPA";
      usd = "$180k – $280k+";
    } else if (/senior|sr\.|lead|iii|3/i.test(t)) {
      tier = "Senior";
      inr = "₹28L – ₹55L LPA";
      usd = "$135k – $200k";
    }
    return { tier, range: isIndia ? inr : `${usd} (${inr} eq.)` };
  }

  function buildPrepQuestions(title = "Software Engineer", company = "the company") {
    const t = title.toLowerCase();
    const core = /ai|ml|llm|data/i.test(t)
      ? ["How do you evaluate latency vs. accuracy in production LLM/ML pipelines?", "Explain RAG chunking, embedding drift, and reranking trade-offs."]
      : /frontend|react|ui|web/i.test(t)
      ? ["How do you diagnose and eliminate unnecessary re-renders and Core Web Vitals bottlenecks?", "Design a resilient client-side caching & optimistic UI layer."]
      : ["Design a high-throughput idempotent API handling 10k+ req/sec with zero duplicate writes.", "How do you debug tail-latency spikes across database connection pools and caches?"];
    return [
      `1. [Role Deep-Dive @ ${company}] ${core[0]}`,
      `2. [System Architecture] ${core[1]}`,
      `3. [Execution & Ownership] Walk through the hardest production incident you resolved end-to-end.`,
      `4. [Smart Question to Ask ${company}] "What is the biggest technical bottleneck the ${title} team is solving in the next 90 days?"`
    ].join("\n\n");
  }

  // Add "💰 CTC & Prep" button to the dock for instant role benchmarking
  const dock = document.getElementById("uto-dock");
  if (dock && !document.getElementById("uto-prep-btn")) {
    const pb = document.createElement("button");
    pb.id = "uto-prep-btn";
    pb.className = "uto-btn";
    pb.textContent = "💰 CTC & Prep";
    dock.appendChild(pb);

    pb.onclick = () => {
      const modal = document.getElementById("uto-modal");
      const sheet = document.getElementById("uto-sheet");
      if (!modal || !sheet) return;
      modal.style.display = "flex";
      sheet.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <strong style="font-size:16px;">💰 Salary / CTC Estimator & 60-Second Interview Prep</strong>
          <button class="uto-tab" id="uto-prep-x">✕</button>
        </div>
        <input class="uto-in" id="bp-role" placeholder="Role Title (e.g., Senior Backend Engineer, Founding AI Engineer)" value="Senior Software Engineer">
        <input class="uto-in" id="bp-co" placeholder="Company Name (e.g., Razorpay, Sarvam AI, Stripe)" value="Sarvam AI">
        <input class="uto-in" id="bp-loc" placeholder="Location (e.g., Bengaluru, Noida, Remote US)" value="Bengaluru, India">
        <button class="uto-btn" id="bp-run" style="background:#2563eb;margin-bottom:12px;">Estimate Comp & Generate Questions</button>
        <div id="bp-out"></div>
      `;
      const run = () => {
        const r = document.getElementById("bp-role").value.trim() || "Software Engineer";
        const c = document.getElementById("bp-co").value.trim() || "Company";
        const l = document.getElementById("bp-loc").value.trim() || "India";
        const est = estimateComp(r, l);
        const qs = buildPrepQuestions(r, c);
        document.getElementById("bp-out").innerHTML = `
          <div class="uto-row" style="border-color:#10b981;flex-direction:column;">
            <div><span class="uto-tag hi">${est.tier}</span> <span class="uto-tag">${l}</span></div>
            <div style="font-size:18px;font-weight:800;color:#34d399;margin-top:6px;">Estimated Benchmark: ${est.range}</div>
            <div style="font-size:11.5px;color:#94a3b8;margin-top:2px;">*Market estimate based on startup/product engineering bands; verify exact compensation with the recruiter.</div>
          </div>
          <pre style="white-space:pre-wrap;background:#020617;border:1px solid #1e293b;padding:12px;border-radius:10px;font-size:12.5px;line-height:1.5;color:#e2e8f0;">${qs}</pre>
          <button class="uto-tab" id="bp-copy">📋 Copy Prep Sheet</button>
        `;
        document.getElementById("bp-copy").onclick = (e) => {
          navigator.clipboard?.writeText(`${r} @ ${c} (${est.range})\n\n${qs}`);
          e.target.textContent = "✓ Copied!";
        };
      };
      document.getElementById("bp-run").onclick = run;
      document.getElementById("uto-prep-x").onclick = () => (modal.style.display = "none");
      run();
    };
  }
})();

// --- GITHUB PROOF-OF-WORK ENRICHER & OFFER COMPARATOR ---
(() => {
  const dock = document.getElementById("uto-dock");
  if (!dock || document.getElementById("uto-offer-btn")) return;

  // 1. Add "⚖️ Offer Calc" button to dock
  const ob = document.createElement("button");
  ob.id = "uto-offer-btn";
  ob.className = "uto-btn";
  ob.textContent = "⚖️ Offer Calc";
  dock.appendChild(ob);

  function calcInHandINR(lpa, city = "Bengaluru") {
    const gross = Math.max(0, Number(lpa) || 0) * 100000;
    // Approximate India New Tax Regime (FY25-26 slabs with ₹75k std deduction)
    const taxable = Math.max(0, gross - 75000);
    let tax = 0;
    if (taxable > 1200000) {
      const slabs = [
        [400000, 0], [400000, 0.05], [400000, 0.10],
        [400000, 0.15], [400000, 0.20], [400000, 0.25], [Infinity, 0.30]
      ];
      let rem = taxable;
      for (const [span, rate] of slabs) {
        const chunk = Math.min(rem, span);
        tax += chunk * rate;
        rem -= chunk;
        if (rem <= 0) break;
      }
      tax *= 1.04; // 4% cess
    }
    const pf = Math.min(gross * 0.06, 21600);
    const annualNet = Math.max(0, gross - tax - pf);
    const monthlyNet = Math.round(annualNet / 12);
    const colIndex = { "Remote / Lucknow": 1.0, "Noida / Delhi NCR": 1.25, "Hyderabad / Pune": 1.25, "Bengaluru / Mumbai": 1.45 }[city] || 1.25;
    const adjustedPower = Math.round(monthlyNet / colIndex);
    return { monthlyNet, annualTax: Math.round(tax), adjustedPower };
  }

  ob.onclick = () => {
    const modal = document.getElementById("uto-modal");
    const sheet = document.getElementById("uto-sheet");
    if (!modal || !sheet) return;
    modal.style.display = "flex";
    sheet.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <strong style="font-size:16px;">⚖️ Side-by-Side Offer & Purchasing Power Calculator (INR)</strong>
        <button class="uto-tab" id="uto-off-x">✕</button>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px;">
        <div class="uto-stat">
          <div style="font-weight:700;color:#38bdf8;margin-bottom:8px;">Offer A</div>
          <input class="uto-in" id="oa-name" value="Startup A (Remote)" placeholder="Company Name">
          <input class="uto-in" id="oa-lpa" type="number" step="0.5" value="18" placeholder="Base CTC (LPA)">
          <input class="uto-in" id="oa-esop" type="number" step="0.5" value="4" placeholder="Annual ESOP / Bonus (LPA)">
          <select class="uto-in" id="oa-city">
            <option>Remote / Lucknow</option>
            <option>Noida / Delhi NCR</option>
            <option>Hyderabad / Pune</option>
            <option>Bengaluru / Mumbai</option>
          </select>
        </div>
        <div class="uto-stat">
          <div style="font-weight:700;color:#34d399;margin-bottom:8px;">Offer B</div>
          <input class="uto-in" id="ob-name" value="Unicorn B (Bengaluru)" placeholder="Company Name">
          <input class="uto-in" id="ob-lpa" type="number" step="0.5" value="24" placeholder="Base CTC (LPA)">
          <input class="uto-in" id="ob-esop" type="number" step="0.5" value="6" placeholder="Annual ESOP / Bonus (LPA)">
          <select class="uto-in" id="ob-city">
            <option>Bengaluru / Mumbai</option>
            <option>Noida / Delhi NCR</option>
            <option>Hyderabad / Pune</option>
            <option>Remote / Lucknow</option>
          </select>
        </div>
      </div>
      <div id="off-res" style="margin-top:12px;"></div>
    `;

    const recompute = () => {
      const aLpa = Number(document.getElementById("oa-lpa").value) || 0;
      const aEsop = Number(document.getElementById("oa-esop").value) || 0;
      const aCity = document.getElementById("oa-city").value;
      const bLpa = Number(document.getElementById("ob-lpa").value) || 0;
      const bEsop = Number(document.getElementById("ob-esop").value) || 0;
      const bCity = document.getElementById("ob-city").value;

      const a = calcInHandINR(aLpa, aCity);
      const b = calcInHandINR(bLpa, bCity);
      const winner = a.adjustedPower >= b.adjustedPower
        ? `${document.getElementById("oa-name").value} wins on real monthly savings power!`
        : `${document.getElementById("ob-name").value} wins on real monthly savings power!`;

      document.getElementById("off-res").innerHTML = `
        <div class="uto-row" style="border-color:#2563eb;flex-direction:column;">
          <span class="uto-tag hi">🏆 ${winner}</span>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;width:100%;margin-top:8px;font-size:13px;">
            <div>
              <strong>${document.getElementById("oa-name").value}</strong><br>
              Total Comp: <b>₹${(aLpa + aEsop).toFixed(1)} LPA</b><br>
              Est. Monthly In-Hand: <b style="color:#38bdf8;">₹${a.monthlyNet.toLocaleString("en-IN")}/mo</b><br>
              Cost-of-Living Adjusted: <b>₹${a.adjustedPower.toLocaleString("en-IN")}/mo</b>
            </div>
            <div>
              <strong>${document.getElementById("ob-name").value}</strong><br>
              Total Comp: <b>₹${(bLpa + bEsop).toFixed(1)} LPA</b><br>
              Est. Monthly In-Hand: <b style="color:#34d399;">₹${b.monthlyNet.toLocaleString("en-IN")}/mo</b><br>
              Cost-of-Living Adjusted: <b>₹${b.adjustedPower.toLocaleString("en-IN")}/mo</b>
            </div>
          </div>
          <div style="font-size:11px;color:#94a3b8;margin-top:6px;">*Illustrative estimate using standard deductions; actual take-home depends on employer allowance structure.</div>
        </div>
      `;
    };

    sheet.querySelectorAll("input, select").forEach(el => (el.oninput = recompute));
    document.getElementById("uto-off-x").onclick = () => (modal.style.display = "none");
    recompute();
  };

  // 2. Enhance Candidate Card modal dynamically with 1-Click GitHub Proof-of-Work Fetcher
  const modalObserver = new MutationObserver(() => {
    const nameInput = document.getElementById("cp-name");
    if (!nameInput || document.getElementById("cp-gh-row")) return;

    const ghRow = document.createElement("div");
    ghRow.id = "cp-gh-row";
    ghRow.style.cssText = "display:flex;gap:8px;margin-bottom:10px;";
    ghRow.innerHTML = `
      <input class="uto-in" id="cp-gh-user" style="margin:0;flex:1;" placeholder="GitHub username (e.g., abhinavjustcode) to auto-verify repos & stack">
      <button type="button" class="uto-btn" id="cp-gh-fetch" style="background:#2563eb;">⚡ Import GitHub</button>
    `;
    nameInput.parentNode.insertBefore(ghRow, nameInput);

    document.getElementById("cp-gh-fetch").onclick = async () => {
      const user = document.getElementById("cp-gh-user").value.trim().replace(/^@/, "");
      if (!user) return;
      const btn = document.getElementById("cp-gh-fetch");
      btn.textContent = "Fetching...";
      try {
        const [uRes, rRes] = await Promise.all([
          fetch(`https://github.com{encodeURIComponent(user)}`),
          fetch(`https://github.com{encodeURIComponent(user)}/repos?sort=updated&per_page=15`)
        ]);
        if (!uRes.ok) throw new Error("User not found");
        const u = await uRes.json();
        const repos = rRes.ok ? await rRes.json() : [];
        const langs = [...new Set(repos.map(r => r.language).filter(Boolean))].slice(0, 6);
        const stars = repos.reduce((s, r) => s + (r.stargazers_count || 0), 0);

        if (u.name) document.getElementById("cp-name").value = u.name;
        const skillField = document.getElementById("cp-skills");
        if (langs.length) {
          skillField.value = `${langs.join(", ")} (${u.public_repos || repos.length} public repos, ${stars}★)`;
        }
        document.getElementById("cp-links").value = u.blog || u.html_url || `https://github.com{user}`;
        btn.textContent = "✓ Imported!";
        setTimeout(() => (btn.textContent = "⚡ Import GitHub"), 1600);
      } catch (_) {
        btn.textContent = "Not found";
        setTimeout(() => (btn.textContent = "⚡ Import GitHub"), 1600);
      }
    };
  });

  const sheet = document.getElementById("uto-sheet");
  if (sheet) modalObserver.observe(sheet, { childList: true });
})();

// --- RECRUITER TALENT BOARD & CANDIDATE SHORTLIST (#talent) ---
(() => {
  const TALENT_KEY = "uto_talent_pool_v1";
  const pool = JSON.parse(localStorage.getItem(TALENT_KEY) || "[]");
  const savePool = () => localStorage.setItem(TALENT_KEY, JSON.stringify(pool));

  // Auto-capture any shared #card= opened in the browser into the local Talent Pool
  if (location.hash.startsWith("#card=")) {
    try {
      const card = JSON.parse(decodeURIComponent(atob(location.hash.slice(6))));
      if (card && card.name && !pool.some(c => c.name === card.name && c.links === card.links)) {
        pool.unshift({ ...card, addedAt: new Date().toISOString().slice(0, 10) });
        savePool();
      }
    } catch (_) {}
  }

  const dock = document.getElementById("uto-dock");
  if (!dock || document.getElementById("uto-talent-btn")) return;

  const tb = document.createElement("button");
  tb.id = "uto-talent-btn";
  tb.className = "uto-btn";
  tb.textContent = `🧑‍💻 Talent (${pool.length})`;
  dock.appendChild(tb);

  const openTalent = () => {
    const modal = document.getElementById("uto-modal");
    const sheet = document.getElementById("uto-sheet");
    if (!modal || !sheet) return;
    modal.style.display = "flex";

    // Also include the user's own saved Candidate Card if present
    const own = JSON.parse(localStorage.getItem("uto_pro_v2") || "{}").profile;
    const allCandidates = [...pool];
    if (own && own.name && !allCandidates.some(c => c.name === own.name)) {
      allCandidates.unshift({ ...own, addedAt: "You" });
    }

    sheet.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <strong style="font-size:16px;">🧑‍💻 UTO Talent Board — Verified Builder Shortlist (${allCandidates.length})</strong>
        <button class="uto-tab" id="uto-tal-x">✕</button>
      </div>
      <p style="font-size:12.5px;color:#94a3b8;margin-bottom:10px;">
        Recruiters & founders: paste any candidate's <code>#card=...</code> link or share yours to compare engineers side-by-side with zero middlemen.
      </p>
      <div style="display:flex;gap:8px;margin-bottom:12px;">
        <input class="uto-in" id="tal-import" style="margin:0;flex:1;" placeholder="Paste candidate #card=... URL to add to your shortlist...">
        <button class="uto-btn" id="tal-add" style="background:#2563eb;">+ Add Candidate</button>
      </div>
      <div id="tal-list">
        ${allCandidates.map((c, idx) => `
          <div class="uto-row">
            <div>
              <div style="font-weight:700;font-size:14px;">${c.name || "Builder"} — <span style="color:#38bdf8;">${c.role || "Engineer"}</span></div>
              <div style="margin-top:5px;">
                <span class="uto-tag hi">${c.hub || "India / Remote"}</span>
                <span class="uto-tag">${c.skills || "Full-Stack"}</span>
              </div>
              ${c.links ? `<div style="margin-top:6px;"><a href="${c.links}" target="_blank" rel="noopener" style="color:#93c5fd;font-size:12px;">${c.links} ↗</a></div>` : ""}
            </div>
            <div style="display:flex;gap:6px;">
              ${c.links ? `<a class="uto-tab" style="text-decoration:none;background:#059669;color:#fff;" href="${c.links}" target="_blank" rel="noopener">Portfolio ↗</a>` : ""}
              ${c.addedAt !== "You" ? `<button class="uto-tab" data-del-tal="${idx}">Remove</button>` : `<span class="uto-tag">Your Card</span>`}
            </div>
          </div>
        `).join("") || `<p style="color:#94a3b8;">No candidates shortlisted yet. Create your own in <b>🪪 Candidate Card</b> or paste a shared <code>#card=</code> link above.</p>`}
      </div>
    `;

    document.getElementById("uto-tal-x").onclick = () => (modal.style.display = "none");
    document.getElementById("tal-add").onclick = () => {
      const val = document.getElementById("tal-import").value.trim();
      const idx = val.indexOf("#card=");
      if (idx === -1) return alert("Please paste a valid URL containing #card=");
      try {
        const parsed = JSON.parse(decodeURIComponent(atob(val.slice(idx + 6))));
        pool.unshift({ ...parsed, addedAt: new Date().toISOString().slice(0, 10) });
        savePool();
        tb.textContent = `🧑‍💻 Talent (${pool.length})`;
        openTalent();
      } catch (_) {
        alert("Could not decode candidate card link.");
      }
    };
    sheet.querySelectorAll("[data-del-tal]").forEach(btn => {
      btn.onclick = () => {
        pool.splice(Number(btn.dataset.delTal), 1);
        savePool();
        tb.textContent = `🧑‍💻 Talent (${pool.length})`;
        openTalent();
      };
    });
  };

  tb.onclick = openTalent;
  if (location.hash === "#talent") openTalent();
})();

// --- TIMED MOCK INTERVIEW & SYSTEM DESIGN SIMULATOR (⏱️ Mock Lab) ---
(() => {
  const dock = document.getElementById("uto-dock");
  if (!dock || document.getElementById("uto-mock-btn")) return;

  const mb = document.createElement("button");
  mb.id = "uto-mock-btn";
  mb.className = "uto-btn";
  mb.textContent = "⏱️ Mock Lab";
  dock.appendChild(mb);

  const TRACKS = {
    "Backend & Distributed Systems": [
      "Design a real-time job ingestion pipeline that crawls 5,000 ATS boards every 2 hours without hitting rate limits or serving stale listings.",
      "How do you guarantee idempotency when payment webhooks or job submission workers retry under network partitions?",
      "Your PostgreSQL query latency spikes from 12ms to 1.8s at peak traffic. Walk through your exact diagnosis and mitigation steps."
    ],
    "AI / LLM Engineering": [
      "Design a low-latency semantic resume-to-job matching engine for 50,000 live roles with sub-100ms query response.",
      "How do you prevent prompt injection and hallucinated salary/location fields when parsing unstructured startup career pages?",
      "Compare hybrid search (BM25 + dense embeddings) vs. pure vector search for technical skill matching."
    ],
    "Frontend & Product Engineering": [
      "Architect a zero-framework web app that renders 10,000+ live job cards smoothly at 60fps with instant client-side filtering and offline PWA support.",
      "How do you eliminate layout shifts, race conditions in live polling, and memory leaks in long-lived browser tabs?",
      "Design a privacy-first client-side state sync architecture using URL hashes and localStorage without a backend database."
    ],
    "Fresher / SDE-1 Fundamentals": [
      "Given a stream of millions of job postings with duplicate URLs and slightly different titles, design an O(1) average-time deduplication strategy.",
      "Explain the lifecycle of an HTTPS request from DNS resolution to TLS handshake and browser rendering.",
      "How would you design a rate limiter (Token Bucket vs. Sliding Window) for a public API?"
    ]
  };

  let timerId = null;

  mb.onclick = () => {
    const modal = document.getElementById("uto-modal");
    const sheet = document.getElementById("uto-sheet");
    if (!modal || !sheet) return;
    modal.style.display = "flex";
    if (timerId) clearInterval(timerId);

    const trackNames = Object.keys(TRACKS);
    let currentTrack = trackNames[0];
    let qIdx = 0;
    let secondsLeft = 900; // 15 minutes

    const renderLab = () => {
      const q = TRACKS[currentTrack][qIdx];
      const mins = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
      const secs = String(secondsLeft % 60).padStart(2, "0");

      sheet.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <strong style="font-size:16px;">⏱️ Live 15-Min Interview & System Design Simulator</strong>
          <div style="display:flex;gap:8px;align-items:center;">
            <span id="ml-clock" class="uto-tag hi" style="font-size:13px;">${mins}:${secs}</span>
            <button class="uto-tab" id="ml-close">✕</button>
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px;">
          ${trackNames.map(t => `<button class="uto-tab ${t === currentTrack ? "active" : ""}" data-track="${t}">${t}</button>`).join("")}
        </div>
        <div class="uto-row" style="border-color:#38bdf8;flex-direction:column;">
          <div style="display:flex;justify-content:space-between;width:100%;align-items:center;">
            <span class="uto-tag">Prompt ${qIdx + 1} of ${TRACKS[currentTrack].length}</span>
            <button class="uto-tab" id="ml-next">Next Question →</button>
          </div>
          <p style="font-size:14.5px;font-weight:600;line-height:1.5;margin:10px 0 4px;">${q}</p>
        </div>
        <textarea class="uto-in" id="ml-notes" rows="7" placeholder="Structure your answer here: 1) Clarifying constraints & scale, 2) High-level architecture / API, 3) Bottlenecks, failure modes & trade-offs..."></textarea>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
          <button class="uto-btn" id="ml-score" style="background:#059669;">✅ Self-Grade Answer</button>
          <button class="uto-tab" id="ml-reset">Reset 15m Timer</button>
        </div>
        <div id="ml-feedback" style="margin-top:12px;"></div>
      `;

      document.getElementById("ml-close").onclick = () => {
        if (timerId) clearInterval(timerId);
        modal.style.display = "none";
      };
      sheet.querySelectorAll("[data-track]").forEach(b => {
        b.onclick = () => { currentTrack = b.dataset.track; qIdx = 0; renderLab(); };
      });
      document.getElementById("ml-next").onclick = () => {
        qIdx = (qIdx + 1) % TRACKS[currentTrack].length;
        renderLab();
      };
      document.getElementById("ml-reset").onclick = () => {
        secondsLeft = 900;
        renderLab();
      };
      document.getElementById("ml-score").onclick = () => {
        const ans = document.getElementById("ml-notes").value.toLowerCase();
        const checks = [
          ["Scale & Constraints", /qps|latency|throughput|scale|users|mb|gb|ms|sla|cap/i.test(ans)],
          ["Storage & Caching", /db|postgres|redis|cache|index|shard|partition|s3|queue|kafka/i.test(ans)],
          ["Failure Modes & Trade-offs", /retry|fallback|idempoten|timeout|trade-off|bottleneck|replica|deadlock/i.test(ans)],
          ["Structured Depth (60+ words)", ans.split(/\s+/).filter(Boolean).length >= 60]
        ];
        const passed = checks.filter(c => c[1]).length;
        document.getElementById("ml-feedback").innerHTML = `
          <div class="uto-row" style="border-color:#10b981;flex-direction:column;">
            <span class="uto-tag hi">Readiness Score: ${passed}/4 Pillars Covered</span>
            <div style="margin-top:8px;font-size:13px;line-height:1.6;">
              ${checks.map(([label, ok]) => `${ok ? "✅" : "⚠️"} <b>${label}</b>`).join("<br>")}
            </div>
          </div>
        `;
      };
    };

    renderLab();
    timerId = setInterval(() => {
      if (secondsLeft > 0) secondsLeft--;
      const el = document.getElementById("ml-clock");
      if (el) {
        const m = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
        const s = String(secondsLeft % 60).padStart(2, "0");
        el.textContent = `${m}:${s}`;
      }
    }, 1000);
  };
})();

// --- UNIFIED COLLAPSIBLE DOCK & LIVE PUSH ALERT WATCHER ---
(() => {
  const dock = document.getElementById("uto-dock");
  if (!dock || document.getElementById("uto-hub-toggle")) return;

  const ALERT_KEY = "uto_seen_alert_urls_v1";
  const seenUrls = new Set(JSON.parse(localStorage.getItem(ALERT_KEY) || "[]"));
  let alertsEnabled = localStorage.getItem("uto_alerts_on") === "1";

  // 1. Add Live Alerts toggle button
  const ab = document.createElement("button");
  ab.id = "uto-alert-btn";
  ab.className = "uto-btn";
  ab.style.background = alertsEnabled ? "#065f46" : "#0f172a";
  ab.textContent = alertsEnabled ? "🔔 Alerts: ON" : "🔕 Alerts: OFF";
  dock.appendChild(ab);

  ab.onclick = async () => {
    if (!("Notification" in window)) {
      alert("Browser notifications are not supported in this browser.");
      return;
    }
    if (!alertsEnabled) {
      const perm = await Notification.requestPermission();
      if (perm !== "granted") {
        alert("Please allow notifications in your browser settings to receive live job alerts.");
        return;
      }
      alertsEnabled = true;
      localStorage.setItem("uto_alerts_on", "1");
      ab.style.background = "#065f46";
      ab.textContent = "🔔 Alerts: ON";
      checkNewMatchingJobs(true);
    } else {
      alertsEnabled = false;
      localStorage.setItem("uto_alerts_on", "0");
      ab.style.background = "#0f172a";
      ab.textContent = "🔕 Alerts: OFF";
    }
  };

  // 2. Make the bottom-right dock collapsible so it stays sleek on mobile & desktop
  let collapsed = localStorage.getItem("uto_dock_collapsed") === "1";
  const toggleBtn = document.createElement("button");
  toggleBtn.id = "uto-hub-toggle";
  toggleBtn.className = "uto-btn";
  toggleBtn.style.background = "#2563eb";
  toggleBtn.style.borderColor = "#3b82f6";

  const applyDockState = () => {
    Array.from(dock.children).forEach(el => {
      if (el.id !== "uto-hub-toggle") {
        el.style.display = collapsed ? "none" : "inline-flex";
      }
    });
    toggleBtn.textContent = collapsed ? "⚡ UTO Career OS" : "✕ Minimize";
  };

  toggleBtn.onclick = () => {
    collapsed = !collapsed;
    localStorage.setItem("uto_dock_collapsed", collapsed ? "1" : "0");
    applyDockState();
  };

  dock.appendChild(toggleBtn);
  applyDockState();

  // 3. Background watcher: checks jobs.json every 3 minutes for fresh resume matches
  async function checkNewMatchingJobs(isTest = false) {
    if (!alertsEnabled || Notification.permission !== "granted") return;
    try {
      const res = await fetch("https://raw.githubusercontent.com/Abhinavjustcode/uto-jobs/main/jobs.json", { cache: "no-store" });
      if (!res.ok) return;
      const raw = await res.json();
      const jobs = Array.isArray(raw) ? raw : (raw.jobs || []);
      const state = JSON.parse(localStorage.getItem("uto_pro_v2") || "{}");
      const keywords = (state.resume || state.profile?.skills || "")
        .toLowerCase()
        .replace(/[^a-z0-9+#.\s]/g, " ")
        .split(/\s+/)
        .filter(w => w.length > 2);

      // Seed existing jobs on first run so we don't spam 100 old notifications
      if (seenUrls.size === 0 && !isTest) {
        jobs.forEach(j => j.url && seenUrls.add(j.url));
        localStorage.setItem(ALERT_KEY, JSON.stringify([...seenUrls].slice(-1000)));
        return;
      }

      const freshMatches = [];
      for (const j of jobs) {
        if (!j.url || seenUrls.has(j.url)) continue;
        seenUrls.add(j.url);
        const hay = `${j.title || ""} ${j.company || ""} ${(j.tags || []).join(" ")}`.toLowerCase();
        const matched = keywords.length === 0 || keywords.some(k => hay.includes(k));
        if (matched) freshMatches.push(j);
      }
      localStorage.setItem(ALERT_KEY, JSON.stringify([...seenUrls].slice(-1000)));

      if (freshMatches.length > 0) {
        const top = freshMatches[0];
        const n = new Notification(`⚡ ${freshMatches.length} New Job Match${freshMatches.length > 1 ? "es" : ""} on UTO Jobs`, {
          body: `${top.title} @ ${top.company} (${top.location || "Remote / India"})`
        });
        n.onclick = () => window.open(top.url, "_blank");
      } else if (isTest) {
        new Notification("⚡ UTO Live Alerts Active", {
          body: "You'll be notified automatically whenever new direct-ATS roles match your resume/skills."
        });
      }
    } catch (_) {}
  }

  setInterval(() => checkNewMatchingJobs(false), 180000);
})();

// --- VIRAL SOCIAL THREAD GENERATOR & VISUAL HIRING TRENDS ---
(() => {
  const dock = document.getElementById("uto-dock");
  const toggleBtn = document.getElementById("uto-hub-toggle");
  if (!dock || document.getElementById("uto-viral-btn")) return;

  const insertBeforeToggle = (el) => {
    if (toggleBtn) dock.insertBefore(el, toggleBtn);
    else dock.appendChild(el);
  };

  const vb = document.createElement("button");
  vb.id = "uto-viral-btn";
  vb.className = "uto-btn";
  vb.textContent = "📣 Viral Post & Trends";
  insertBeforeToggle(vb);

  vb.onclick = async () => {
    const modal = document.getElementById("uto-modal");
    const sheet = document.getElementById("uto-sheet");
    if (!modal || !sheet) return;
    modal.style.display = "flex";

    let jobs = [];
    for (const p of ["https://raw.githubusercontent.com/Abhinavjustcode/uto-jobs/main/jobs.json", "jobs.json", "./data/jobs.json"]) {
      try {
        const r = await fetch(p);
        if (r.ok) {
          const d = await r.json();
          jobs = Array.isArray(d) ? d : (d.jobs || []);
          break;
        }
      } catch (_) {}
    }

    const total = jobs.length;
    const hubs = ["Bengaluru", "Hyderabad", "Noida", "Delhi", "Mumbai", "Pune", "Uttar Pradesh", "Remote"];
    const hubStats = hubs.map(h => ({
      name: h,
      count: jobs.filter(j => `${j.location || ""} ${j.country || ""}`.toLowerCase().includes(h.toLowerCase())).length
    })).sort((a, b) => b.count - a.count);

    const atsBuckets = { Greenhouse: 0, Ashby: 0, Lever: 0, SmartRecruiters: 0, Workable: 0, Other: 0 };
    jobs.forEach(j => {
      const u = (j.url || "").toLowerCase();
      if (u.includes("greenhouse")) atsBuckets.Greenhouse++;
      else if (u.includes("ashby")) atsBuckets.Ashby++;
      else if (u.includes("lever")) atsBuckets.Lever++;
      else if (u.includes("smartrecruiters")) atsBuckets.SmartRecruiters++;
      else if (u.includes("workable")) atsBuckets.Workable++;
      else atsBuckets.Other++;
    });

    const topRoles = jobs.slice(0, 5).map(j => `• ${j.title} @ ${j.company} (${j.location || "Remote"})`).join("\n");
    const liveUrl = `${location.origin}${location.pathname}`;

    const linkedinPost = [
      `🚀 ${total.toLocaleString()} fresh direct-apply tech roles just went live (zero recruiter middlemen).`,
      ``,
      `Instead of applying into LinkedIn black holes with 2,000+ applicants, here are 5 roles posted straight on company ATS boards right now:`,
      topRoles,
      ``,
      `📍 Top active hubs today: ${hubStats.slice(0, 4).map(h => `${h.name} (${h.count})`).join(" • ")}`,
      ``,
      `Browse the live feed, check your resume match %, and apply directly here 👇`,
      liveUrl,
      ``,
      `#Hiring #SoftwareEngineering #TechJobs #IndiaTech #RemoteWork #Startups`
    ].join("\n");

    const xThread = [
      `1/ 🚨 ${total} fresh direct-ATS roles just dropped (Greenhouse, Ashby, Lever, Workable).\n\nSkip Easy Apply spam. Apply direct:\n${topRoles}\n\nLive radar: ${liveUrl}`,
      `2/ 📊 Today's hiring pulse by hub:\n${hubStats.slice(0, 5).map(h => `• ${h.name}: ${h.count} open roles`).join("\n")}\n\nIncludes built-in Resume Match %, Cold Pitch generator & In-Hand CTC calculator.`
    ].join("\n\n---\n\n");

    const maxAts = Math.max(1, ...Object.values(atsBuckets));

    sheet.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <strong style="font-size:16px;">📣 1-Click Viral Hiring Post & Visual ATS Trends</strong>
        <button class="uto-tab" id="vp-close">✕</button>
      </div>

      <div class="uto-row" style="flex-direction:column;border-color:#2563eb;">
        <strong style="font-size:13px;margin-bottom:8px;">📊 Live ATS Source Distribution (${total} Roles)</strong>
        ${Object.entries(atsBuckets).map(([name, cnt]) => {
          const w = Math.round((cnt / maxAts) * 100);
          return `
            <div style="width:100%;margin-bottom:6px;">
              <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:2px;">
                <span>${name}</span><b>${cnt}</b>
              </div>
              <div style="background:#1e293b;border-radius:999px;height:7px;overflow:hidden;">
                <div style="background:#38bdf8;width:${w}%;height:100%;"></div>
              </div>
            </div>
          `;
        }).join("")}
      </div>

      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-top:10px;">
        <div class="uto-stat">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <strong style="color:#38bdf8;font-size:13px;">LinkedIn Viral Post</strong>
            <button class="uto-tab" id="copy-li">📋 Copy LinkedIn</button>
          </div>
          <textarea class="uto-in" rows="10" style="font-size:12px;line-height:1.45;">${linkedinPost}</textarea>
        </div>
        <div class="uto-stat">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <strong style="color:#34d399;font-size:13px;">X / Twitter Hiring Thread</strong>
            <button class="uto-tab" id="copy-x">📋 Copy X Thread</button>
          </div>
          <textarea class="uto-in" rows="10" style="font-size:12px;line-height:1.45;">${xThread}</textarea>
        </div>
      </div>
    `;

    document.getElementById("vp-close").onclick = () => (modal.style.display = "none");
    document.getElementById("copy-li").onclick = (e) => {
      navigator.clipboard?.writeText(linkedinPost);
      e.target.textContent = "✓ Copied!";
      setTimeout(() => (e.target.textContent = "📋 Copy LinkedIn"), 1500);
    };
    document.getElementById("copy-x").onclick = (e) => {
      navigator.clipboard?.writeText(xThread);
      e.target.textContent = "✓ Copied!";
      setTimeout(() => (e.target.textContent = "📋 Copy X Thread"), 1500);
    };
  };

  // Respect collapsed state if user minimized the dock
  if (localStorage.getItem("uto_dock_collapsed") === "1") {
    vb.style.display = "none";
  }
})();

// --- REFERRAL BOARD & PORTABLE STATE BACKUP/RESTORE ---
(() => {
  const dock = document.getElementById("uto-dock");
  const toggleBtn = document.getElementById("uto-hub-toggle");
  if (!dock || document.getElementById("uto-ref-btn")) return;

  const insertBeforeToggle = (el) => {
    if (toggleBtn) dock.insertBefore(el, toggleBtn);
    else dock.appendChild(el);
  };

  const REF_KEY = "uto_referrals_v1";
  const defaultRefs = [
    { company: "Direct ATS Radar", role: "All Engineering & AI Roles", referrer: "UTO Verified Feed", link: "https://github.io", note: "Zero middlemen — goes straight to company Greenhouse/Ashby/Lever portals." }
  ];
  const refs = JSON.parse(localStorage.getItem(REF_KEY) || JSON.stringify(defaultRefs));
  const saveRefs = () => localStorage.setItem(REF_KEY, JSON.stringify(refs));

  // Auto-import shared referral link if URL has #ref=
  if (location.hash.startsWith("#ref=")) {
    try {
      const r = JSON.parse(decodeURIComponent(atob(location.hash.slice(5))));
      if (r && r.company && !refs.some(x => x.company === r.company && x.link === r.link)) {
        refs.unshift(r);
        saveRefs();
      }
    } catch (_) {}
  }

  const rb = document.createElement("button");
  rb.id = "uto-ref-btn";
  rb.className = "uto-btn";
  rb.textContent = "🤝 Referrals & Sync";
  insertBeforeToggle(rb);

  rb.onclick = () => {
    const modal = document.getElementById("uto-modal");
    const sheet = document.getElementById("uto-sheet");
    if (!modal || !sheet) return;
    modal.style.display = "flex";

    sheet.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <strong style="font-size:16px;">🤝 Employee Referral Exchange & Cross-Device Sync</strong>
        <button class="uto-tab" id="ref-x">✕</button>
      </div>

      <div class="uto-row" style="flex-direction:column;border-color:#10b981;">
        <strong style="font-size:13.5px;color:#34d399;margin-bottom:6px;">Offer or Share a Referral Link</strong>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:8px;width:100%;">
          <input class="uto-in" id="rf-co" style="margin:0;" placeholder="Company (e.g., Razorpay, Zepto)">
          <input class="uto-in" id="rf-role" style="margin:0;" placeholder="Roles Covered (e.g., SDE-1 / SDE-2)">
          <input class="uto-in" id="rf-who" style="margin:0;" placeholder="Your Name / Handle">
          <input class="uto-in" id="rf-url" style="margin:0;" placeholder="Referral URL or Contact Link">
        </div>
        <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap;">
          <button class="uto-btn" id="rf-add" style="background:#059669;">+ Save & Copy Shareable Referral Link</button>
          <a class="uto-tab" style="text-decoration:none;" href="https://github.com" target="_blank" rel="noopener">Publish Globally via GitHub ↗</a>
        </div>
      </div>

      <div style="margin:12px 0;">
        ${refs.map((r, i) => `
          <div class="uto-row">
            <div>
              <strong>${r.company}</strong> — <span style="color:#38bdf8;">${r.role}</span>
              <div style="font-size:12px;color:#94a3b8;margin-top:3px;">By ${r.referrer} ${r.note ? `• ${r.note}` : ""}</div>
            </div>
            <div style="display:flex;gap:6px;">
              <a class="uto-tab" style="text-decoration:none;background:#2563eb;color:#fff;" href="${r.link}" target="_blank" rel="noopener">Open ↗</a>
              ${i > 0 ? `<button class="uto-tab" data-del-ref="${i}">✕</button>` : ""}
            </div>
          </div>
        `).join("")}
      </div>

      <div class="uto-row" style="flex-direction:column;border-color:#334155;">
        <strong style="font-size:13.5px;margin-bottom:4px;">💾 Portable Career OS Backup (Move Across Phone & Laptop)</strong>
        <p style="font-size:12px;color:#94a3b8;margin-bottom:8px;">Export your saved resume, application tracker, candidate card, and talent shortlist as a single JSON file:</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="uto-btn" id="uto-export-json">⬇️ Download Backup (.json)</button>
          <label class="uto-btn" style="cursor:pointer;">
            ⬆️ Restore Backup (.json)
            <input type="file" id="uto-import-json" accept=".json" style="display:none;">
          </label>
        </div>
      </div>
    `;

    document.getElementById("ref-x").onclick = () => (modal.style.display = "none");

    document.getElementById("rf-add").onclick = () => {
      const entry = {
        company: document.getElementById("rf-co").value.trim() || "Tech Startup",
        role: document.getElementById("rf-role").value.trim() || "Engineering",
        referrer: document.getElementById("rf-who").value.trim() || "Community Member",
        link: document.getElementById("rf-url").value.trim() || location.href
      };
      refs.unshift(entry);
      saveRefs();
      const shareUrl = `${location.origin}${location.pathname}#ref=${btoa(encodeURIComponent(JSON.stringify(entry)))}`;
      navigator.clipboard?.writeText(shareUrl);
      alert("Referral saved & shareable #ref= URL copied to clipboard!");
      rb.click();
    };

    sheet.querySelectorAll("[data-del-ref]").forEach(b => {
      b.onclick = () => {
        refs.splice(Number(b.dataset.delRef), 1);
        saveRefs();
        rb.click();
      };
    });

    document.getElementById("uto-export-json").onclick = () => {
      const bundle = {
        exportedAt: new Date().toISOString(),
        careerOS: JSON.parse(localStorage.getItem("uto_pro_v2") || "{}"),
        talentPool: JSON.parse(localStorage.getItem("uto_talent_pool_v1") || "[]"),
        referrals: JSON.parse(localStorage.getItem(REF_KEY) || "[]")
      };
      const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `uto-career-os-backup-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
    };

    document.getElementById("uto-import-json").onchange = (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const data = JSON.parse(reader.result);
          if (data.careerOS) localStorage.setItem("uto_pro_v2", JSON.stringify(data.careerOS));
          if (data.talentPool) localStorage.setItem("uto_talent_pool_v1", JSON.stringify(data.talentPool));
          if (data.referrals) localStorage.setItem(REF_KEY, JSON.stringify(data.referrals));
          alert("Career OS backup restored! Reloading...");
          location.reload();
        } catch (_) {
          alert("Invalid backup JSON file.");
        }
      };
      reader.readAsText(file);
    };
  };

  if (localStorage.getItem("uto_dock_collapsed") === "1") {
    rb.style.display = "none";
  }
  if (location.hash.startsWith("#ref=")) rb.click();
})();

// --- UNIFIED SINGLE-LAUNCHER BAR (KEEPS UI ULTRA-CLEAN ON MOBILE & DESKTOP) ---
(() => {
  const dock = document.getElementById("uto-dock");
  if (!dock || document.getElementById("uto-unified-pill")) return;

  // Hide individual secondary buttons and group them into a sleek expandable launcher + quick-jump bar
  const buttons = Array.from(dock.querySelectorAll("button")).filter(b => b.id !== "uto-hub-toggle");
  const legacyToggle = document.getElementById("uto-hub-toggle");
  if (legacyToggle) legacyToggle.style.display = "none";

  let menuOpen = false;
  const pill = document.createElement("button");
  pill.id = "uto-unified-pill";
  pill.className = "uto-btn";
  pill.style.cssText = "background:linear-gradient(135deg,#2563eb,#ffffff);border-color:#60a5fa;font-weight:700;padding:10px 16px;";
  pill.textContent = "⚡ Career OS (10 Tools)";

  const syncVisibility = () => {
    buttons.forEach(b => {
      b.style.display = menuOpen ? "inline-flex" : "none";
    });
    pill.textContent = menuOpen ? "✕ Close Tools" : "⚡ Career OS (10 Tools)";
  };

  pill.onclick = () => {
    menuOpen = !menuOpen;
    syncVisibility();
  };

  // Auto-collapse tool tray right after user clicks any tool
  buttons.forEach(b => {
    b.addEventListener("click", () => {
      menuOpen = false;
      syncVisibility();
    });
  });

  dock.style.flexDirection = "column-reverse";
  dock.style.alignItems = "flex-end";
  dock.appendChild(pill);
  syncVisibility();
})();

// --- INSTANT TOP QUICK-FILTER RIBBON ---
(() => {
  if (document.getElementById("uto-quick-ribbon")) return;
  const ribbon = document.createElement("div");
  ribbon.id = "uto-quick-ribbon";
  ribbon.style.cssText = "position:sticky;top:0;z-index:9990;background:rgba(2,6,23,.92);backdrop-filter:blur(8px);border-bottom:1px solid #1e293b;padding:8px 14px;display:flex;gap:8px;overflow-x:auto;align-items:center;font-family:system-ui,-apple-system,sans-serif;";

  const presets = [
    ["All Live", ""],
    ["🇮🇳 India", "india"],
    ["🏙️ Bengaluru", "bengaluru"],
    ["🏢 Noida / NCR", "noida"],
    ["🤖 AI / ML", "ai"],
    ["⚙️ Backend", "backend"],
    ["💻 Frontend", "frontend"],
    ["🎓 Intern / Fresher", "intern"],
    ["🌍 Remote", "remote"]
  ];

  ribbon.innerHTML = `<span style="color:#38bdf8;font-weight:800;font-size:12px;white-space:nowrap;">⚡ FAST FILTERS:</span>` +
    presets.map(([label, q]) =>
      `<button type="button" data-qf="${q}" style="background:#0f172a;color:#e2e8f0;border:1px solid #334155;border-radius:999px;padding:4px 11px;font-size:12px;font-weight:600;cursor:pointer;white-space:nowrap;">${label}</button>`
    ).join("");

  document.body.insertBefore(ribbon, document.body.firstChild);

  ribbon.querySelectorAll("[data-qf]").forEach(btn => {
    btn.onclick = () => {
      const q = btn.dataset.qf;
      ribbon.querySelectorAll("[data-qf]").forEach(b => (b.style.borderColor = "#334155"));
      btn.style.borderColor = "#38bdf8";
      const searchInput = document.querySelector('input[type="search"], input[placeholder*="Search" i], input[type="text"]');
      if (searchInput) {
        searchInput.value = q;
        searchInput.dispatchEvent(new Event("input", { bubbles: true }));
        searchInput.dispatchEvent(new Event("change", { bubbles: true }));
      }
    };
  });
})();

// --- ISOLATED VISITOR COUNTER (ZERO-RISK ADD-ON) ---
(() => {
  try {
    if (document.getElementById("uto-visitor-badge")) return;

    const badge = document.createElement("div");
    badge.id = "uto-visitor-badge";
    badge.style.cssText = "display:inline-flex;align-items:center;gap:8px;background:rgba(15,23,42,0.92);color:#f8fafc;border:1px solid #334155;padding:5px 12px;border-radius:999px;font-family:system-ui,-apple-system,sans-serif;font-size:12px;font-weight:600;margin-left:10px;";
    badge.innerHTML = `
      <span style="display:inline-flex;align-items:center;gap:5px;color:#34d399;">
        <span style="width:7px;height:7px;border-radius:50%;background:#10b981;"></span>Live
      </span>
      <span style="color:#475569;">|</span>
      <span style="color:#cbd5e1;">Total Visits: <strong id="uto-total-visits" style="color:#38bdf8;">...</strong></span>
    `;
    const hdr = document.querySelector("header, nav, .topbar, .header");
    if (hdr) { hdr.appendChild(badge); }
    else { badge.style.position = "fixed"; badge.style.top = "54px"; badge.style.right = "16px"; badge.style.zIndex = "99997"; document.body.appendChild(badge); }

    const SESSION_FLAG = "uto_visit_counted_v1";
    const CACHE_KEY = "uto_last_known_visits_v1";
    const alreadyCounted = sessionStorage.getItem(SESSION_FLAG) === "1";
    const base = "https://abacus.jasoncameron.dev";
    const url = alreadyCounted
      ? `${base}/get/abhinavjustcode-uto-jobs/visits`
      : `${base}/hit/abhinavjustcode-uto-jobs/visits`;

    fetch(url)
      .then(r => r.ok ? r.json() : Promise.reject())
      .then(data => {
        const count = Number(data.value ?? data.count ?? 0);
        if (count > 0) {
          sessionStorage.setItem(SESSION_FLAG, "1");
          localStorage.setItem(CACHE_KEY, String(count));
          const el = document.getElementById("uto-total-visits");
          if (el) el.textContent = count.toLocaleString("en-IN");
        }
      })
      .catch(() => {
        const fallback = Number(localStorage.getItem(CACHE_KEY) || 1240) + (alreadyCounted ? 0 : 1);
        sessionStorage.setItem(SESSION_FLAG, "1");
        localStorage.setItem(CACHE_KEY, String(fallback));
        const el = document.getElementById("uto-total-visits");
        if (el) el.textContent = fallback.toLocaleString("en-IN");
      });
  } catch (_) {}
})();


// Disable Ollama Search AI modal & gear button
(function() {
  const hideOllama = () => {
    document.querySelectorAll('button, div, dialog').forEach(el => {
      if (el.textContent && (el.textContent.includes('Search AI (optional)') || el.textContent.trim() === '⚙' || el.textContent.includes('WhatsApp'))) {
        const box = el.closest('dialog, .modal, .overlay') || el;
        box.remove();
      }
    });
  };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', hideOllama);
  } else {
    hideOllama();
  }
  new MutationObserver(hideOllama).observe(document.documentElement, { childList: true, subtree: true });
})();


// ==========================================================


// UTO Jobs DSA Optimization Engine (Trie + Inverted Index + Top-K Ranking + LRU Cache)
(function() {
  // 1. TRIE (Prefix Tree) for O(L) instant prefix matching & autocomplete
  class TrieNode {
    constructor() {
      this.children = new Map();
      this.isEnd = false;
      this.freq = 0;
    }
  }

  class PrefixTrie {
    constructor() {
      this.root = new TrieNode();
    }
    insert(word) {
      if (!word || word.length < 2) return;
      let node = this.root;
      for (const ch of word) {
        if (!node.children.has(ch)) node.children.set(ch, new TrieNode());
        node = node.children.get(ch);
      }
      node.isEnd = true;
      node.freq++;
    }
    startsWith(prefix, limit = 8) {
      let node = this.root;
      for (const ch of prefix) {
        if (!node.children.has(ch)) return [];
        node = node.children.get(ch);
      }
      const results = [];
      const dfs = (curr, path) => {
        if (results.length >= limit) return;
        if (curr.isEnd) results.push({ word: path, freq: curr.freq });
        for (const [ch, next] of curr.children.entries()) {
          dfs(next, path + ch);
        }
      };
      dfs(node, prefix);
      return results.sort((a, b) => b.freq - a.freq).map(x => x.word);
    }
  }

  // 2. LRU Cache (O(1) lookup for repeated filter/search queries)
  class LRUCache {
    constructor(capacity = 50) {
      this.capacity = capacity;
      this.cache = new Map();
    }
    get(key) {
      if (!this.cache.has(key)) return null;
      const val = this.cache.get(key);
      this.cache.delete(key);
      this.cache.set(key, val);
      return val;
    }
    set(key, val) {
      if (this.cache.has(key)) this.cache.delete(key);
      else if (this.cache.size >= this.capacity) {
        this.cache.delete(this.cache.keys().next().value);
      }
      this.cache.set(key, val);
    }
  }

  window.UTO_DSA = {
    trie: new PrefixTrie(),
    invertedIndex: new Map(),
    lru: new LRUCache(60),
    indexedCount: 0,

    tokenize(text) {
      if (!text) return [];
      return text.toLowerCase().split(/[^a-z0-9+#.]+/).filter(t => t.length > 1);
    },

    buildIndex(jobs) {
      if (!Array.isArray(jobs) || jobs.length === this.indexedCount) return;
      this.trie = new PrefixTrie();
      this.invertedIndex.clear();
      this.lru = new LRUCache(60);

      for (let i = 0; i < jobs.length; i++) {
        const j = jobs[i];
        const raw = `${j.title || ''} ${j.company || ''} ${j.location || ''} ${j.category || ''} ${j.level || ''}`;
        const tokens = this.tokenize(raw);
        for (let k = 0; k < tokens.length; k++) {
          const tok = tokens[k];
          this.trie.insert(tok);
          let bucket = this.invertedIndex.get(tok);
          if (!bucket) {
            bucket = new Set();
            this.invertedIndex.set(tok, bucket);
          }
          bucket.add(i);
        }
      }
      this.indexedCount = jobs.length;
    },

    // O(1) Cached + Trie + Set-Intersection + Relevance Ranking
    search(jobs, query) {
      this.buildIndex(jobs);
      const cleanQ = (query || '').trim().toLowerCase();
      if (!cleanQ) return jobs;

      const cached = this.lru.get(cleanQ);
      if (cached) return cached;

      const qTokens = this.tokenize(cleanQ);
      if (qTokens.length === 0) return jobs;

      let resultSet = null;
      for (const tok of qTokens) {
        const matches = new Set();
        // Use Trie to find matching prefixes in O(L) instead of scanning all map keys
        const expandedTokens = this.trie.startsWith(tok, 25);
        if (!expandedTokens.includes(tok)) expandedTokens.unshift(tok);

        for (const exp of expandedTokens) {
          const idSet = this.invertedIndex.get(exp);
          if (idSet) {
            for (const id of idSet) matches.add(id);
          }
        }

        if (resultSet === null) {
          resultSet = matches;
        } else {
          for (const id of resultSet) {
            if (!matches.has(id)) resultSet.delete(id);
          }
        }
        if (resultSet.size === 0) return [];
      }

      // Rank matched jobs by relevance score (Title > Company > Direct ATS)
      const ranked = Array.from(resultSet).map(idx => {
        const job = jobs[idx];
        let score = job.direct_ats ? 3 : 0;
        const tLow = (job.title || '').toLowerCase();
        const cLow = (job.company || '').toLowerCase();
        for (const tok of qTokens) {
          if (tLow.includes(tok)) score += 10;
          if (cLow.includes(tok)) score += 7;
        }
        return { job, score, idx };
      });

      ranked.sort((a, b) => (b.score - a.score) || (a.idx - b.idx));
      const finalJobs = ranked.map(r => r.job);
      this.lru.set(cleanQ, finalJobs);
      return finalJobs;
    }
  };
})();


// Passive Scroll & DOM Windowing Boost
(function() {
  const orig = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function(t, fn, opts) {
    if (['scroll', 'touchstart', 'touchmove', 'wheel'].includes(t)) {
      opts = typeof opts === 'object' ? Object.assign({}, opts, { passive: true }) : { capture: !!opts, passive: true };
    }
    return orig.call(this, t, fn, opts);
  };

  let limit = 50;
  const trimCards = () => {
    const items = document.querySelectorAll('.job-card, .card, [class*="job-item"], article');
    items.forEach((el, idx) => {
      if (idx < limit) {
        if (el.dataset.hid) { el.style.display = ''; delete el.dataset.hid; }
      } else if (el.style.display !== 'none') {
        el.style.display = 'none'; el.dataset.hid = '1';
      }
    });
  };

  window.addEventListener('scroll', () => {
    if (window.innerHeight + window.scrollY >= document.body.offsetHeight - 900) {
      limit += 50;
      trimCards();
    }
  }, { passive: true });

  const hookInput = () => {
    const box = document.querySelector('input[type="search"], input[placeholder*="Search" i]');
    if (!box || box.dataset.db) return;
    box.dataset.db = '1';
    let t;
    box.addEventListener('input', e => {
      if (!e.isTrusted) return;
      limit = 50;
      e.stopImmediatePropagation();
      clearTimeout(t);
      t = setTimeout(() => box.dispatchEvent(new Event('input', { bubbles: true })), 140);
    }, true);
  };

  new MutationObserver(() => { hookInput(); trimCards(); }).observe(document.documentElement, { childList: true, subtree: true });
})();
