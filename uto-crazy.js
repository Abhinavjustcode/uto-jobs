// ============================================================================
// UTO JOBS — CRAZY MODE: Command Palette (Cmd+K), Live Radar & ATS Match Engine
// ============================================================================
(function() {
  const style = document.createElement('style');
  style.textContent = `
    #uto-radar-bar {
      max-width: 980px; margin: 0.75rem auto 1.25rem; padding: 0.65rem 1rem;
      background: linear-gradient(90deg, rgba(30,31,32,0.95), rgba(24,26,32,0.95));
      border: 1px solid #333537; border-radius: 14px;
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.65rem;
      font-size: 0.8rem; color: #e3e3e3;
    }
    .uto-radar-pill {
      background: #282a2c; border: 1px solid #3c4043; color: #8ab4f8;
      padding: 0.25rem 0.65rem; border-radius: 999px; cursor: pointer; font-weight: 500;
      transition: all 0.15s ease;
    }
    .uto-radar-pill:hover { background: #8ab4f8; color: #062e6f; border-color: #8ab4f8; }
    #uto-cmd-overlay {
      position: fixed; inset: 0; background: rgba(0,0,0,0.72); z-index: 99999;
      display: none; align-items: flex-start; justify-content: center; padding-top: 10vh;
    }
    #uto-cmd-box {
      width: 92%; max-width: 580px; background: #1e1f20; border: 1px solid #5f6368;
      border-radius: 18px; box-shadow: 0 24px 60px rgba(0,0,0,0.65); overflow: hidden;
    }
    #uto-cmd-input {
      width: 100%; padding: 1rem 1.25rem; background: transparent; border: none;
      border-bottom: 1px solid #333537; color: #fff; font-size: 1rem; outline: none;
    }
    #uto-cmd-results { max-height: 340px; overflow-y: auto; padding: 0.5rem; }
    .uto-cmd-item {
      padding: 0.65rem 0.9rem; border-radius: 10px; cursor: pointer;
      display: flex; justify-content: space-between; align-items: center; color: #e3e3e3; font-size: 0.9rem;
    }
    .uto-cmd-item:hover { background: #282a2c; color: #8ab4f8; }
    .uto-match-badge {
      display: inline-block; margin-left: 0.5rem; padding: 0.15rem 0.55rem;
      border-radius: 999px; font-size: 0.72rem; font-weight: 700;
      background: rgba(129, 201, 149, 0.16); color: #81c995; border: 1px solid rgba(129, 201, 149, 0.4);
    }
    #uto-kbd-hint {
      position: fixed; bottom: 14px; left: 16px; z-index: 9990;
      background: #1e1f20; border: 1px solid #3c4043; color: #9aa0a6;
      padding: 0.35rem 0.75rem; border-radius: 999px; font-size: 0.75rem; cursor: pointer;
    }
    #uto-kbd-hint kbd {
      background: #282a2c; color: #e3e3e3; padding: 0.1rem 0.35rem; border-radius: 4px; font-family: monospace;
    }
  `;
  document.head.appendChild(style);

  let cachedJobs = [];

  async function loadJobsData() {
    if (cachedJobs.length) return cachedJobs;
    try {
      const res = await fetch('https://raw.githubusercontent.com/Abhinavjustcode/uto-jobs/main/jobs.json');
      const data = await res.json();
      cachedJobs = Array.isArray(data) ? data : (data.jobs || []);
      if (window.UTO_DSA) window.UTO_DSA.buildIndex(cachedJobs);
    } catch (e) {}
    return cachedJobs;
  }

  function triggerMainSearch(term) {
    const input = document.querySelector('input[type="search"], input[placeholder*="Search" i], input[type="text"]');
    if (!input) return;
    input.value = term;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
    input.focus();
  }

  // 1. Live Market Radar Bar (Top Hiring Companies + Instant Resume Match)
  async function injectRadarBar() {
    if (document.getElementById('uto-radar-bar')) return;
    const jobs = await loadJobsData();
    if (!jobs.length) return;

    const compCounts = new Map();
    let remoteCount = 0;
    for (const j of jobs) {
      if (j.remote) remoteCount++;
      const c = (j.company || '').trim();
      if (c && c.length > 1) compCounts.set(c, (compCounts.get(c) || 0) + 1);
    }
    const topCompanies = Array.from(compCounts.entries()).sort((a, b) => b[1] - a[1]).slice(0, 4);
    const remotePct = Math.round((remoteCount / jobs.length) * 100);

    const anchor = document.querySelector('input[type="search"], input[placeholder*="Search" i]')?.closest('div, form, section');
    if (!anchor || !anchor.parentElement) return;

    const bar = document.createElement('div');
    bar.id = 'uto-radar-bar';
    bar.innerHTML = `
      <div style="display:flex;align-items:center;gap:0.45rem;flex-wrap:wrap;">
        <span style="color:#81c995;font-weight:600;">🔥 Live Hiring Radar:</span>
        ${topCompanies.map(([name, cnt]) => `<span class="uto-radar-pill" data-q="${name}">${name} (${cnt})</span>`).join('')}
        <span class="uto-radar-pill" data-q="Remote">🌍 ${remotePct}% Remote</span>
      </div>
      <div style="display:flex;align-items:center;gap:0.5rem;">
        <button id="uto-resume-btn" class="uto-radar-pill" style="background:#a8c7fa;color:#062e6f;border:none;font-weight:600;">⚡ Match My Skills</button>
        <button id="uto-cmd-trigger" class="uto-radar-pill">⌘K Quick Jump</button>
      </div>
    `;
    anchor.parentElement.insertBefore(bar, anchor.nextSibling);

    bar.querySelectorAll('[data-q]').forEach(el => {
      el.addEventListener('click', () => triggerMainSearch(el.dataset.q));
    });

    document.getElementById('uto-cmd-trigger').addEventListener('click', openCmdPalette);
    document.getElementById('uto-resume-btn').addEventListener('click', runSkillMatcher);
  }

  // 2. ATS Skill Match Scorer (Jaccard / Token Overlap on visible job cards)
  function runSkillMatcher() {
    const saved = localStorage.getItem('uto_user_skills') || '';
    const raw = prompt('Enter your top skills (comma separated, e.g. React, Python, Node, AWS, SQL):', saved);
    if (raw === null) return;
    localStorage.setItem('uto_user_skills', raw);
    const skills = raw.toLowerCase().split(/[,\s]+/).filter(s => s.length > 1);
    if (!skills.length) return;

    document.querySelectorAll('.job-card, .card, [class*="job-item"], article').forEach(card => {
      const old = card.querySelector('.uto-match-badge');
      if (old) old.remove();
      const text = card.textContent.toLowerCase();
      let hits = 0;
      for (const s of skills) if (text.includes(s)) hits++;
      if (hits > 0) {
        const pct = Math.min(99, Math.round(55 + (hits / skills.length) * 44));
        const h = card.querySelector('h2, h3, a');
        if (h) {
          const badge = document.createElement('span');
          badge.className = 'uto-match-badge';
          badge.textContent = `${pct}% Skill Match`;
          h.appendChild(badge);
        }
      }
    });
  }

  // 3. Cmd+K / Ctrl+K Spotlight Command Palette powered by Prefix Trie
  function buildCmdPalette() {
    if (document.getElementById('uto-cmd-overlay')) return;
    const overlay = document.createElement('div');
    overlay.id = 'uto-cmd-overlay';
    overlay.innerHTML = `
      <div id="uto-cmd-box">
        <input id="uto-cmd-input" type="text" placeholder="Type role, company, or city (Trie instant search)..." autocomplete="off" />
        <div id="uto-cmd-results"></div>
      </div>
    `;
    document.body.appendChild(overlay);

    const hint = document.createElement('div');
    hint.id = 'uto-kbd-hint';
    hint.innerHTML = 'Press <kbd>⌘K</kbd> or <kbd>Ctrl+K</kbd> for Spotlight Search';
    hint.onclick = openCmdPalette;
    document.body.appendChild(hint);

    overlay.addEventListener('click', (e) => { if (e.target === overlay) overlay.style.display = 'none'; });

    const inp = document.getElementById('uto-cmd-input');
    const resBox = document.getElementById('uto-cmd-results');

    const renderSuggestions = async (val) => {
      const jobs = await loadJobsData();
      const q = (val || '').trim().toLowerCase();
      let items = [];

      if (!q) {
        items = [
          { label: '🇮🇳 All India Tech Jobs', q: 'India', tag: 'Hub' },
          { label: '💻 Worldwide Remote Roles', q: 'Remote', tag: 'Filter' },
          { label: '🎓 2026 Freshers & Internships', q: 'Intern', tag: 'Track' },
          { label: '🤖 AI / ML & LLM Engineering', q: 'AI', tag: 'Hot' },
          { label: '📍 Bengaluru Startup & Tech Roles', q: 'Bengaluru', tag: 'City' }
        ];
      } else {
        // Use Trie prefix suggestions + top matching live jobs
        const trieWords = (window.UTO_DSA && window.UTO_DSA.trie) ? window.UTO_DSA.trie.startsWith(q, 4) : [];
        trieWords.forEach(w => items.push({ label: `🔍 Search "${w}"`, q: w, tag: 'Trie Match' }));

        const matchedJobs = (window.UTO_DSA ? window.UTO_DSA.search(jobs, q) : jobs).slice(0, 6);
        matchedJobs.forEach(j => {
          items.push({ label: `${j.title} — ${j.company}`, url: j.url, tag: j.location || 'Direct ATS' });
        });
      }

      resBox.innerHTML = items.map(it => `
        <div class="uto-cmd-item" data-q="${it.q || ''}" data-url="${it.url || ''}">
          <span>${it.label}</span>
          <span style="font-size:0.75rem;color:#9aa0a6;background:#131314;padding:0.2rem 0.55rem;border-radius:999px;">${it.tag}</span>
        </div>
      `).join('');

      resBox.querySelectorAll('.uto-cmd-item').forEach(row => {
        row.onclick = () => {
          overlay.style.display = 'none';
          if (row.dataset.url) window.open(row.dataset.url, '_blank', 'noopener');
          else triggerMainSearch(row.dataset.q);
        };
      });
    };

    inp.addEventListener('input', () => renderSuggestions(inp.value));
    renderSuggestions('');
  }

  function openCmdPalette() {
    buildCmdPalette();
    const overlay = document.getElementById('uto-cmd-overlay');
    overlay.style.display = 'flex';
    const inp = document.getElementById('uto-cmd-input');
    inp.value = '';
    inp.focus();
  }

  document.addEventListener('keydown', (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      openCmdPalette();
    } else if (e.key === 'Escape') {
      const ov = document.getElementById('uto-cmd-overlay');
      if (ov) ov.style.display = 'none';
    }
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => { injectRadarBar(); buildCmdPalette(); });
  } else {
    injectRadarBar();
    buildCmdPalette();
  }
})();
