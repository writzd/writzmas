// Shared by the game and the bank's Preview: draws one clue screen.
// k = question data from the server ({category, value, final, q, a, link, qPhotos, aPhotos, videos})
// st = {stage: "cat"|"q"|"a", vid: null|-1|index}; opts = {preview, header, valueText, nextLabel, awardHTML}
window.Clue = (() => {
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const safeLink = u => typeof u === "string" && /^https:\/\//.test(u) ? u : "";

  function html(k, st, opts) {
    const isFinal = !!k.final;
    let body, photos = [], btn;
    if (isFinal && st.stage === "cat") {
      body = `<div class="qtext big">${esc(k.category)}</div><span class="extra">Enter wagers below before seeing the question</span>`;
      btn = "Show question";
    } else if (st.stage === "a") {
      photos = k.aPhotos || [];
      body = `<div class="qtext ans${photos.length ? "" : " big"}">${esc(k.a)}</div>`;
      btn = opts.preview ? "Close preview" : "Back to board";
    } else {
      photos = k.qPhotos || [];
      body = `<div class="qtext">${esc(k.q)}</div>`;
      const link = safeLink(k.link);
      if (link) body += `<span class="extra"><a href="${esc(link)}" target="_blank" rel="noopener">Open the album for this clue</a></span>`;
      btn = "Show answer";
    }
    // Videos come first: a question with a video opens on it; "Show photos" (vid -1) switches to stills.
    const vids = st.stage === "q" ? (k.videos || []) : [];
    if (vids.length) {
      body += `<div class="vbtns">${vids.map((v, i) => `<button class="btn${st.vid === i ? " final" : ""}" data-vid="${i}">▶ Play video${vids.length > 1 ? " " + (i + 1) : ""}</button>`).join("")}${st.vid !== -1 && photos.length ? `<button class="btn ghost" data-vid="-1">Show photo${photos.length > 1 ? "s" : ""}</button>` : ""}</div>`;
    }
    const vi = st.vid != null && st.vid >= 0 ? st.vid : 0;
    const playing = st.vid !== -1 && vids[vi];
    const media = playing
      ? `<video src="${esc(vids[vi])}" controls ${st.vid != null && st.vid >= 0 ? "autoplay " : ""}playsinline preload="metadata"></video>`
      : photos.map(u => `<img src="${esc(u)}" alt="">`).join("");
    const stageName = st.stage === "a" ? "Answer" : st.stage === "cat" ? "Category" : "Question";
    return `<div class="ctop"><span>${esc(opts.header)}</span><span class="stage">${opts.preview ? "Preview · " : ""}${stageName}</span><span class="val">${esc(opts.valueText)}</span></div>
      <div class="photos${!playing && photos.length > 1 ? " two" : ""}">${media || `<div>${body}</div>`}</div>
      ${media ? `<div>${body}</div>` : "<div></div>"}
      <div class="cbar">${opts.awardHTML || ""}<button class="btn final" data-act="next">${btn}</button><button class="btn ghost" data-act="close">${opts.preview ? "Close preview" : "Board"}</button></div>
      <div class="hint">Space = next · Esc = ${opts.preview ? "close" : "board"}</div>`;
  }

  // A "photo" that fails to load as an image is retried as a video.
  document.addEventListener("error", e => {
    const t = e.target;
    if (t && t.tagName === "IMG" && t.closest(".photos") && !t.dataset.retried) {
      t.dataset.retried = "1";
      const v = document.createElement("video");
      v.src = t.getAttribute("src"); v.controls = true; v.playsInline = true; v.preload = "metadata";
      t.replaceWith(v);
    }
  }, true);

  function csrf() {
    const m = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }
  async function post(url, data) {
    const r = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json", "X-CSRFToken": csrf()}, body: JSON.stringify(data || {})});
    if (!r.ok) throw new Error(r.status + " " + url);
    return r.json();
  }
  return {html, esc, post};
})();
