/* ESTATIQ front-end helpers: sidebar, toasts, API client, count-up animation. */
(function () {
  "use strict";

  // ---- Sidebar (mobile) ----
  const body = document.body;
  document.querySelectorAll("[data-sidebar-toggle]").forEach((el) =>
    el.addEventListener("click", () => body.classList.toggle("sidebar-open")));
  document.querySelectorAll("[data-sidebar-close]").forEach((el) =>
    el.addEventListener("click", () => body.classList.remove("sidebar-open")));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") body.classList.remove("sidebar-open"); });

  // ---- Toasts ----
  function toast(message, type) {
    const host = document.getElementById("toasts");
    if (!host) return;
    const el = document.createElement("div");
    el.className = "toast" + (type === "error" ? " toast--error" : "");
    el.setAttribute("role", "status");
    el.textContent = message;
    host.appendChild(el);
    setTimeout(() => {
      el.classList.add("is-leaving");
      setTimeout(() => el.remove(), 260);
    }, 4200);
  }

  // ---- API client: JSON in/out, friendly errors ----
  async function api(url, options) {
    const opts = Object.assign({ headers: { "Content-Type": "application/json" } }, options || {});
    if (opts.body && typeof opts.body !== "string") opts.body = JSON.stringify(opts.body);
    let res;
    try {
      res = await fetch(url, opts);
    } catch (err) {
      throw new Error("Cannot reach the server. Check that the app is running.");
    }
    let data = null;
    try { data = await res.json(); } catch (err) { /* non-JSON response */ }
    if (!res.ok) {
      const error = new Error((data && data.error) || "Request failed (" + res.status + ").");
      error.details = data && data.details;
      throw error;
    }
    return data;
  }

  // ---- Button loading state ----
  function setLoading(button, isLoading) {
    if (!button) return;
    button.classList.toggle("is-loading", isLoading);
    button.disabled = isLoading;
  }

  // ---- Count-up for KPI numbers: <span data-countup="1234" data-format="int"> ----
  function countUp(el) {
    const target = parseFloat(el.dataset.countup);
    if (!isFinite(target)) return;
    const decimals = parseInt(el.dataset.decimals || "0", 10);
    const duration = 900, start = performance.now();
    const fmt = (v) => v.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
    function frame(now) {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = fmt(target * eased);
      if (t < 1) requestAnimationFrame(frame);
    }
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { el.textContent = fmt(target); return; }
    requestAnimationFrame(frame);
  }
  document.querySelectorAll("[data-countup]").forEach(countUp);

  window.Estatiq = { toast, api, setLoading };
})();
