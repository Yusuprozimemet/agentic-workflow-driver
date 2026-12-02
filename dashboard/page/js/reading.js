/* What graph 1's reading says of one mark, as the pointer box shows it: a title, the words it quotes, and its lines.
   `k` and `v` are the mark's data-k and data-v. */
const RDG_HOW = { picked: "Picked up", lapsed: "Lapsed", withdrawn: "Withdrawn" };
function rdgTip(R, k, v) {
  const m = R.m, pr = i => m[i] && m[i].pr ? "#" + m[i].pr : "the first commit", n = (x, one, many) => `${x} ${x === 1 ? one : many}`;
  const whose = i => (m[i] || {}).w || "";
  if (k === "m") {
    const x = m[+v]; let o = 0, c = 0; R.h.forEach(h => { if (h.o === +v) o++; if (h.c === +v) c++; });
    return { t: `${x.pr ? "Pull request #" + x.pr : "The first commit"} · ${KINDS[x.k] || x.k} · ${x.w}`,
      l: [x.t, x.g.length ? `Built ${x.g.map(g => g[0]).join(", ")}.` : "Built no promise.", o || c ? `Opened ${n(o, "hand-off", "hand-offs")}, closed ${c}.` : ""] };
  }
  if (k === "iv") {
    const ix = R.strand.filter(s => s.iv)[+v].iv, built = sum(ix, i => m[i].g.length), first = whose(ix[0]);
    const lines = ix.slice(0, 8).map(i => `${m[i].pr ? "#" + m[i].pr : "start"} ${m[i].t}`);
    if (ix.length > 8) lines.push(`and ${ix.length - 8} more`);
    return { t: `Between Days · ${n(ix.length, "merge", "merges")} · ${ix.length > 1 ? `${pr(ix[0])} to ${pr(ix[ix.length - 1])}` : pr(ix[0])}`,
      l: [`${first.charAt(0).toUpperCase()}${first.slice(1)}. They built ${built || "no"} promise${built === 1 ? "" : "s"}.`, ...lines] };
  }
  if (k === "h") {
    const h = R.h[+v];
    return { t: `${h.id || "Unnumbered hand-off"} · ${h.s}`, q: h.x, l: [`Opened at ${pr(h.o)} (${whose(h.o)}).`,
      h.c == null ? `Still open${h.w ? `; it waits for Day ${h.w}` : ""}.` : `${RDG_HOW[h.how] || "Closed"} at ${pr(h.c)} (${whose(h.c)}).`] };
  }
  if (k === "ph") {
    const p = R.phases[+v], ds = p.days;
    return { t: `Phase ${p.phase} · ${p.name}`, l: [ds.length ? `${ds.length === 1 ? `Day ${ds[0]}` : `Days ${ds[0]} to ${ds[ds.length - 1]}`}.` : `From Day ${p.from_day}; none of its Days is numbered yet.`,
      p.stop == null ? "No stop of its own." : p.lifted ? `Its stop, after Day ${p.stop}, was lifted.` : `Its stop, after Day ${p.stop}, is the next one: the maintainer decides there.`] };
  }
  if (k === "rep") {
    const x = (R.back || []).find(b => String(b.day) === String(v)); if (!x) return null;
    return { t: `Day ${x.day} · old problems back: ${x.n} of its ${x.defects} defects`, l: [`${x.before} with no fix yet`,
      `${x.gated} although a fix was in place, caught at a gate`, `${x.leaked} got past`,
      x.fixes.length ? `Fixes counted from this Day: ${x.fixes.map(p => "#" + p).join(", ")}` : "", `Click to open Day ${x.day} in the cell.`].filter(Boolean) };
  }
  if (k === "gap") { const g = R.gap.find(x => x.id === v); return { t: `${v} · written on Day ${g.d}, never built`, q: g.x, l: ["Its Day closed without it, and nothing ahead builds it."] }; }
  if (k === "ahead") {
    const a = R.ahead.find(x => x.day === +v), named = a.w.filter(x => x !== "unnumbered");
    return { t: `Day ${v} · no spec yet`, l: [a.n ? `The plan calls it: ${a.n}.` : "", "Its size cannot be drawn until its spec is written.",
      a.w.length ? `${n(a.w.length, "open hand-off waits", "open hand-offs wait")} for it; numbered: ${named.join(", ") || "none"}.` : ""] };
  }
  return null;
}

/* A Day opened in the cell from another graph: its button on the page pressed as a reader would, but only when it is not
   lit already, since a second press lets the Day go; then the cell brought into view. A Day the buttons lack does nothing.
   `get` finds an element by its id; `win` answers whether the reader asked for less motion. */
function dayToCell(day, M, get, win) {
  const i = M.days.findIndex(d => d.day === day), box = get("days");
  const b = i >= 0 && box && box.querySelectorAll ? [...box.querySelectorAll("button")][i + 1] : null;
  if (!b) return false;
  if (b.getAttribute("aria-pressed") !== "true") b.click();
  const cell = get("cell");
  if (cell && typeof cell.scrollIntoView === "function") {
    const reduced = !!(win && typeof win.matchMedia === "function" && win.matchMedia("(prefers-reduced-motion: reduce)").matches);
    cell.scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" });
  }
  return true;
}
// a mark that opens its Day in the cell, by a click or by Enter or Space; with no `toCell` it stays a plain mark. `tab`
// "-1" keeps it out of the Tab order where a graph moves between its marks by itself
function dayLink(e, day, toCell, tab) {
  if (typeof toCell !== "function") return e;
  e.setAttribute("tabindex", tab || "0"); e.setAttribute("role", "button"); e.setAttribute("data-day", day);
  if (!e.getAttribute("aria-label")) e.setAttribute("aria-label", `Open Day ${day} in the cell`);
  e.addEventListener("click", () => toCell(day));
  e.addEventListener("keydown", ev => { if (ev.key === "Enter" || ev.key === " ") { if (ev.preventDefault) ev.preventDefault(); toCell(day); } });
  return e;
}

/* Graph 1 as the plan being read, in graph 1's place: every merge in order on one strand, a Day's merges as a block, the
   merges between Days as thin stretches, the promises built under each merge, today as the polymerase, the Days with
   no spec ahead and the stop, and the hand-offs as arcs. Layout only, as the mockup at #228 drew it: every count it
   prints is in DATA.reading, counted by dashboard/build/pipeline/counts/spec_drift_views.py (reading). Every hand-off's arc is drawn, closed or open;
   pointing at one, or at its merge, lights it and fades the others, and a Day chosen fades those not of it. Under it, a row of the old
   problems that came back, Day by Day, from DATA.learning. `get` finds an element by its id; `onDay` is the page's Day buttons;
   `toCell`, when given, opens a Day in the cell, and a Day's label or bar is then a button for it. Colours are in css/reading.css, under #rdg. */
function readingDraw(R, get, onDay, toCell) {
  const NS = "http://www.w3.org/2000/svg", $ = id => get("rdg-" + id), fig = $("fig"), tip = $("tip");
  const el = (n, a, txt, parent) => { const e = document.createElementNS(NS, n); for (const k in a) if (a[k] != null) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; (parent || fig).appendChild(e); return e; };
  const h = (tag, cls, txt, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; if (parent) parent.appendChild(e); return e; };
  const n = (x, one, many) => `${x} ${x === 1 ? one : many}`, f = v => +v.toFixed(1);
  const m = R.m, items = R.strand, ivs = items.filter(x => x.iv), nA = R.ahead.length, stop = R.stop;
  const later = R.phases.find(p => p.later), cellsN = items.length - ivs.length;
  // the right of the strand: today, the Days ahead, the stop and a phase not numbered yet, as the mockup spaces them
  const VW = 1240, X0 = 120, right = 7 + 13 + (nA ? 52 * nA - 6 + 12 : 0) + (stop ? 12 : 0) + (later ? 56 : 0) + 6;
  const PC = Math.min(24, (VW - right - X0 - 6 * ivs.length - 0.5 * R.between) / Math.max(1, cellsN)), CW = Math.max(1.2, PC - 0.96);
  const L = [], X = [], CX = {};
  let c = X0 + 0.5;
  items.forEach((x, j) => {
    if (x.iv) { const w = 6 + 0.5 * x.iv.length, x0 = c - 0.5; L.push({ j, iv: x.iv, x: x0, w }); x.iv.forEach((i, k) => { X[i] = x0 + w * (k + 0.5) / x.iv.length; }); c += w; }
    else { L.push({ j, m: x.m, x: c, w: CW }); CX[x.m] = c; X[x.m] = c + CW / 2; c += PC; }
  });
  const SE = c - 0.5, T = SE + 7, TX = T + 13, AE = TX + 52 * nA - 6, termX = nA ? AE + 12 : TX, LX = stop ? termX + 12 : termX;
  const cellEnd = i => CX[i] + CW;
  fig.replaceChildren();

  // the open hand-offs' rows: to the Day they wait for, nearest origin innermost
  const rank = d => { const i = R.ahead.findIndex(a => a.day === d); return i < 0 ? 1e6 + (d || 0) : i; };
  const opens = R.h.map((x, j) => ({ x, j })).filter(o => o.x.c == null).sort((a, b) => rank(a.x.w) - rank(b.x.w) || b.x.o - a.x.o || a.j - b.j);
  const Y0 = 268, rows = opens.map((o, k) => Y0 + 4.6 * k), lastY = rows.length ? rows[rows.length - 1] : 220;
  // the row of old problems back, under all of it
  const BY = f(Math.max(lastY + 26.4, 240)) + 8, VH = BY + 34;
  fig.setAttribute("viewBox", `0 0 ${VW} ${VH}`);
  const defs = el("defs", {}), pat = el("pattern", { id: "rdg-hatch", width: 5, height: 5, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, null, defs);
  el("rect", { class: "hb", width: 5, height: 5 }, null, pat); el("rect", { class: "hl", width: 1.6, height: 5 }, null, pat);

  // the rows' names on the left
  const how = R.how || {}, closedN = (how.picked || 0) + (how.lapsed || 0) + (how.withdrawn || 0);
  [["t-row", 43, "The plan's phases"], ["t-row", 78, "Merges, in order"], ["t-bio", 90, "THE READING, SO FAR"], ["t-sec", 101, `${R.merges}, ${R.between} between Days`],
    ["t-row", 125, "Promises built"], ["t-bio", 137, "THE TRANSCRIPT"], ["t-sec", 148, `${R.built} of ${R.written} written`],
    ["t-row", 180, "Hand-offs, closed"], ["t-sec", 192, `${closedN}: ${how.picked || 0} picked up,`], ["t-sec", 203, `${how.lapsed || 0} lapsed, ${how.withdrawn || 0} withdrawn`]]
    .forEach(([cls, y, t]) => el("text", { class: cls, x: 0, y }, t));
  if (opens.length) { const y = (rows[0] + lastY) / 2 - 16;
    [["t-row", 0, "Hand-offs, open"], ["t-sec", 12, `${R.open}, of them`], ["t-sec", 23, `${R.numbered} numbered`]].forEach(([cls, dy, t]) => el("text", { class: cls, x: 0, y: f(y + dy) }, t)); }

  // the phases over the strand
  const aheadDays = new Set(R.ahead.map(a => a.day)), marks = [];
  R.phases.forEach((p, v) => {
    if (p.later) return;
    const mine = R.days.filter(d => p.days.includes(d.day)), at = mine.flatMap(d => [d.main, ...d.strays]).flat();
    const hasAhead = p.days.some(d => aheadDays.has(d));
    if (!at.length && !hasAhead) return;
    const x0 = at.length ? Math.min(...at.map(i => CX[i])) - 0.5 : TX - 0.5, x1 = hasAhead ? (stop ? termX : AE) : Math.max(...at.map(cellEnd)) + 0.5;
    const g = el("g", { class: "b ph", tabindex: 0, "data-k": "ph", "data-v": v });
    el("rect", { class: "phase", x: f(x0), y: 32, width: f(x1 - x0), height: 15, rx: 3 }, null, g);
    const full = `Phase ${p.phase} · ${p.name}`;
    el("text", { class: "t-ph", x: f(x0 + 6), y: 43 }, full.length * 5.4 < x1 - x0 - 12 ? full : `Phase ${p.phase}`, g);
  });
  // a bracket over each Day's main span, its number and its promises; a small number over a fragment away from it
  const mids = {};
  R.days.forEach(d => {
    const x0 = CX[d.main[0]], x1 = cellEnd(d.main[1]), mid = (x0 + x1) / 2;
    el("path", { class: "brk", d: `M${f(x0)} 69 V66 H${f(x1)} V69` });
    dayLink(el("text", { class: "t-dayn", x: f(mid), y: 62, "text-anchor": "middle" }, x1 - x0 >= 30 ? `Day ${d.day}` : String(d.day)), d.day, toCell);
    mids[d.day] = mid;
    if (d.total) el("text", { class: `t-bw${d.ticked < d.total ? " short" : ""}`, x: f(mid), y: 153, "text-anchor": "middle" }, `${d.ticked}/${d.total}`);
    d.strays.forEach(([a, b]) => { el("path", { class: "brk", d: `M${f(CX[a])} 69 V66 H${f(cellEnd(b))} V69` });
      dayLink(el("text", { class: "t-stray", x: f((CX[a] + cellEnd(b)) / 2), y: 62, "text-anchor": "middle" }, String(d.day)), d.day, toCell); });
  });
  // the strand: a cell per merge of a Day, a thin stretch for the merges between Days
  el("path", { class: "strand", d: `M${X0} 90 H${f(SE)}` });
  const cells = {}, stretches = [];
  L.forEach(x => {
    if (x.iv) {
      const r = el("rect", { class: "b iv", tabindex: 0, "data-k": "iv", "data-v": stretches.length, x: f(x.x), y: 74, width: f(x.w), height: 32 });
      stretches.push(r); marks.push(r);
      x.iv.forEach(i => { if (m[i].k === "spec") el("rect", { class: "pc", x: f(X[i] - 1), y: 85.5, width: 2, height: 9 }); });
    } else {
      cells[x.m] = el("rect", { class: `b cell k-${m[x.m].k}`, tabindex: 0, "data-k": "m", "data-v": x.m, x: f(x.x), y: 82, width: f(x.w), height: 16, rx: 1 });
      marks.push(cells[x.m]);
    }
  });
  // under each merge, the promises it built
  const qs = [];
  m.forEach((x, i) => x.g.forEach(([id, tag, day], k) => {
    const w = i in CX ? CW - 0.6 : 4, x0 = i in CX ? CX[i] + 0.3 : X[i] - 2;
    const q = el("rect", { class: `q q-${tag === "hold" ? "hold" : "new"}`, "data-q": id, x: f(x0), y: f(103 + 4.4 * k), width: f(w), height: 3, rx: 1.2 }); q.dataset.day = String(day); qs.push(q);
  }));
  R.gap.forEach(g => el("rect", { class: "b q gap", tabindex: 0, "data-k": "gap", "data-v": g.id, x: f(X[g.at] - 3.55), y: f(104 + 4.4 * m[g.at].g.length), width: 7.1, height: 3.4, rx: 1.2 }));
  // the stops: one the maintainer lifted, after its Day; the next, after the Days ahead
  const lastPr = [...m].reverse().find(x => x.pr), tops = [];
  R.lifted.forEach(s => { const x = cellEnd(s.at);
    el("rect", { class: "term lifted", x: f(x), y: 74, width: 3, height: 32, rx: 1.5 });
    tops.push({ t: `stop after Day ${s.day}: lifted`, cls: "t-top", px: x + 1.5, to: 73, anchor: "middle", x: x + 1.5, lead: "lead" }); });
  if (stop) {
    el("rect", { class: "term shut", x: f(termX), y: 73, width: 6, height: 34, rx: 2 });
    el("path", { class: "termcap", d: `M${f(termX - 6)} 73 h18` });
    // the label ends with the cap when the cap stands at the picture's right end, so it does not run past the sign
    tops.unshift({ t: `the next stop, after Day ${stop.day}: the maintainer decides`, cls: "t-top strong", px: termX + 3, to: 32, anchor: "end", x: VW - 2 - (termX + 12) <= 12 ? termX + 12 : VW - 2, rows: [8], lead: "lead" });
  }
  tops.splice(stop ? 1 : 0, 0, { t: `today${lastPr ? ` · after #${lastPr.pr}` : ""}`, cls: "t-top strong", px: T, to: 78, anchor: "end", x: T + 6, lead: "lead today" });
  // their words, on two rows over the phases: each nearest its own place, on the lower row first, sliding along it or
  // up to the higher one so that none overlaps another or sits on another's lead, and each keeps a lead down to what
  // it names. A box is worked out from the words' length, 6 px a letter and 6.4 in bold, a little over the average.
  const ROWS = [22, 8], taken = [], free = b => !taken.some(o => o.x0 < b.x1 && b.x0 < o.x1 && o.y0 < b.y1 && b.y0 < o.y1);
  tops.forEach(l => {
    const w = l.t.length * (l.cls.includes("strong") ? 6.4 : 6), x0 = l.anchor === "end" ? l.x - w : l.x - w / 2;
    let best = null;
    (l.rows || ROWS).forEach(y => [x0, ...taken.flatMap(o => [o.x0 - 6 - w, o.x1 + 6])].forEach(s => {
      if (s < 2 || s + w > VW - 2) return;
      // a label moved off its mark leads down from its nearer end, then along under the words to the mark
      const ex = l.px < s ? s - 2 : l.px > s + w ? s + w + 2 : l.px;
      const b = { x0: s, x1: s + w, y0: y - 10, y1: y + 4 }, lane = y < ROWS[0] ? { x0: ex - 2, x1: ex + 2, y0: y + 4, y1: ROWS[0] + 4 } : null;
      // a lead that would cross another's costs more than a longer slide that does not
      const crosses = tops.filter(o => o.at && (o.px - l.px) * (o.px - ex) < 0).length;
      const cost = Math.abs(s - x0) + (y < ROWS[0] ? 40 : 0) + 200 * crosses;
      if (free(b) && (!lane || free(lane)) && (!best || cost < best.cost)) best = { cost, b, y, lane, ex };
    }));
    if (!best) best = { b: { x0, x1: x0 + w, y0: ROWS[0] - 10, y1: ROWS[0] + 4 }, y: ROWS[0], ex: l.px };  // no room anywhere: where it wanted
    taken.push(best.b); if (best.lane) taken.push(best.lane);
    l.at = best;
    const { b, y, ex } = best, tx = l.anchor === "end" ? b.x1 : (b.x0 + b.x1) / 2;
    el("path", { class: l.lead, d: ex === l.px ? `M${f(l.px)} ${y + 4} V${l.to}` : `M${f(ex)} ${y + 2} V29 H${f(l.px)} V${l.to}` });
    el("text", { class: l.cls, x: f(tx), y, "text-anchor": l.anchor }, l.t);
  });
  L.forEach(x => { if (x.iv && x.iv.length >= 4) el("text", { class: "t-iv", x: f(x.x + x.w / 2), y: 84, "text-anchor": "middle" }, String(x.iv.length)); });
  // today, and the Days the plan lists with no spec yet
  el("ellipse", { class: "pol", cx: f(T), cy: 90, rx: 7, ry: 11.5 });
  if (nA || stop) el("path", { class: "strand todo", d: `M${f(T + 7)} 90 H${f(stop ? termX : AE)}` });
  const boxX = {};
  R.ahead.forEach((a, k) => { const x = TX + 52 * k; boxX[a.day] = x + 23;
    const g = el("g", { class: "b", tabindex: 0, "data-k": "ahead", "data-v": a.day });
    el("rect", { class: "todo-day", x: f(x), y: 80, width: 46, height: 20, rx: 2 }, null, g);
    el("text", { class: "t-todo", x: f(x + 23), y: 93.5, "text-anchor": "middle" }, `Day ${a.day}`, g); });
  if (nA) { el("path", { class: "brk", d: `M${f(TX + 0.5)} 69 V66 H${f(AE - 0.5)} V69` });
    el("text", { class: "t-dayn muted", x: f((TX + AE) / 2), y: 62, "text-anchor": "middle" }, "no spec yet"); }
  if (later) {
    el("rect", { class: "phase later", x: f(LX), y: 32, width: 56, height: 15, rx: 3 });
    el("text", { class: "t-ph later", x: f(LX + 6), y: 43 }, `Phase ${later.phase}`);
    el("path", { class: "strand later", d: `M${f(LX)} 90 H${f(LX + 56)}` });
    el("text", { class: "t-sec", x: f(LX + 28), y: 112, "text-anchor": "middle" }, `from Day ${later.from_day},`);
    el("text", { class: "t-sec", x: f(LX + 28), y: 123, "text-anchor": "middle" }, "not specified");
  }
  // the hand-offs: a closed one as an arc under the strand, from where it was opened to where it was closed
  const arcs = [], pairs = {};
  R.h.forEach((x, j) => {
    if (x.c == null) return;
    const key = `${x.o} ${x.c}`, k = pairs[key] = (pairs[key] || 0) + 1, a = X[x.o], b = X[x.c];
    const depth = Math.min(184, 14 + 0.4 * Math.abs(b - a) + 4.4 * (k - 1)), d = `M${f(a)} 164 Q${f((a + b) / 2)} ${f(164 + depth)} ${f(b)} 164`;
    const g = el("g", { class: `b ho ${x.how || "picked"}`, tabindex: 0, "data-k": "h", "data-v": j, "data-o": x.o, "data-c": x.c });
    el("path", { class: "v", d }, null, g); el("path", { class: "hitp", d }, null, g); arcs[j] = g;
  });
  // an open one runs down and along to the Day it waits for, the ones from one merge side by side
  const from = {}, seen = {};
  opens.forEach(o => { from[o.x.o] = (from[o.x.o] || 0) + 1; });
  const waits = {};
  opens.forEach((o, k) => {
    const x = o.x, y = rows[k], i = seen[x.o] = (seen[x.o] == null ? 0 : seen[x.o] + 1), sx = X[x.o] - 1.7 * (from[x.o] - 1) / 2 + 1.7 * i;
    const tx = x.w in boxX ? boxX[x.w] : stop ? termX + 3 : T, d = `M${f(sx)} 164 V${f(y - 5)} Q${f(sx)} ${f(y)} ${f(sx + 5)} ${f(y)} H${f(tx - 2.6)}`;
    const g = el("g", { class: `b ho open${x.id ? " num" : ""}`, tabindex: 0, "data-k": "h", "data-v": o.j, "data-o": x.o });
    el("path", { class: "v", d }, null, g); el("circle", { class: "oend", cx: f(tx), cy: f(y), r: 2.2 }, null, g); el("path", { class: "hitp", d }, null, g);
    arcs[o.j] = g; if (x.w in boxX) (waits[x.w] = waits[x.w] || []).push(y);
  });
  Object.keys(waits).forEach(day => { const ys = waits[day];
    el("path", { class: "guide", d: `M${f(boxX[day])} 101 V${f(ys[0] - 3)}` });
    el("text", { class: "t-n", x: f(boxX[day]), y: f(lastY + 16), "text-anchor": "middle" }, `${ys.length} wait`); });
  // the old problems back, a bar under each Day's number: no fix yet at the bottom, then past a fix and caught at a gate,
  // then past a fix and past the gates, red; both parts past a fix hatched, so red is never alone. The count is over
  // the bar, and a dashed tick left of it marks a Day a fix counts from. Nothing counted: one line says so in its place.
  const reps = [];
  if (R.back) {
    el("text", { class: "t-row", x: 0, y: f(BY + 24) }, "Old problems back");
    const bp = el("pattern", { id: "rdg-bk-hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, null, defs);
    el("rect", { class: "bk-hatchl", width: 2.2, height: 6 }, null, bp);
    // scaled to the tallest bar drawn: a Day with no span on the strand has no bar
    const U = 22 / Math.max(1, ...R.back.filter(x => x.day in mids).map(x => x.n)), base = BY + 32, BW = 8;
    R.back.forEach(x => {
      if (!(x.day in mids)) return;
      const cx = mids[x.day], g = el("g", { class: "b rep", tabindex: 0, "data-k": "rep", "data-v": x.day,
        "aria-label": `Day ${x.day}: ${n(x.n, "old problem", "old problems")} back, ${x.gated} although a fix was in place caught at a gate, ${x.leaked} got past` });
      let v = 0;
      [["bk-before", x.before], ["bk-gate", x.gated], ["bk-past", x.leaked]].forEach(([cls, k]) => {
        if (!k) return;
        const a = { class: cls, x: f(cx - BW / 2), y: f(base - (v + k) * U), width: BW, height: f(k * U) };
        el("rect", a, null, g);
        if (cls !== "bk-before") el("rect", Object.assign({}, a, { class: cls + "h" }), null, g);
        v += k;
      });
      el("text", { class: x.n ? "bk-n" : "bk-n0", x: f(cx), y: f(base - x.n * U - 3), "text-anchor": "middle" }, String(x.n), g);
      if (x.fixes.length) el("path", { class: "bk-fix", d: `M${f(cx - BW / 2 - 4)} ${f(base - 22)}V${f(base)}` }, null, g);
      reps.push([g, x.day]);
      dayLink(g, x.day, toCell);
    });
  } else el("text", { class: "t-row bk-none", x: 0, y: f(BY + 24) }, `Old problems back: not counted yet.${R.back_error ? " " + R.back_error : ""}`);
  fig.setAttribute("aria-label", `Every merge in order, drawn as the plan being read: Days as blocks, the work between Days as thin lines, the promises built under them, today's place, the Days ahead and the stop, the hand-offs as arcs, and under them the old problems back, Day by Day`);

  // the figures over it, and the key's counts
  const fig4 = (num, of, what, sub) => { const d = h("div"); const v = h("div", "num", String(num), d); if (of != null) h("small", "", ` ${of}`, v); h("div", "what", what, d); h("div", "sub", sub, d); return d; };
  const bk = R.between_kinds || {}, unbuilt = R.written - R.built;
  const neither = nA === 1 ? "it has no spec yet" : nA === 2 ? "neither has a spec yet" : "none has a spec yet";
  $("figs").replaceChildren(
    fig4(R.built, `of ${R.written}`, "promises built", unbuilt > 0 ? `${n(unbuilt, "promise", "promises")} written and never built` : "every promise written is built"),
    fig4(nA, null, stop ? `${nA === 1 ? "Day" : "Days"} left to the stop` : `${nA === 1 ? "Day" : "Days"} the plan lists with no spec`, stop ? `${nA ? neither + "; " : ""}the stop is after Day ${stop.day}` : "the plan names no stop ahead"),
    fig4(R.numbered, `of ${R.open} open`, "numbered hand-offs open", "the rest are notes and test comments that name a Day ahead"),
    fig4(R.between, `of ${R.merges}`, "merges between Days", `${n(R.stretches, "run", "runs")}; ${bk.other || 0} other, ${bk.spec || 0} spec or plan${bk.origin ? ", and the first commit" : ""}`));
  const K = R.kinds || {}, say = (id, t) => { $(id).textContent = t; };
  say("k-between", `(${R.between} in ${n(R.stretches, "stretch", "stretches")})`);
  say("k-pc", `(${bk.spec || 0})`);
  say("k-kinds", `Counted as graph 1 counts them: spec ${K.spec || 0}, code ${K.code || 0}, a Day's close ${K.close || 0}, other ${K.other || 0}${K.origin ? ", and the first commit" : ""}`);
  const d0 = R.days[0]; say("k-bw", d0 ? `${d0.ticked}/${d0.total} under a Day: built of written` : "built of written, under a Day");
  say("k-picked", `(${how.picked || 0})`); say("k-lapsed", `(${how.lapsed || 0})`); say("k-withdrawn", `(${how.withdrawn || 0})`);
  say("k-open", `(${R.open - R.numbered})`); say("k-num", `(${R.numbered})`);
  const bt = R.back_total;
  say("k-back", R.back ? `${bt.repeats} of ${bt.defects} defects repeat an earlier one; ${bt.past_fix} came back although a fix was in place: ${bt.gated} caught at a gate, ${bt.leaked} got past.`
    : `Old problems back: not counted yet.${R.back_error ? " " + R.back_error : ""}`);
  say("stamp", `Drawn from the page's data at ${R.head}${R.last_pr ? ` (#${R.last_pr})` : ""}, generated ${R.generated} · ${n(R.merges, "merge", "merges")} · the level cards above are graph 1's own`);

  // the lists under it
  const li = (ul, b, text) => { const l = h("li", "", null, ul); h("b", "", b, l); l.append(text); return l; };
  const dayList = ds => andList(ds.map(d => `Day ${d}`));
  const finds = $("finds"); finds.replaceChildren();
  const context = s => `${s.w.replace(/^outside any Day, merged /, "")}${s.next != null ? `, before Day ${s.next}'s ${s.first ? "first" : "next"} merge` : ", up to today"}`;
  li(finds, `${R.between} of the ${R.merges} merges were between Days.`, R.longest.length ? ` The longest ${R.longest.length === 1 ? "stretch" : "stretches"}: ${R.longest.map(s =>
    `${n(s.n, "merge", "merges")}, ${s.n > 1 ? `${s.a ? "#" + s.a : "the first commit"} to #${s.b}` : s.a ? "#" + s.a : "the first commit"} (${context(s)})`).join("; ")}.` : "");
  if (R.cut.length) li(finds, "A Day's work rarely ran in one piece.", ` ${R.cut.map(([d, k]) => `Day ${d} was cut into ${k} fragments`).join(", ")}.${R.unbroken.length ? ` Only ${dayList(R.unbroken)} ran unbroken.` : ""}`);
  if (R.gap.length) li(finds, `${n(R.gap.length, "promise was", "promises were")} written and never built:`,
    ` ${R.gap.map(g => `${g.id}, the hollow dash under Day ${g.d}`).join("; ")}. Nothing ahead builds ${R.gap.length === 1 ? "it" : "them"}.`);
  if (nA) li(finds, `${n(nA, "Day is", "Days are")} left to the ${stop ? "stop" : "end of the plan's list"}, and ${nA === 1 ? "it has no spec" : nA === 2 ? "neither has a spec" : "none has a spec"}.`,
    ` ${R.ahead.map(a => `Day ${a.day}${a.n ? ` is ${a.n}` : ""}, and ${n(a.w.length, "open hand-off waits", "open hand-offs wait")} for it`).join("; ")}. Their size cannot be drawn until their specs are written.`);
  R.lifted.forEach(s => li(finds, `The stop after Day ${s.day} was lifted.`, ` ${n(s.between, "merge", "merges")} went by between it and the next Day's first merge.`));
  const opened = $("opens"); opened.replaceChildren();
  R.opens.forEach(o => { const short = o.x.length > 150 ? o.x.slice(0, 150).replace(/\s+\S*$/, "") + "…" : o.x;
    const l = li(opened, o.id, `${o.to != null ? `, for Day ${o.to}` : ""}, opened at ${o.pr ? "#" + o.pr : "the first commit"}: ${short}`); l.setAttribute("tabindex", "0"); l.dataset.h = String(o.h);
    ["pointerover", "focusin"].forEach(ev => l.addEventListener(ev, () => lightH(o.h))); ["pointerleave", "focusout"].forEach(ev => l.addEventListener(ev, clear)); });
  if (!R.opens.length) h("li", "", "None.", opened);
  const bends = $("bends"); bends.replaceChildren();
  const cutAll = R.days.filter(d => d.frags > 1).length, whole = R.unbroken;
  [["An intron is cut out; this work is not.", " In a cell an intron is removed from the transcript. The merges between Days are tooling, the dashboard and plan changes: they build no promise, and the Days run on them."],
    ["Exons do not interleave.", ` Here ${R.strayed.length ? `${dayList(R.strayed)} ${R.strayed.length === 1 ? "has a fragment" : "have fragments"} away from ${R.strayed.length === 1 ? "its span" : "their spans"}, and ` : ""}${cutAll ? (whole.length ? `every Day but ${andList(whole.map(String))} was cut by merges between Days` : "every Day was cut by merges between Days") : "no Day was cut"}. The picture keeps the true order; the bracket is the Day's main span.`],
    ...(nA ? [["The Days ahead have no width.", ` ${dayList(R.ahead.map(a => a.day))} ${nA === 1 ? "has" : "have"} no spec, so nothing says how many merges or promises they hold. Their boxes are one size and mean nothing by it.`]] : []),
    ["Between Days is squeezed.", ` A cell of a Day is ${PC.toFixed(1)} px wide; a stretch between Days is 6 px and half a pixel for each merge, so its length understates it. The number over it is the count.`],
    ["No dates.", " The strand is in merge order. A long stretch may be one afternoon; graph 10 has the clock."]].forEach(([b, t]) => li(bends, b, t));

  // the pointer box, and what it lights: a hand-off's two merges, or a merge's hand-offs
  const show = (k, v) => { const d = rdgTip(R, k, v); if (!d) return false; tip.replaceChildren(); h("div", "t", d.t, tip); if (d.q) h("div", "q", d.q, tip);
    d.l.filter(Boolean).forEach(l => h("div", "l", l, tip)); tip.hidden = false; return true; };
  const place = (x, y) => { const w = tip.offsetWidth, ht = tip.offsetHeight; let t = y + 18; if (t + ht > innerHeight - 8) t = Math.max(8, y - ht - 12);
    tip.style.left = Math.max(8, Math.min(x + 14, innerWidth - w - 8)) + "px"; tip.style.top = t + "px"; };
  const lit = [];
  function clear() { fig.classList.remove("foc"); lit.splice(0).forEach(e => e.classList.remove("lit")); }
  const light = e => { if (e) { e.classList.add("lit"); lit.push(e); } };
  function lightH(j) { clear(); const x = R.h[+j]; if (!x || !arcs[+j]) return; light(arcs[+j]); [x.o, x.c].forEach(i => light(cells[i])); fig.classList.add("foc"); }
  const focusOn = b => { const k = b.getAttribute("data-k"), v = b.getAttribute("data-v");
    if (k === "h") return lightH(v);
    clear();
    if (k === "m") { const mine = R.h.map((x, j) => x.o === +v || x.c === +v ? arcs[j] : null).filter(Boolean); if (!mine.length) return; mine.forEach(light); light(b); fig.classList.add("foc"); } };
  const mark = e => e.target && e.target.closest ? e.target.closest(".b") : null;
  fig.addEventListener("pointerover", e => { const b = mark(e); if (b && show(b.getAttribute("data-k"), b.getAttribute("data-v"))) { place(e.clientX, e.clientY); focusOn(b); } else { tip.hidden = true; clear(); } });
  fig.addEventListener("pointermove", e => { if (!tip.hidden) place(e.clientX, e.clientY); });
  fig.addEventListener("pointerleave", () => { tip.hidden = true; clear(); });
  fig.addEventListener("focusin", e => { const b = mark(e); if (b && show(b.getAttribute("data-k"), b.getAttribute("data-v"))) { const r = b.getBoundingClientRect(); place(r.left, r.bottom); focusOn(b); } });
  fig.addEventListener("focusout", () => { tip.hidden = true; clear(); });
  if (typeof addEventListener === "function") addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });
  // a Day chosen on the page's buttons: its merges, its promises and its hand-offs stay as they are, the rest fade
  const own = (i, day) => i != null && m[i] && m[i].own === day;
  onDay.push(day => {
    Object.keys(cells).forEach(i => cells[i].classList.toggle("mk-dim", day != null && !own(+i, day)));
    stretches.forEach(r => r.classList.toggle("mk-dim", day != null));
    qs.forEach(q => q.classList.toggle("mk-dim", day != null && q.dataset.day !== String(day)));
    R.h.forEach((x, j) => { if (!arcs[j]) return; const on = day != null && (own(x.o, day) || own(x.c, day));
      arcs[j].classList.toggle("day", on); arcs[j].classList.toggle("mk-dim", day != null && !on); });
    reps.forEach(([g, d]) => g.classList.toggle("mk-dim", day != null && d !== day));
  });
  return fig;
}

