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
