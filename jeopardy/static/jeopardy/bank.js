// Question bank page: checkboxes, previews, family submissions, reset.
(() => {
  const clues = JSON.parse(document.getElementById("clues").textContent);
  const el = document.getElementById("clue");
  let pv = null;  // {k, stage, vid}

  function renderPreview() {
    if (!pv) { el.hidden = true; el.innerHTML = ""; return; }
    el.hidden = false;
    el.innerHTML = Clue.html(pv.k, pv, {
      preview: true, header: pv.k.final ? "Final Jeopardy" : pv.k.category,
      valueText: pv.k.final ? pv.k.category : (pv.k.value ? "$" + pv.k.value : "Any value"),
    });
  }
  function advance() {
    pv.vid = null;
    if (pv.stage === "cat") pv.stage = "q"; else if (pv.stage === "q") pv.stage = "a"; else pv = null;
    renderPreview();
  }
  const confirmButton = (b, label, run) => {
    if (b.dataset.armed) { run(); return; }
    b.dataset.armed = "1"; const old = b.textContent; b.textContent = label;
    setTimeout(() => { delete b.dataset.armed; b.textContent = old; }, 3000);
  };

  document.addEventListener("click", async e => {
    const b = e.target.closest("button"); if (!b) return;
    const d = b.dataset;
    if (d.pv !== undefined) { const k = clues[d.pv]; if (k) { pv = {k, stage: k.final ? "cat" : "q", vid: null}; renderPreview(); } return; }
    if (d.vid !== undefined && pv) { pv.vid = +d.vid; renderPreview(); return; }
    if (d.act === "next" && pv) { advance(); return; }
    if (d.act === "close") { pv = null; renderPreview(); return; }
    if (d.act === "copy") {
      const inp = document.getElementById("submit-url"); inp.select();
      try { await navigator.clipboard.writeText(inp.value); b.textContent = "Copied"; } catch { document.execCommand("copy"); b.textContent = "Copied"; }
      return;
    }
    if (d.act === "reset-used") {
      confirmButton(b, "Click again to reset all", async () => { await Clue.post("/api/questions/reset-used/"); location.reload(); });
      return;
    }
    if (d.sub) {
      const go = async () => { await Clue.post(`/api/submissions/${d.sub}/${d.do}/`); location.reload(); };
      if (d.do === "delete") confirmButton(b, "Click again to delete", go); else go();
    }
  });

  document.addEventListener("change", async e => {
    const t = e.target; if (!t.dataset.q) return;
    try {
      await Clue.post(`/api/questions/${t.dataset.q}/toggle/`, {field: t.dataset.field, value: t.checked});
      const row = t.closest(".qrow");
      if (t.dataset.field === "used") row.classList.toggle("used", t.checked);
      if (t.dataset.field === "next_game") row.classList.toggle("must", t.checked);
    } catch { t.checked = !t.checked; alert("Couldn't save that change."); }
  });

  document.addEventListener("keydown", e => {
    if (!pv || /INPUT|TEXTAREA|SELECT|VIDEO/.test(e.target.tagName)) return;
    if (e.key === " " || e.key === "Enter" || e.key === "ArrowRight") { e.preventDefault(); advance(); }
    else if (e.key === "Escape") { pv = null; renderPreview(); }
  });
})();
