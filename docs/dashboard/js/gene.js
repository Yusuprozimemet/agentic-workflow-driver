/* The gene, drawn: the plan as two banded arms, each criterion's quotes under the commitment it names, the splice,
   the commitments still named closed up, a cell per criterion in force, and the code as a row of beads; the criteria
   off the plan as a ring beside it. Layout only: every class, state and count comes from the model. The marks carry
   data-p (a commitment) and data-c (a criterion), which the pointer follows. Colours are in dashboard.css, under #gene. */
/* Where slanted names stand along a line: each moved as little as it can be (least squares) so that each foot is at
   least `gap` past the one before, by pooling neighbours that would run into each other. `xs` is in order. At 52
   degrees a 10.5 px line of text needs about 15 px across its slant, so SEC_GAP px along the line. */
const SEC_GAP = 19, SEC_CUT = 38;
function spreadNames(xs, gap) {
  const pools = [];
  xs.forEach((x, i) => {
    pools.push({ sum: x - i * gap, n: 1, i });
    while (pools.length > 1) {
      const b = pools[pools.length - 1], a = pools[pools.length - 2];
      if (a.sum / a.n <= b.sum / b.n) break;
      a.sum += b.sum; a.n += b.n; pools.pop();
    }
  });
  return pools.flatMap(p => Array.from({ length: p.n }, (_, k) => p.sum / p.n + (p.i + k) * gap));
}
const secCut = name => name.length > SEC_CUT ? `${name.slice(0, SEC_CUT - 1)}…` : name;

const GENE_CELL = { proven: "proved", unproven: "unproved", skipped: "norun", repair: "stale", broken: "broken" };
const GENE_BEAD = { unproved: "unproved", unreplayable: "norun", repair: "stale", fails: "broken", unbuilt: "unbuilt" };
function geneDraw(m, box, tip, forDays) {
  const svg = document.createElementNS(SVG_NS, "svg"), el = (n, a, txt, parent) => svgEl(svg, n, a, txt, parent);
  const cols = m.cols, U = 6.4, P = 7.85, X0 = 150, DASH = 4.4, CELL = 4.6, r1 = n => Math.round(n * 10) / 10;
  // where each band stands: one slot is left between two sections, with a thin line in it, and two where the plan's
  // second arm begins, with no line: the arms are two caps
  const X = [], XL = [], live = cols.map((c, i) => i).filter(i => cols[i].cells.length), at = new Map(live.map((i, k) => [i, k]));
  cols.forEach((c, i) => { const p = cols[i - 1]; X.push(i ? X[i - 1] + P + (c.arm !== p.arm ? 2 * P : c.section !== p.section ? P : 0) : X0); });
  live.forEach((i, k) => { const c = cols[i], p = cols[live[k - 1]]; XL.push(k ? XL[k - 1] + P + (c.arm !== p.arm || c.section !== p.section ? P : 0) : X0); });
  const right = X[X.length - 1] + U, liveRight = live.length ? XL[XL.length - 1] + U : X0, mid = i => X[i] + U / 2;
  const Y = { band: 186, dash: 218 };
  Y.rep = Math.max(300, Y.dash + m.stacks.written * DASH + 16); Y.live = Y.rep + 78; Y.cell = Y.live + 12;
  Y.code = Math.max(Y.live + 86, Y.cell + m.stacks.cells * CELL + 10);
  const ring = m.ring.length, RX = Math.max(right - 40.5, liveRight + 150), RY = Y.live + 50, W = Math.max(ring ? Math.max(right + 111.5, RX + 152) : right + 24, 560);
  const shade = n => n >= 7 ? 4 : n >= 4 ? 3 : n >= 2 ? 2 : 1;
  const kind = q => q.gone ? "replaced" : q.tag === "hold" ? "hold" : "new", cell = q => `${GENE_CELL[q.state] || "unbuilt"}${q.back ? " scar" : ""}`;

  // the plan: each arm's name, its sections above it, and its bands inside a rounded cap
  const arms = ["first", "added"].map(a => [...cols.keys()].filter(i => cols[i].arm === a)).filter(a => a.length);
  let titled = 0;   // where the last arm's name ends, by a rough width: a short arm's name must not run into the next
  const secs = [];  // each section's name and the middle of its bracket, drawn once all are known
  arms.forEach((a, k) => {
    const x0 = X[a[0]], x1 = X[a[a.length - 1]] + U, cap = { x: r1(x0 - 3), y: Y.band, width: r1(x1 - x0 + 6), height: 24, rx: 12 };
    const title = cols[a[0]].arm === "first" ? `The original plan · ${plural(a.length, "commitment", "commitments")}` : `Added later · ${a.length}`;
    el("text", { class: "t-arm", x: r1(Math.max(x0, titled)), y: 12 }, title); titled = Math.max(x0, titled) + title.length * 7.4 + 16;
    let from = a[0];
    a.forEach((i, j) => {
      const next = a[j + 1], name = cols[i].section;
      if (next != null && cols[next].section === name) return;
      const s0 = X[from], s1 = X[i] + U, c = (s0 + s1) / 2;
      secs.push({ name, c, s0, s1 });
      from = next;
    });
    el("rect", cap, null, el("clipPath", { id: `gene-cap${k}` }));
    el("rect", { ...cap, class: "cap-bg" });
    const g = el("g", { "clip-path": `url(#gene-cap${k})` });
    // every band the same size, whatever it is: its fill alone says regulatory, switched off, overdue or how often named
    a.forEach((i, j) => {
      const c = cols[i], look = { rule: "rule", later: "notdue", due: "overdue" }[c.sub] || `gs${shade(c.written.length)}`;
      if (j && c.section !== cols[a[j - 1]].section) { const x = Math.round((X[a[j - 1]] + U + X[i]) * 50) / 100;
        el("line", { class: "secdiv", x1: x, x2: x, y1: Y.band, y2: Y.band + 24 }, null, g); }
      el("rect", { class: `b ${look}`, x: r1(X[i]), y: Y.band, width: U, height: 24, "data-p": c.id, "data-id": c.id, tabindex: 0, "aria-label": `${c.id} · ${c.short}: ${c.reach}` }, null, g);
    });
    el("rect", { ...cap, class: "cap" });
  });
  // the sections' names, slanted over their brackets; where narrow sections stand side by side the names move apart,
  // and the tick bends over to the name it points at
  spreadNames(secs.map(s => s.c), SEC_GAP).forEach((p, i) => { const { name, c, s0, s1 } = secs[i], moved = Math.abs(p - c) > 0.5;
    el("path", { class: "brk", d: `M${r1(s0)} 172 H${r1(s1)} M${r1(c)} 172 V168${moved ? ` L${r1(p + 1)} 165` : ""}` });
    el("text", { class: "t-sec", transform: `translate(${r1(p + 2)} 166) rotate(-52)` }, secCut(name)); });
  if (arms.length === 2) { const c = r1((X[arms[0][arms[0].length - 1]] + U + X[arms[1][0]]) / 2), y = Y.band;
    el("path", { class: "pinch", d: `M${r1(c - 9.55)} ${y + 5} L${c} ${y + 10} L${r1(c + 9.55)} ${y + 5} V${y + 19} L${c} ${y + 14} L${r1(c - 9.55)} ${y + 19} Z` }); }
  cols.forEach((c, i) => { if (c.change) el("path", { class: `tri ${c.change}`, "data-p": c.id, d: `M${r1(mid(i))} ${Y.band - 3} l4 -6.5 h-8 z` }); });

  // the criteria as written: one dash per quote, under the commitment it quotes; a name under each one that is overdue
  let lastX = -Infinity, step = 0;
  cols.forEach((c, i) => {
    c.written.forEach((q, k) => forDays(el("rect", { class: `rd ${kind(q)}`, "data-p": c.id, "data-c": q.id, x: r1(X[i]), y: r1(Y.dash + k * DASH), width: U, height: 3.2, rx: 1.4 }), [q.day]));
    if (c.sub !== "due") return;
    step = mid(i) - lastX < 70 ? step + 1 : 0; lastX = mid(i);
    el("text", { class: "t-id", "data-p": c.id, x: r1(mid(i)), y: r1(Y.dash + 24.2 + 12 * step), "text-anchor": "middle" }, `${c.id} overdue`);
  });

  // the splice: a box on the strand for each commitment ever named, a line down to where it stands among those still
  // named, and an arc over the ones that only replaced criteria name
  el("path", { class: "strand", d: `M${X0} ${Y.rep} H${r1(right)}` });
  cols.forEach((c, i) => {
    if (!c.written.length) return;
    const on = c.cells.length > 0;
    el("rect", { class: on ? "ex pre" : "ex skip", "data-p": c.id, "data-id": c.id, x: r1(X[i] + (on ? 0 : 0.5)), y: Y.rep - 5, width: on ? U : 5.4, height: 10, rx: 2 });
    if (on) el("path", { class: "fun", "data-p": c.id, d: `M${r1(mid(i))} ${Y.rep + 6} L${r1(XL[at.get(i)] + U / 2)} ${Y.live - 7}` });
  });
  const out = [...cols.keys()].filter(i => cols[i].cls === "spliced");
  out.forEach((i, k) => {
    if (k && X[i] - X[out[k - 1]] < 28) return;   // close enough to share the last one's arc and its name
    let j = k; while (out[j + 1] != null && X[out[j + 1]] - X[out[j]] < 28) j++;
    const a = mid(i) - 5.8, b = mid(out[j]) + 5.8;
    el("path", { class: "arc", d: `M${r1(a)} ${Y.rep - 6} Q${r1((a + b) / 2)} ${Y.rep - 30} ${r1(b)} ${Y.rep - 6}` });
    el("text", { class: "t-id", x: r1((a + b) / 2), y: Y.rep - 22, "text-anchor": "middle" }, out.slice(k, j + 1).map(z => cols[z].id).join(", "));
  });

  // the criteria in force, closed up: each commitment still named, a cell per criterion in force, and its code as a bead
  if (live.length) { el("path", { class: "strand", d: `M${X0} ${Y.live} H${r1(liveRight)}` }); el("path", { class: "bond", d: `M${r1(XL[0] + U / 2)} ${Y.code} H${r1(liveRight - U / 2)}` }); }
  lastX = -Infinity; step = 0;
  live.forEach((i, k) => {
    const c = cols[i], x = r1(XL[k]), cx = r1(XL[k] + U / 2);
    el("rect", { class: "ex mat", "data-p": c.id, "data-id": c.id, x, y: Y.live - 6, width: U, height: 12, rx: 2 });
    c.cells.forEach((q, j) => forDays(el("rect", { class: `tc ${cell(q)}`, "data-p": c.id, "data-c": q.id, x, y: r1(Y.cell + j * CELL), width: U, height: 3.4, rx: 1.4 }), [q.day]));
    el("path", { class: "tick", "data-p": c.id, d: `M${cx} ${r1(Y.cell + c.cells.length * CELL + 0.3)} V${Y.code - 5.5}` });
    el("circle", { class: `bead ${c.cls === "proved" ? (c.sub === "part" ? "part" : "proved") : GENE_BEAD[c.cls] || "unbuilt"}`, "data-p": c.id, "data-id": c.id, cx, cy: Y.code, r: 3.7 });
    if (c.cls === "proved") return;
    step = cx - lastX < 24 ? step + 1 : 0; lastX = cx;
    el("path", { class: "lead", d: `M${cx} ${Y.code + 5.5} V${Y.code + 6 + 11 * step}` });
    el("text", { class: "t-id", "data-p": c.id, x: cx, y: Y.code + 15 + 11 * step, "text-anchor": "middle" }, c.id);
  });

  // each strand's name down the left, with its counts: never closer than a line to the one above
  let floor = 0;
  const label = ([name, bio, lines], y) => { y = Math.max(y, floor);
    el("text", { class: "t-row", x: 0, y }, name); el("text", { class: "t-bio", x: 0, y: y + 13 }, bio.toUpperCase());
    lines.forEach((s, k) => el("text", { class: "t-n", x: 0, y: y + 27 + 13 * k }, s));
    floor = y + 45 + 13 * Math.max(0, lines.length - 1); return floor - 18; };
  label(m.rows.plan, 178); label(m.rows.written, 228); label(m.rows.splice, Y.rep - 2); label(m.rows.live, Y.live - 4); label(m.rows.tests, Y.live + 41);
  const H = Math.max(label(m.rows.code, Y.code + 28) + 32, ring ? RY + 162 : 0);

  // off the plan: a ring, the criteria that name no commitment by Day (outside), and the state of each one in force (inside)
  if (ring) {
    const days = new Set(m.ring.map(q => q.day)).size, u = 2 * Math.PI / (ring + days * 0.5), pad = Math.min(0.012, u * 0.1);
    const pt = (r, a) => `${r1(RX + r * Math.sin(a))} ${r1(RY - r * Math.cos(a))}`;
    const sector = (r, s, a0, a1) => { const big = a1 - a0 > Math.PI ? 1 : 0; return `M${pt(r, a0)} A${r} ${r} 0 ${big} 1 ${pt(r, a1)} L${pt(s, a1)} A${s} ${s} 0 ${big} 0 ${pt(s, a0)} Z`; };
    const name = (day, a0, a1) => el("text", { class: "t-day", x: r1(RX + 74.5 * Math.sin((a0 + a1) / 2)), y: r1(RY - 74.5 * Math.cos((a0 + a1) / 2) + 3), "text-anchor": "middle" }, `D${day}`);
    let a = 0.25 * u, day = null, start = a;
    m.ring.forEach(q => {
      if (q.day !== day) { if (day != null) { name(day, start, a); a += 0.5 * u; } day = q.day; start = a; }
      forDays(el("path", { class: `rd rg ${kind(q)}`, "data-c": q.id, d: sector(63, 52, a + pad, a + u - pad) }), [q.day]);
      if (!q.gone) forDays(el("path", { class: `rk ${cell(q)}`, "data-c": q.id, d: sector(49, 39.5, a + pad, a + u - pad) }), [q.day]);
      a += u;
    });
    name(day, start, a);
    const hollow = ring - m.off;
    [["t-big", 4, String(m.off)], ["t-n", 18, m.off === 1 ? "criterion" : "criteria"], ["t-row", 98, "Off the plan"], ["t-bio", 111, "A PLASMID"],
      ["t-n", 125, "criteria in force that name no commitment"], hollow && ["t-n", 138, `${hollow} more ${hollow === 1 ? "was" : "were"} replaced: the hollow arcs`]]
      .filter(Boolean).forEach(([cls, dy, s]) => el("text", { class: cls, x: r1(RX), y: RY + dy, "text-anchor": "middle" }, s));
    // under the ring, as the mockup has them: a bead for each merge that changed product code and that no criterion cites
    const U2 = m.uncited || [];
    if (U2.length) {
      const say = `${U2.length} ${U2.length === 1 ? "merge" : "merges"} of product code no criterion cites`, x0 = RX - (12 * U2.length + 2 + 5.6 * say.length) / 2 + 4.4;
      U2.forEach((u, i) => el("circle", { class: "free", "data-m": u.pr, cx: r1(x0 + 12 * i), cy: RY + 146, r: 4.4 }));
      el("text", { class: "t-n", x: r1(x0 + 12 * (U2.length - 1) + 14), y: RY + 150 }, say);
    }
  }
  svg.setAttribute("viewBox", `0 0 ${r1(W)} ${r1(H)}`); svg.setAttribute("class", "fig"); svg.id = "gene-fig"; svg.setAttribute("role", "group");
  svg.setAttribute("aria-label", "The plan drawn as a gene, the criteria as its transcript, the code as its protein");
  svg.style.cssText = `min-width:${Math.round(Math.min(1080, W * 0.85))}px;max-width:${Math.round(W * 1.15)}px`;
  box.replaceChildren(svg);

  // the pointer: what a mark is, and every other mark of the same commitment or the same criterion lit
  const byId = new Map(cols.map(c => [c.id, c])), line = (cls, s) => h("div", { class: cls || null }, s);
  const fill = t => {
    const col = byId.get(t.dataset.p), c = m.crit[t.dataset.c], u = t.dataset.m && (m.uncited || []).find(x => String(x.pr) === t.dataset.m);
    if (u) { tip.replaceChildren(line("t", `#${u.pr}`), line("", u.title), line("st", `${plural(u.prod, "line", "lines")} of product code, cited by no criterion`)); return true; }
    if (c) { const q = col && col.written.find(z => z.id === t.dataset.c);
      tip.replaceChildren(line("t", c.head), line("", c.text), line("q", q ? `Names ${col.id} (${col.short})${q.quote ? `: “${q.quote}”` : ""}` : "Plan: none"), line("st", c.code), ...c.more.map(s => line("q", s))); }
    else if (col) tip.replaceChildren(...col.tip.map(([cls, s]) => line(cls, s)));
    return !!(c || col);
  };
  const place = (x, y) => { tip.hidden = false;
    const w = tip.offsetWidth, hgt = tip.offsetHeight, top = y + 18;
    tip.style.left = `${Math.max(8, Math.min(x + 14, innerWidth - w - 8))}px`; tip.style.top = `${top + hgt > innerHeight - 8 ? Math.max(8, y - hgt - 12) : top}px`; };
  const clear = () => { svg.classList.remove("foc", "focc"); svg.querySelectorAll(".lit").forEach(e => e.classList.remove("lit")); };
  const light = (sel, cls) => { clear(); const hit = svg.querySelectorAll(sel); if (!hit.length) return; hit.forEach(e => e.classList.add("lit")); svg.classList.add(cls); };
  const follow = t => t.dataset.c ? light(`[data-c="${t.dataset.c}"]`, "focc") : t.dataset.p ? light(`[data-p="${t.dataset.p}"]`, "foc") : clear();
  const hide = () => { tip.hidden = true; clear(); };
  svg.addEventListener("pointerover", e => { const t = e.target.closest("[data-c],[data-id],[data-m]"); if (t && fill(t)) { place(e.clientX, e.clientY); follow(t); } else hide(); });
  svg.addEventListener("pointermove", e => { if (!tip.hidden) place(e.clientX, e.clientY); });
  svg.addEventListener("pointerleave", hide);
  svg.addEventListener("focusin", e => { const b = e.target.closest(".b"); if (b && fill(b)) { const r = b.getBoundingClientRect(); place(r.left, r.bottom); follow(b); } });
  svg.addEventListener("focusout", hide);
  document.addEventListener("pointerdown", e => { if (!svg.contains(e.target)) tip.hidden = true; });
  return { light: ids => light(ids.map(id => `[data-p="${id}"]`).join(","), "foc"), clear };
}

