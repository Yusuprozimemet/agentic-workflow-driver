/* Graph 6's switch between the merges and the promises rewritten. Any element may be missing, so each is looked up
   with a guard; under the rewrites both row buttons stay free, so a reader can always go back to the rows. */
function mrgShow(get, on) {
  const set = (id, f) => { const e = get(id); if (e) f(e); };
  set("rew", e => { e.hidden = !on; });
  set("mrg-all", e => { e.hidden = on; });
  set("rew-frame-h", e => { e.hidden = !on; });
  set("mrg-frame-h", e => { e.hidden = on; });
  set("mrg-zoom-wrap", e => { e.hidden = on; });
  set("mrg-say", e => { e.hidden = on; });
  set("mrg-v-rew", e => e.setAttribute("aria-pressed", on));
  if (on) ["mrg-v-day", "mrg-v-merge"].forEach(id => set(id, e => { e.setAttribute("aria-pressed", false); e.disabled = false; }));
}
// wired before mergeDraw, whose own listeners then set the rows' truth; alone, it is what works when the merges cannot be drawn
function mrgViews(get) {
  const rew = get("mrg-v-rew"), day = get("mrg-v-day"), merge = get("mrg-v-merge");
  if (rew) rew.addEventListener("click", () => mrgShow(get, true));
  [[day, merge], [merge, day]].forEach(([b, other]) => {
    if (b) b.addEventListener("click", () => { mrgShow(get, false); b.setAttribute("aria-pressed", true); if (other) other.setAttribute("aria-pressed", false); });
  });
}

/* The promises rewritten as a ring of Days: an arc for each Day that holds a wording, and one for each short spec's,
   as long as the wordings it holds; a mark per wording, and a chord from each wording to the one that replaced it.
   A planned release (the line's `released`) is a chord and a mark of class rel; the dark line is the first with a rewrite. */
function rewDraw(R, get, onDay) {
  const $ = id => get("rew-" + id), out = $("out"), svg = $("rfig"), el = (n, a, txt, parent) => svgEl(svg, n, a, txt, parent);
  const h = (tag, cls, txt, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; if (parent) parent.appendChild(e); return e; };
  const say = x => out.replaceChildren(h("strong", "", x.head), ...x.say.map(l => h("span", "", l)));
  const hot = (node, x, stop) => {
    node.setAttribute("tabindex", stop ? "0" : "-1"); node.setAttribute("role", "img"); node.setAttribute("aria-label", x.head);
    ["mouseenter", "focus", "click"].forEach(t => node.addEventListener(t, () => say(x)));
    return node;
  };
  // the arrow keys walk a line's marks; Tab goes from one line's sink to the next
  const walk = nodes => nodes.forEach((node, i) => node.addEventListener("keydown", e => {
    const to = e.key === "ArrowRight" || e.key === "ArrowDown" ? i + 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? i - 1 : -1;
    if (to < 0 || to >= nodes.length) return;
    e.preventDefault();
    nodes[to].focus();
  }));
  const RR = 214, RC = 194, A0 = 16, A1 = 344, G = 2, Q = onePolar(310, 304), f1 = Q.f1;
  svg.replaceChildren();
  svg.setAttribute("viewBox", "0 0 620 600");
  // within an arc, the number after the id's last dot, then the id
  const num = id => parseFloat(String(id).split(".").pop()) || 0;
  const all = R.lines.flatMap((ln, li) => ln.nodes.map(x => ({ x, key: `${li}:${x.id}` })));
  const keys = [...new Set(all.map(o => o.x.day))].sort((a, b) => a - b);
  const per = (A1 - A0 - G * (keys.length - 1)) / all.length, ang = {}, dims = [];
  let a = A0;
  keys.forEach(k => {
    const mine = all.filter(o => o.x.day === k).sort((p, q) => num(p.x.id) - num(q.x.id) || (p.x.id < q.x.id ? -1 : p.x.id > q.x.id ? 1 : 0));
    const a0 = a, whole = Number.isInteger(k);
    mine.forEach((o, i) => { ang[o.key] = a0 + (i + 0.5) * per; });
    a += mine.length * per;
    const ph = (R.days.find(d => d.day === Math.ceil(k)) || {}).phase || 0, lp = Q.pt(RR + (whole ? 25 : 44), (a0 + a) / 2);
    dims.push([el("path", { d: Q.band(RR, RR + 10, a0, a), class: `dayarc p${ph % 2}` }), [k]]);
    el("text", { x: f1(lp[0]), y: f1(lp[1] + 4), "text-anchor": "middle", class: whole ? "t-num strong" : "t-sec" }, whole ? String(k) : "short spec");
    a += G;
  });
  el("text", { x: 310, y: 304 - RR - 22, "text-anchor": "middle", class: "t-sec" }, "Days, clockwise");

  const wrap = el("g", { class: "chords" });
  R.lines.forEach((ln, li) => {
    const g = el("g", { class: `lin${li === 0 && ln.rewrites ? " most" : ""}` }, null, wrap), day = Object.fromEntries(ln.nodes.map(x => [x.id, x.day]));
    const rel = new Set((ln.released || []).map(e => e.join(" ")));
    ln.edges.forEach(([o, nw]) => {
      const x = ang[`${li}:${o}`], y = ang[`${li}:${nw}`], p = Q.pt(RC, x), q = Q.pt(RC, y), c = Q.pt(RC * Math.max(0, 1 - Math.abs(y - x) / 120) * 0.85, (x + y) / 2);
      const d = `M${f1(p[0])} ${f1(p[1])}Q${f1(c[0])} ${f1(c[1])} ${f1(q[0])} ${f1(q[1])}`;
      dims.push([el("path", { d, class: `chord${rel.has(`${o} ${nw}`) ? " rel" : ""}` }, null, g), [day[o], day[nw]]]);
      hot(el("path", { d, class: "hit" }, null, g), ln, false);
    });
    const marks = ln.nodes.map(x => {
      const p = Q.pt(RR - 10, ang[`${li}:${x.id}`]), live = x.id === ln.sink;
      const e = x.short ? el("rect", { x: f1(p[0] - 4), y: f1(p[1] - 4), width: 8, height: 8, rx: 1.5, class: "nd old" }, null, g)
        : el("circle", { cx: f1(p[0]), cy: f1(p[1]), r: live ? (x.state === "proven" ? 5.5 : 4.8) : x.release ? 3 : 4, class: `nd ${live ? x.state : x.release ? "old rel" : "old"}` }, null, g);
      dims.push([e, [x.day]]);
      return hot(e, x, live);
    });
    walk(marks);
  });

  $("figs").replaceChildren(...R.figs.map(f => { const d = h("div"); h("div", "num", f.num, d); h("div", "what", f.what, d); h("div", "sub", f.sub, d); return d; }));
  $("note").textContent = R.note;
  $("stamp").textContent = `Drawn from the page's data at ${R.head || "?"}${R.last_pr ? ` (#${R.last_pr})` : ""}, generated ${R.generated}`;
  say(R.start);
  // the page's Day buttons dim every mark and arc of another Day, and every chord with no end on that Day
  onDay.push(d => dims.forEach(([e, on]) => e.classList.toggle("mk-dim", d != null && !on.includes(d))));
}

