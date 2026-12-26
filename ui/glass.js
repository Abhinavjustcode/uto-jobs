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
    orb.style.left = `${8 + t * 84}%`;
    orb.style.top = `${40 - Math.sin(t * Math.PI) * 20}%`;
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
