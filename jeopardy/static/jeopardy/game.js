// The game screen: board, clue overlay, scores, Final Jeopardy, practice mode.
(() => {
  const VALS = [100, 200, 300, 400, 500];
  const $ = id => document.getElementById(id);
  const {esc, post} = Clue;
  const money = n => (n < 0 ? "−$" : "$") + Math.abs(n).toLocaleString();

  let G = null;           // {game, questions} from the server
  let Q = {};             // question id -> clue data
  let open = null;        // slot key "c|v", "final" or null
  let st = {stage: "q", vid: null};
  let confirmNew = false, newPractice = false, loading = true, error = "";
  let saveTimer = null;

  const game = () => G && G.game;
  const qFor = slot => {
    const g = game(); if (!g) return null;
    const id = slot === "final" ? g.board.final : g.board.grid[slot];
    return id ? Q[id] : null;
  };

  async function load() {
    try {
      const r = await fetch("/api/game/");
      if (!r.ok) throw new Error(r.status);
      apply(await r.json());
      if (!game()) await newGame(false);
    } catch (e) { error = "Couldn't reach the server. Is it still running?"; }
    loading = false; render();
  }
  function apply(data) { G = data; Q = data.questions || {}; }

  async function newGame(practice) {
    apply(await post("/api/game/new/", {practice}));
    open = null; confirmNew = false; render();
  }
  function saveSoon() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      const g = game(); if (!g) return;
      post("/api/game/save/", {teams: g.teams, wagers: g.wagers, practice: g.practice}).catch(() => {});
    }, 400);
  }

  // ---------- header ----------
  function renderHeader() {
    const g = game();
    const finalQ = g && g.board.final && Q[g.board.final];
    $("hbtns").innerHTML = confirmNew
      ? `<span class="confirm">Deal a new board and reset scores?
           <label class="practice"><input type="checkbox" id="new-practice" ${newPractice ? "checked" : ""}> Practice game</label>
           <button class="btn" data-act="new-yes">Yes, new game</button><button class="btn ghost" data-act="new-no">Cancel</button></span>`
      : `${g && g.practice ? `<span class="badge" title="Questions opened now are not marked used">PRACTICE</span>` : ""}
         <label class="practice${g && g.practice ? " on" : ""}" title="Practice games don't mark questions used"><input type="checkbox" id="practice" ${g && g.practice ? "checked" : ""}> Practice</label>
         <button class="btn final" data-act="final" ${finalQ ? "" : "disabled"}>Final Jeopardy</button>
         <button class="btn ghost" data-act="new">New game</button>
         <a class="btn ghost" href="/bank/">Question bank</a>`;
  }

  // ---------- board ----------
  function renderBoard() {
    const el = $("board"), g = game();
    const msg = t => { el.style.gridTemplateColumns = "1fr"; el.innerHTML = `<div class="msg">${t}</div>`; };
    if (loading) return msg("Loading the board…");
    if (error) return msg(esc(error));
    if (!g || !g.board.cats || !g.board.cats.length) return msg('Every question has been used, or the bank is empty. Open the <a href="/bank/">question bank</a> to reset or add some.');
    const cats = g.board.cats;
    el.style.gridTemplateColumns = `repeat(${cats.length},minmax(0,1fr))`;
    let h = cats.map(c => `<div class="cat">${esc(c)}</div>`).join("");
    VALS.forEach(v => cats.forEach((c, ci) => {
      const k = ci + "|" + v, id = g.board.grid[k];
      const done = !id || !Q[id] || g.played.includes(k);
      h += `<button class="tile${done ? " done" : ""}" data-slot="${k}" ${done ? 'tabindex="-1" aria-label="played"' : ""}>$${v}</button>`;
    }));
    el.innerHTML = h;
  }

  // ---------- scores ----------
  function renderScores() {
    const g = game(); if (!g) { $("scores").innerHTML = ""; return; }
    $("scores").innerHTML = g.teams.map((t, i) => `<div class="team">
        <input id="team-${i}" value="${esc(t.name)}" data-team="${i}" aria-label="Team name">
        <span class="pts${t.score < 0 ? " neg" : ""}">${money(t.score)}</span>
        <span class="tadj"><button class="mini" data-adj="${i}" data-d="-100">−100</button><button class="mini" data-adj="${i}" data-d="100">+100</button>${g.teams.length > 1 ? `<button class="mini" data-del="${i}" aria-label="Remove team">×</button>` : ""}</span>
      </div>`).join("") + (g.teams.length < 6 ? `<button class="btn ghost" data-act="addteam">+ Team</button>` : "");
  }

  // ---------- clue ----------
  function awardRow(isFinal) {
    const g = game();
    return g.teams.map((t, i) => `<span class="award"><span class="nm">${esc(t.name)}</span><span class="sc">${money(t.score)}</span>${isFinal ? `<input class="wager" id="wager-${i}" inputmode="numeric" placeholder="wager" value="${esc(g.wagers[i] ?? "")}" data-wager="${i}">` : ""}<button class="ok" data-score="${i}" data-sign="1" aria-label="Right">+</button><button class="no" data-score="${i}" data-sign="-1" aria-label="Wrong">−</button></span>`).join("");
  }
  function renderClue() {
    const el = $("clue"), k = open && qFor(open);
    if (!k) { el.hidden = true; el.innerHTML = ""; return; }
    el.hidden = false;
    const isFinal = open === "final";
    const [ci, v] = isFinal ? [null, null] : open.split("|");
    const boardCat = isFinal ? null : game().board.cats[+ci];
    el.innerHTML = Clue.html(k, st, {
      header: isFinal ? "Final Jeopardy" : boardCat === "Random" && k.category ? "Random · " + k.category : boardCat,
      valueText: isFinal ? k.category : "$" + v,
      awardHTML: isFinal || st.stage === "a" ? awardRow(isFinal) : "",
    });
  }

  function render() { renderHeader(); renderBoard(); renderScores(); renderClue(); }

  function next() {
    st.vid = null;
    if (open === "final") {
      if (st.stage === "cat") st.stage = "q";
      else if (st.stage === "q") { st.stage = "a"; post("/api/game/open/", {slot: "final"}).catch(() => {}); }
      else open = null;
    } else if (st.stage === "q") st.stage = "a";
    else open = null;
    render();
  }
  function openSlot(slot) {
    const g = game();
    open = slot; st = {stage: "q", vid: null};
    if (!g.played.includes(slot)) g.played.push(slot);
    post("/api/game/open/", {slot}).catch(() => {});
    render();
  }

  // ---------- events ----------
  document.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    const d = b.dataset, g = game();
    if (d.slot !== undefined) { if (!b.classList.contains("done")) openSlot(d.slot); return; }
    if (d.vid !== undefined) { st.vid = +d.vid; renderClue(); return; }
    if (d.adj !== undefined) { g.teams[+d.adj].score += +d.d; saveSoon(); render(); return; }
    if (d.del !== undefined) { g.teams.splice(+d.del, 1); g.wagers = {}; saveSoon(); render(); return; }
    if (d.score !== undefined) {
      const i = +d.score;
      const pts = open === "final" ? Math.max(0, parseInt(g.wagers[i], 10) || 0) : +open.split("|")[1];
      g.teams[i].score += +d.sign * pts; saveSoon(); render(); return;
    }
    switch (d.act) {
      case "next": next(); break;
      case "close": open = null; render(); break;
      case "final": open = "final"; st = {stage: "cat", vid: null}; render(); break;
      case "new": confirmNew = true; newPractice = !!(g && g.practice); render(); break;
      case "new-no": confirmNew = false; render(); break;
      case "new-yes": newGame(newPractice); break;
      case "addteam": g.teams.push({name: "Team " + (g.teams.length + 1), score: 0}); saveSoon(); render(); break;
    }
  });
  document.addEventListener("input", e => {
    const t = e.target, g = game(); if (!g) return;
    if (t.dataset.team !== undefined) { g.teams[+t.dataset.team].name = t.value; saveSoon(); }
    if (t.dataset.wager !== undefined) { g.wagers[+t.dataset.wager] = t.value.replace(/[^0-9]/g, ""); saveSoon(); }
  });
  document.addEventListener("change", e => {
    const t = e.target, g = game();
    if (t.id === "practice" && g) { g.practice = t.checked; saveSoon(); render(); }
    if (t.id === "new-practice") newPractice = t.checked;
    if (t.dataset.team !== undefined) render();
  });
  document.addEventListener("keydown", e => {
    if (/INPUT|TEXTAREA|SELECT|VIDEO/.test(e.target.tagName) || !open) return;
    if (e.key === " " || e.key === "Enter" || e.key === "ArrowRight") { e.preventDefault(); next(); }
    else if (e.key === "Escape") { open = null; render(); }
  });

  render(); load();
})();
