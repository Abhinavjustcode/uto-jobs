// Moves the soft highlight on glass surfaces with the pointer. Cosmetic only.
if (matchMedia("(hover: hover)").matches && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
  let frame = 0;
  document.addEventListener("pointermove", (e) => {
    const el = e.target.closest && e.target.closest(".job, .hub-box, header, .plat-card");
    if (!el || frame) return;
    frame = requestAnimationFrame(() => {
      const r = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${e.clientX - r.left}px`);
      el.style.setProperty("--my", `${e.clientY - r.top}px`);
      frame = 0;
    });
  }, { passive: true });
}

// Live sky: dawn, day, dusk or night from the viewer's own clock, with a button to override it.
(() => {
  const MODES = ["auto", "day", "night"];
  const LABEL = { auto: "🌓 Auto", day: "☀️ Day", night: "🌙 Night" };
  let mode = "auto";
  try { const saved = localStorage.getItem("uto_sky"); if (MODES.includes(saved)) mode = saved; } catch {}
  const orb = document.createElement("div");
  orb.className = "sky-orb";
  document.body.appendChild(orb);
  const btn = document.createElement("button");
  btn.type = "button";
  const host = document.querySelector("header .right") || document.querySelector("header");
  if (host) host.appendChild(btn);
  function paint() {
    const now = new Date();
    const h = now.getHours() + now.getMinutes() / 60;
    const live = h >= 5 && h < 8 ? "dawn" : h >= 8 && h < 17 ? "day" : h >= 17 && h < 19 ? "dusk" : "night";
    const sky = mode === "auto" ? live : mode;
    document.documentElement.dataset.sky = sky;
    // Sun from 6 to 18, moon from 18 to 6, moving left to right along an arc.
    const night = sky === "night";
    let t = (((h - (night ? 18 : 6)) % 24) + 24) % 24 / 12;
    if (t > 1) t = 0.5; // button forced the other half of the day: park it in the middle
    orb.style.left = "calc(100% - 44px)";
    orb.style.top = `${48 - Math.sin(t * Math.PI) * 30}%`;
    btn.textContent = LABEL[mode];
    btn.title = "Sky: " + mode;
  }
  btn.onclick = () => {
    mode = MODES[(MODES.indexOf(mode) + 1) % MODES.length];
    try { localStorage.setItem("uto_sky", mode); } catch {}
    paint();
  };
  paint();
  setInterval(paint, 60000);
  document.addEventListener("visibilitychange", paint);
})();

// Signs of life, all driven by what is really on the page.
(() => {
  const list = document.getElementById("list");
  const hero = document.querySelector(".hero");
  if (!list || !hero) return;
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const el = (tag, cls, text) => { const n = document.createElement(tag); n.className = cls; if (text) n.textContent = text; return n; };

  const h = new Date().getHours();
  const hello = h >= 5 && h < 12 ? "Good morning" : h >= 12 && h < 17 ? "Good afternoon" : h >= 17 && h < 22 ? "Good evening" : "Burning the midnight oil";
  hero.prepend(el("div", "hello", `${hello} 👋`));

  // A ticker of the newest cards in the list.
  const ticker = el("a", "ticker hub-box");
  ticker.target = "_blank";
  ticker.rel = "noopener noreferrer";
  const dot = el("span", "beat");
  const line = el("span", "tick-line");
  ticker.append(dot, line);
  hero.after(ticker);
  let i = 0;
  function tick() {
    if (document.hidden) return;
    const cards = [...list.querySelectorAll(".job")].slice(0, 12);
    ticker.hidden = !cards.length;
    if (!cards.length) return;
    const card = cards[i++ % cards.length];
    const title = card.querySelector("h3")?.textContent.trim() || "";
    const company = card.querySelector(".job-meta strong")?.textContent.trim() || "";
    const apply = card.querySelector("a.apply");
    if (apply) ticker.href = apply.href;
    line.textContent = `${title} · ${company}`;
    line.classList.remove("in");
    void line.offsetWidth;
    line.classList.add("in");
  }
  setInterval(tick, 3500);

  // Count badges roll to their value, and a note appears when the total grows.
  const badge = document.getElementById("genCountBadge");
  let last = 0, rolling = false;
  function toast(text) {
    const t = el("div", "toast", text);
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 5000);
  }
  if (badge) {
    new MutationObserver(() => {
      if (rolling) return;
      const now = Number(badge.textContent) || 0;
      if (!now || now === last) return;
      const from = last;
      last = now;
      if (from && now > from) toast(`✨ ${now - from} new job${now - from > 1 ? "s" : ""} just arrived`);
      if (calm || from) return;
      rolling = true;
      const start = performance.now();
      const step = (t) => {
        const k = Math.min(1, (t - start) / 900);
        badge.textContent = Math.round(now * (1 - Math.pow(1 - k, 3)));
        if (k < 1) requestAnimationFrame(step);
        else setTimeout(() => { rolling = false; }, 0);
      };
      requestAnimationFrame(step);
    }).observe(badge, { childList: true, characterData: true, subtree: true });
  }
  new MutationObserver((_, o) => { if (list.querySelector(".job")) { tick(); o.disconnect(); } }).observe(list, { childList: true });

  // Now and then: a bird by day, a shooting star by night.
  if (!calm) setInterval(() => {
    if (document.hidden) return;
    const night = document.documentElement.dataset.sky === "night";
    if (night) return; // the meteor shower below covers the night
    const f = el("div", night ? "shoot" : "bird", night ? "" : "🕊️");
    f.style.top = `${6 + Math.random() * 30}%`;
    document.body.appendChild(f);
    setTimeout(() => f.remove(), 9000);
  }, 11000);
})();

// Night sky: a steady stream of shooting stars, with a big meteor now and then.
(() => {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  let n = 0;
  setInterval(() => {
    const sky = document.documentElement.dataset.sky;
    if (document.hidden || (sky !== "night" && sky !== "dusk") || document.querySelectorAll(".meteor").length > 7) return;
    const m = document.createElement("div");
    const big = ++n % 7 === 0;
    m.className = big ? "meteor big" : "meteor";
    m.style.left = `${20 + Math.random() * 100}%`;
    m.style.top = `${-5 + Math.random() * 55}%`;
    m.style.width = `${big ? 260 : 70 + Math.random() * 110}px`;
    m.style.animationDuration = `${big ? 2.2 : 0.8 + Math.random() * 0.9}s`;
    document.body.appendChild(m);
    m.addEventListener("animationend", () => m.remove());
  }, 650);
})();
