/* A link to a graph folded under its new drawing (#g1, #g2, #g6, #g7, #g10) opens every fold around it, and
   scrolls to it. A link to a graph that has left the page (#g3, #g4, #g5, #g8, #g9) lands on the empty anchor in the
   section drawn in its place, which is in no fold. */
function openFolds(target) {
  for (let e = target; e; e = e.parentElement || e.parentNode) if (e.tagName && String(e.tagName).toUpperCase() === "DETAILS") e.open = true;
  if (target && target.scrollIntoView) target.scrollIntoView({ block: "start" });
}
// `route` first turns to the page that holds the link's target (the front or the back), so that the folds it opens show.
function foldLinks(route) {
  const go = () => {
    const raw = (location.hash || "").slice(1), id = decodeURIComponent(raw);
    if (route) route(raw);
    if (id) openFolds(document.getElementById(id));
  };
  if (typeof addEventListener === "function") addEventListener("hashchange", go);
  go();
}

/* Which page holds a link's target: "back" and "front" name themselves, an id on the back page (`backIds`) is "back",
   any other id "front". No id is null: the page stays as it is. `hash` is the id as the address has it, without its "#". */
function viewFor(hash, backIds) {
  let id = String(hash || "").replace(/^#/, "");
  try { id = decodeURIComponent(id); } catch (e) { /* a stray "%" is read as it is */ }
  if (!id) return null;
  if (id === "back" || id === "front") return id;
  return backIds && backIds.has(id) ? "back" : "front";
}

/* The view a click turns the page to: the `data-view` of the button the click landed in, or null. Only a button
   counts: <html> carries the view shown as `data-view` too, and would match every click on the page. */
function viewButton(target) {
  const b = target && typeof target.closest === "function" ? target.closest("button[data-view]") : null;
  return b ? b.getAttribute("data-view") : null;
}

/* The closed line under a picture: the names of what its fold holds, so that a reader sees what is there without
   opening it. `items` are the fold's children as foldItems() reads them: a list's headings, a note's lead words, a
   table's title and row count, or a graph as it was. A heading "name · count, more" keeps its name, cut short, and its
   count. Past seven names the first six stand and "and N more" says the rest; the graph as it was is named last, always. */
function underLine(items) {
  const one = s => String(s == null ? "" : s).replace(/\s+/g, " ").trim();
  const cut = s => s.length > 72 ? `${s.slice(0, 71).trim()}…` : s;
  const head = t => { const s = one(t), at = s.indexOf(" · ");
    return at < 0 ? cut(s) : `${cut(s.slice(0, at).trim())} · ${s.slice(at + 3).split(",")[0].trim()}`; };
  const names = (items || []).filter(it => it.kind !== "old").flatMap(it => {
    if (it.kind === "list") return (it.heads || []).map(head);
    if (it.kind === "notes") return it.heads || [];
    if (it.kind === "table") { const t = one(one(it.title).split(" · ")[0].split(":")[0]); return t ? [t + (it.rows > 0 ? ` (${it.rows} rows)` : "")] : []; }
    return [];
  }).filter(Boolean);
  const shown = names.length > 7 ? [...names.slice(0, 6), `and ${names.length - 6} more`] : names;
  return (items || []).some(it => it.kind === "old") ? [...shown, "As it was"] : shown;
}

/* A fold's children as underLine() reads them: a list (div.find) by its headings, notes by the bold lead of each and the
   words after it up to the first ; : , or (, a closed table (details) by its summary and its rows that hold data, and a
   graph as it was (.mock-fold). Anything else, its own summary included, names nothing. */
function foldItems(fold) {
  return Array.from(fold.children).flatMap(k => {
    const c = k.classList;
    if (c.contains("find")) return [{ kind: "list", heads: Array.from(k.querySelectorAll("h3, h4")).map(x => x.textContent) }];
    if (c.contains("notes")) return [{ kind: "notes", heads: Array.from(k.children).flatMap(s => {
      const b = s.querySelector("b");
      if (!b) return [];
      const rest = s.textContent.replace(b.textContent, "").trim().split(/[;:,(]/)[0].trim();
      return [`${b.textContent} ${rest}`.trim()];
    }) }];
    if (c.contains("mock-fold")) return [{ kind: "old" }];
    // graphs 9 and 10 write their rows with no tbody: a row is data when it has a cell
    if (k.tagName === "DETAILS") { const s = k.querySelector("summary"); return [{ kind: "table", title: s ? s.textContent : "", rows: Array.from(k.querySelectorAll("table tr")).filter(r => r.querySelector("td")).length }]; }
    return [];
  });
}

/* The plan's yardsticks in one row under What needs attention. A yardstick where lower is better is judged as graph 2's
   gel judges it, on its last Day against its own average so far; the others are shown and not judged. */
function yardsticks(G) {
  if (!G || !Array.isArray(G.panels) || !G.panels.length) return null;
  const days = G.days || [], day = days.length ? days[days.length - 1] : null;
  const short = p => String(p.name).split(",")[0];
  const judged = G.panels.filter(p => p.lower_better === true), worse = judged.filter(p => p.verdict === "worse").map(short);
  const n = judged.length, w = worse.length;
  const lead = `on Day ${day}, the last Day counted: ` + (!w ? `none of the ${n} judged is worse than its own average so far`
    : w === 1 ? `1 of ${n} judged is worse than its own average so far` : `${w} of ${n} judged are worse than their own average so far`);
  const chips = G.panels.map(p => {
    const fmt = x => (p.unit === "$" ? "$" : "") + Number(x).toFixed(p.decimals || 0) + (p.unit && p.unit !== "$" ? ` ${p.unit}` : "");
    const on = p.lower_better === true, bad = on && p.verdict === "worse";
    const word = !on ? "not judged" : bad ? `worse than its average ${fmt(p.average)}`
      : p.verdict === "better" ? `better than its average ${fmt(p.average)}` : "level with its average";
    return { key: p.key, name: short(p), value: p.last && p.last.value != null ? fmt(p.last.value) : "–", word, cls: bad ? "bad" : on ? "" : "none",
      title: p.name + (p.kit != null ? `. The kit's figure: ${fmt(p.kit)}` : "") };
  });
  return { day, judged: n, worse, lead, chips };
}

function draw(M, DATA) {
  const $ = id => document.getElementById(id);
  const put = (id, ...kids) => { const box = $(id); box.replaceChildren(...kids.flat(Infinity).filter(c => c != null && c !== false)); return box; };
  const marks = [], resets = [];
  const forDays = (node, ds) => { node.dataset.days = ds.join(" "); marks.push(node); return node; };

  // The readout under a graph: what the graph says as a whole, until a mark is pointed at, tapped or tabbed to.
  function reader(g, first) {
    let on = null, base = first;
    const say = r => put(`${g}-read`, h("strong", null, r.t), r.b.map(line => h("span", null, rich(line))));
    const clear = () => { if (on) on.classList.remove("on"); on = null; };
    resets.push(() => { clear(); say(base); });
    say(first);
    const mark = (node, r) => {
      node.setAttribute("aria-label", r.t);
      const pick = () => { if (on === node) return; clear(); on = node; node.classList.add("on"); say(r); };
      ["mouseenter", "focus", "click"].forEach(ev => node.addEventListener(ev, pick));
      return node;
    };
    mark.base = r => { base = r; clear(); say(r); };  // a graph that redraws (graph 10, per date) says its new whole
    return mark;
  }
  const key = (id, items) => put(id, items.map(([cls, text, glyph]) => h("span", null, cls && h("i", { class: cls }, glyph || ""), text)));
  function table(id, T) {
    const cell = v => h("td", { class: typeof v === "number" ? "r" : null }, typeof v === "number" ? comma(v) : String(v));
    put(id, h("thead", null, h("tr", null, T.head.map(x => h("th", null, x)))), h("tbody", null, T.rows.map(r => h("tr", null, r.map(cell)))));
  }
  function graph(g, fn) {
    const m = M[g], failed = e => { put(`${g}-plot`, h("p", { class: "load-error" }, `This graph could not be drawn: ${e}`)); console.error(`${g}: ${e}`); };
    if (m.error) return failed(m.error);
    try { fn(m, reader(g, m.read)); table(`${g}-table`, m.table); } catch (e) { failed(String((e && e.message) || e)); }
  }
  const px = n => `${n.toFixed(1)}px`;

  /* the header */
  const H = M.head;
  $("eyebrow").textContent = [H.project, H.when && `read from git and GitHub on ${H.when}`, H.commit && `commit ${H.commit}`].filter(Boolean).join(" · ");
  const banner = $("demo-banner");
  banner.textContent = "Example data: this project has no day specs yet. The page will show real data after the first day spec merges.";
  banner.hidden = !H.demo;
  const missing = $("data-banner");
  missing.textContent = H.missing || "";
  missing.hidden = !H.missing;
  put("now", h("strong", null, "Now: "), H.now, " ", h("strong", null, "Next step: "), rich(H.next));
  if (H.took) $("words-took").textContent = H.took;
  /* needs attention, folded until opened or a chip is followed (openFolds): the headline, the strand of Days, the list worst first, the two folds, and a chip beside each graph's title */
  const A = M.attention, Y = M.yardsticks && !M.yardsticks.error ? M.yardsticks : null;
  if (M.yardsticks && M.yardsticks.error) console.error(`sticks model: ${M.yardsticks.error}`);
  // the section shows for the yardstick row alone, on a Day nothing needs attention
  $("attention").hidden = !A && !Y;
  $("attention-all").hidden = !A;
  try {
    $("sticks").hidden = !Y;
    if (Y) put("sticks", h("span", { class: "lead" }, h("b", null, "The plan's yardsticks"), " ", Y.lead),
      Y.chips.map(c => h("a", { href: "#gel", class: c.cls || null, title: c.title }, c.name, h("b", null, c.value), h("small", null, c.word))));
  } catch (e) { console.error(`sticks draw: ${(e && e.message) || e}`); }
  if (A) {
    const mark = (m, tip) => h("i", { class: `o ${m}`, title: tip || null, "aria-hidden": tip ? null : "true" });
    const lines = list => list.map(l => h("div", { class: "at-ln" }, h("span", { class: "mk" }, mark(l.mark)),
      h("b", { class: "id" }, l.ids, l.more.length ? h("details", { class: "at-more" }, h("summary", null, `and ${l.more.length} more`), l.more.join(" ")) : null),
      h("span", { class: "tx" }, rich(l.text)),
      h("span", { class: "at" }, l.at.length ? l.at.map(g => h("a", { href: `#${g.id}` }, g.title)) : "drawn in no graph")));
    put("attention-peek", A.head);
    put("attention-n", h("b", null, A.head), A.at, A.count ? ":" : ".");
    put("attention-groups", A.groups.map(g => h("div", { class: "at-g" }, h("div", { class: "at-big" }, mark(g.mark), String(g.n)),
      h("div", { class: "at-name" }, g.name), h("div", { class: "at-sub" }, g.sub))));
    $("attention-below").hidden = !A.below.length;
    put("attention-below", `Folded below, not in the ${A.count}:`, A.below.map(b => h("span", null, mark(b.mark), b.text)));
    put("attention-days-say", A.count ? `a highlighted band has something in the ${A.count}` : "");
    const strand = put("attention-days", A.days.map(d => h("div", { class: "at-col" + (d.end ? " pe" : "") },
      h("div", { class: "at-band" + (d.n ? " hot" : "") + (d.day == null ? " none" : "") }, d.label),
      h("div", { class: "at-stack" }, d.marks.map(k => mark(k.mark, k.tip))))));
    strand.style.setProperty("--n", String(A.days.length));
    strand.setAttribute("role", "img");
    strand.setAttribute("aria-label", A.daysSay);
    put("attention-list", A.groups.filter(g => g.lines.length).map(g => [h("h3", { class: "at-grp" }, mark(g.mark), g.title), lines(g.lines)]));
    [["never", "attention-never"], ["expected", "attention-known"]].forEach(([key, id]) => {
      const f = A.folded.find(x => x.key === key);
      $(id).hidden = !f;
      if (f) { put(`${id}-n`, f.title); put(`${id}-list`, lines(f.lines)); }
    });
    $("attention-unread").hidden = !A.unread.length;
    put("attention-unread", `Could not be read on this build, and not counted: ${A.unread.join("; ")}.`);
    Object.keys(NEEDS_TITLES).forEach(g => {
      const cs = A.chips[g] || [];
      $(`${g}-chips`).hidden = !cs.length;
      put(`${g}-chips`, cs.map(c => h("a", { class: "chip", href: "#attention-all", title: "Opens the list at the top of the page: What needs attention today?" }, mark(c.mark), c.text)));
    });
  }

  /* the quality score: the finished Days', or the chosen Day's */
  const Q = M.quality && !M.quality.error ? M.quality : null;
  const bar = n => h("span", { class: "q-bar" }, h("i", { style: `width:${n}%` }));
  const showScore = day => {
    $("quality").hidden = !Q;
    if (!Q) return;
    const v = day == null ? Q.all : Q.days[day];
    put("q-n", v ? String(v.n) : "–");
    put("q-of", v ? `quality of ${v.label}, out of 100${day == null && Q.mean != null ? `, counted over all of them at once; the Days' own scores average ${Q.mean}` : ""}`
      : `Day ${day} has no score: it is not finished`);
    put("q-rows", v ? v.parts.map(p => h("a", { class: "q-row", href: `#${p.graph}` }, h("span", { class: "q-name" }, p.name, p.low && h("span", { class: "q-low" }, "lowest")),
      bar(p.n), h("b", null, String(p.n)), h("span", { class: "q-where" }, `graph ${p.graph.slice(1)}`))) : []);
    table("q-table", { head: ["Part", "What is counted", "Count", "Share"], rows: v ? v.rows : [] });
  };
  showScore(null);
  const dq = v => v && h("b", { class: "dq" }, String(v.n));

  /* the day buttons: one day lit in every graph */
  let lit = null;
  const onDay = [showScore];  // what else happens when a day is picked: the score turns to it, graph 10 to its last date
  const relight = () => marks.forEach(node => node.classList.toggle("dim", lit !== null && !node.dataset.days.split(" ").includes(String(lit))));
  const chips = [null, ...M.days.map(d => d.day)].map(day => h("button", { type: "button", "aria-pressed": day === null ? "true" : "false" }, day === null ? ["All Days", Q && dq(Q.all)] : [`Day ${day}`, Q && dq(Q.days[day])]));
  chips.forEach((chip, i) => chip.addEventListener("click", () => {
    lit = i ? M.days[i - 1].day : null;
    chips.forEach((c, j) => c.setAttribute("aria-pressed", j === i ? "true" : "false"));
    relight();
    onDay.forEach(f => f(lit));
  }));
  put("days", h("span", null, "Highlight one Day in every graph:"), chips);
  // a Day's label in graphs 1 and 3 opens that Day in the cell, below them
  const toCell = day => dayToCell(day, M, $, typeof window === "undefined" ? null : window);

  /* Where we are, as a ring: a Day on it presses its button, a second press lets it go. The ring's middle says the next
     step, so the plain Now line hides while the ring is drawn, and is all the page says of where the work is without it. */
  {
    const w = M.whr, failed = e => { put("whr-scroll", h("p", { class: "load-error" }, `This graph could not be drawn: ${e}`)); console.error(`whr: ${e}`); };
    const press = day => { const i = M.days.findIndex(d => d.day === day); chips[i >= 0 && lit !== day ? i + 1 : 0].click(); };
    $("whr").hidden = !!w.empty;
    $("now").hidden = false;
    if (w.error) failed(w.error);
    else if (!w.empty) try { ringDraw(w, $, onDay, press); $("now").hidden = true; } catch (e) { failed(String((e && e.message) || e)); }
  }

  /* Graph 1 as the plan being read, in graph 1's place; graph 1 is folded under it, its level cards drawn in it */
  {
    const r = M.rdg, failed = e => { put("rdg-scroll", h("p", { class: "load-error" }, `This graph could not be drawn: ${e}`)); console.error(`rdg: ${e}`); };
    if (r.error) failed(r.error);
    else if (r.empty) put("rdg-scroll", h("p", { class: "load-error" }, "Not measured yet: ", rich(r.empty)));
    else try { readingDraw(r, $, onDay, toCell); } catch (e) { failed(String((e && e.message) || e)); }
  }

  /* Graph 2 as a gel, graphs 3 to 5 as proteins, graph 7 as proofreading, graph 8 as an energy budget, graph 9 as
     growth rings and graph 10 as an actogram, in their places; graphs 2, 7 and 10 are folded under theirs */
  // graph 10 turns to a date the actogram's row names, once both are drawn
  const onDate = [];
  [["gel", gelDraw], ["prt", protDraw], ["prf", prfDraw], ["atp", atpDraw], ["rng", rngDraw], ["act", actDraw]].forEach(([k, fn]) => {
    const g = M[k], failed = e => { put(`${k}-scroll`, h("p", { class: "load-error" }, `This graph could not be drawn: ${e}`)); console.error(`${k}: ${e}`); };
    if (g.error) failed(g.error);
    else if (g.empty) put(`${k}-scroll`, h("p", { class: "load-error" }, "Not measured yet: ", rich(g.empty)));
    else try { fn(g, $, onDay, k === "prt" ? toCell : onDate); } catch (e) { failed(String((e && e.message) || e)); }
  });
  // graph 7's other view, one Day opened; its switch is wired even where one of the two views cannot be drawn
  prfViews($);
  [["one", oneDraw]].forEach(([k, fn]) => {
    const g = M[k], failed = e => { put(`${k}-scroll`, h("p", { class: "load-error" }, `This graph could not be drawn: ${e}`)); console.error(`${k}: ${e}`); };
    if (g.error) failed(g.error);
    else if (g.empty) put(`${k}-scroll`, h("p", { class: "load-error" }, "Not measured yet: ", rich(g.empty)));
    else try { fn(g, $, onDay); } catch (e) { failed(String((e && e.message) || e)); }
  });
  /* The cell, first under its chapter (cellMount): what the browser offers is read here, so a test can pass its own */
  const cellEnv = { shadow: typeof ShadowRoot === "function", reduced: typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches,
    raf: typeof requestAnimationFrame === "function" ? f => requestAnimationFrame(f) : null };
  try {
    cellMount(M, $, onDay, cellEnv);
  } catch (e) { console.error(`cell: ${(e && e.message) || e}`); }
  /* The table under graph 10, then graph 11, each drawn or saying why not; neither takes a Day button. */
  try { prTimesShow(DATA.pr_times, $, howBlob(DATA)); } catch (e) { console.error(`pr-times: ${(e && e.message) || e}`); }
  try { rfxShow(M.rfx, $); } catch (e) { console.error(`rfx: ${(e && e.message) || e}`); }

  /* Graph 1 */
  graph("g1", (m, mark) => {
    const TOP = 200, ALL = 280, NS = "http://www.w3.org/2000/svg", n = m.merges.length, cols = Math.max(1, n + m.ahead.length);
    const Y = v => (v * TOP).toFixed(1);
    // A stepped line: each column's value runs across the column's own width, and a short step joins it to the next.
    const steps = ys => ys.map((y, i) => `${i ? "L" : "M"}${i},${Y(y)} L${i + 1},${Y(y)}`).join(" ");
    const yw = m.merges.map(x => x.yw), yb = m.merges.map(x => x.yb);
    let gapD = "", writtenD = "", builtD = "", projD = "";
    if (n) {
      // The gap is the band between the written steps and the built steps, so the built steps run back under them.
      gapD = steps(yw);
      for (let i = n - 1; i >= 0; i--) gapD += ` L${i + 1},${Y(yb[i])} L${i},${Y(yb[i])}`;
      gapD += " Z";
      // Written stays flat over the columns still to come, since no promise is added to it until a spec merges.
      writtenD = steps([...yw, ...m.ahead.map(() => yw[n - 1])]);
      builtD = steps(yb);
      projD = [`M${n - 0.5},${Y(yb[n - 1])}`, ...m.ahead.map((a, j) => `L${n + j + 0.5},${Y(a.yb)}`)].join(" ");
    }
    const path = (cls, d) => { const p = document.createElementNS(NS, "path"); p.setAttribute("class", cls); p.setAttribute("d", d); return p; };
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${cols} ${TOP}`); svg.setAttribute("preserveAspectRatio", "none"); svg.setAttribute("aria-hidden", "true");
    svg.append(path("gap", gapD), path("written", writtenD), path("built", builtD), path("proj", projD));
    const axis = h("div", { class: "g1-axis" }, h("span", { style: "top:0" }, "Day"), m.ticks.map(t => h("span", { style: `top:${px(22 + t.y * TOP - 7)}` }, t.label)),
      m.barTicks.map(t => h("span", { style: `top:${px(22 + ALL - t.h * 60 - 7)}` }, t.label)));
    const bands = h("div", { class: "g1-bands" }, m.bands.map((b, i) => forDays(h("div", { class: i % 2 ? "odd" : "", style: `flex-grow:${b.n}` }, b.day ? String(b.day) : "–"), b.day ? [b.day] : [])));
    const colsEl = h("div", { class: "g1-cols" },
      m.merges.map(x => forDays(mark(h("button", { type: "button", class: "g1-col" },
        h("span", { class: `pt ${x.kind}`, style: `top:${px(x.yb * TOP)}` }), x.open > 0 && h("span", { class: "open-bar", style: `height:${px(x.h * 60)}` })), x), x.day ? [x.day] : [])),
      m.ahead.map(a => forDays(mark(h("button", { type: "button", class: "g1-col ahead" }, h("span", { class: "pt todo", style: `top:${px(a.yb * TOP)}` }),
        h("span", { class: "g1-under" }, a.close ? "✓" : a.label)), a), [a.day])));
    const lines = [...m.ticks.map(t => t.y * TOP), TOP, ...m.barTicks.map(t => ALL - t.h * 60), ALL].map((y, i, a) => h("div", { class: `g1-line${y === TOP || i === a.length - 1 ? " strong" : ""}`, style: `top:${px(y)}` }));
    // Near the right edge the label goes left of the dashed line, where it has room (#213, B13).
    const today = h("div", { class: `g1-today${n / cols > 0.85 ? " end" : ""}`, style: `left:${(100 * n / cols).toFixed(2)}%` }, h("span", null, "today"));
    const area = h("div", { class: "g1-area" }, lines, svg, colsEl, today);
    const after = h("div", { class: "g1-after" },
      m.unknown.map(u => forDays(mark(h("button", { type: "button", class: "g1-unknown" }, h("strong", null, `Day ${u.day}`), h("span", null, "no spec yet"),
        h("span", null, "size unknown"), u.waits > 0 && h("span", { class: "g1-waits" }, `${u.waits} wait here`)), u), [u.day])),
      m.stop != null && h("div", { class: "g1-stop" }, h("span", null, "stop")),
      m.stop != null && h("div", { class: "g1-later" }, "After the stop: not specified until the maintainer lifts it"));
    put("g1-plot", h("div", { class: "g1", style: `min-width:${Math.max(820, (n + m.ahead.length) * 9 + m.unknown.length * 110 + 120)}px` }, axis,
      h("div", { class: "g1-main" }, h("div", { class: "g1-lane" }, bands, area), after)));
    $("g1-say").textContent = m.say;
    key("g1-key", m.key);
    // One card per level: who starts and who merges at it. The levels below the one marked "now" are passed;
    // a level with a count (Level 2) draws how far its run has got, as a bar.
    const at = m.ladder.findIndex(r => r.cls === "now");
    put("g1-ladder", m.ladder.map((r, i) => h("div", { class: `level ${r.cls}${i < at ? " done" : ""}` },
      h("span", { class: "lv" }, r.lv + (r.cls === "now" ? " · now" : "")), h("b", null, r.name),
      h("span", { class: "who" }, (r.who || []).map(([by, does]) => [h("i", { class: by }, by), ` ${does} `])),
      r.need && h("p", null, r.need),
      typeof r.of === "number" && h("span", { class: "track", role: "img", "aria-label": `${r.run} of ${r.of}` }, h("i", { style: `width:${Math.max(2, 100 * r.run / Math.max(1, r.of)).toFixed(1)}%` })),
      h("small", null, r.state))));
  });

  /* Graph 6 */
  graph("g6", (m, mark) => {
    const TOP = 200, ALL = 280, n = Math.max(1, m.merges.length);
    $("g6-say").textContent = m.say;
    key("g6-key", m.key.map(([k, text]) => [`pt ${k}`, text]));
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path"), svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    path.setAttribute("d", m.merges.filter(x => x.y != null).map((x, i) => `${i ? "L" : "M"}${(m.merges.indexOf(x) + 0.5).toFixed(1)},${(x.y * TOP).toFixed(1)}`).join(" "));
    svg.setAttribute("viewBox", `0 0 ${n} ${TOP}`); svg.setAttribute("preserveAspectRatio", "none"); svg.setAttribute("aria-hidden", "true"); svg.append(path);
    const axis = h("div", { class: "g6-axis" }, h("span", { style: "top:0" }, "Day"), m.ticks.map(t => h("span", { style: `top:${px(22 + t.y * TOP - 7)}` }, t.label)),
      m.barTicks.map(t => h("span", { style: `top:${px(22 + ALL - t.h * 60 - 7)}` }, t.label)));
    const bands = h("div", { class: "g6-bands" }, m.bands.map((b, i) => forDays(h("div", { class: i % 2 ? "odd" : "", style: `flex-grow:${b.n}` }, b.day ? String(b.day) : "–"), b.day ? [b.day] : [])));
    const cols = h("div", { class: "g6-cols" }, m.merges.map(x => forDays(mark(h("button", { type: "button", class: "g6-col" },
      x.y != null && h("span", { class: `pt ${x.kind}`, style: `top:${px(x.y * TOP)}` }), x.failed && h("span", { class: "pt failed" }),
      h("span", { class: "open-bar", style: `height:${px(x.h * 60)}` })), x), x.day ? [x.day] : [])));
    const lines = [...m.ticks.map(t => t.y * TOP), TOP, ...m.barTicks.slice(1).map(t => ALL - t.h * 60), ALL].map((y, i, a) => h("div", { class: `g6-line${y === TOP || i === a.length - 1 ? " strong" : ""}`, style: `top:${px(y)}` }));
    put("g6-plot", h("div", { class: "g6", style: `min-width:${Math.max(820, n * 9)}px` }, axis, h("div", { class: "g6-main" }, bands, h("div", { class: "g6-area" }, lines, svg, cols))));
  });

  /* Graph 7 */
  graph("g7", (m, mark) => {
    $("g7-say").textContent = m.say;
    key("g7-key", [["", "Cause:"], ...m.key.map(k => [k.cls, k.text]), ["", "Grey: how often a gate stopped something, all dates"]]);
    const P = m.pipe, dot = o => forDays(mark(h("button", { type: "button", class: `dot ${o.cause}${o.escaped ? " square" : ""}${o.back ? " ring" : ""}` }), o), [o.day]);
    // The valves: a full one for a gate that stops work, a small one for a check counted under PR checks, a pale one for the kit's.
    const valve = kind => {
      const s = document.createElementNS(SVG_NS, "svg"), big = kind === "valve", r = big ? 15 : 10;
      s.setAttribute("width", 2 * r); s.setAttribute("height", 2 * r); s.setAttribute("viewBox", `0 0 ${2 * r} ${2 * r}`); s.setAttribute("aria-hidden", "true");
      s.setAttribute("class", `valve ${kind}`);
      if (kind === "leak") { svgEl(s, "path", { class: "zig", d: "M26 6 l-6 4 l6 4 l-6 4 l6 4 l-6 4" }); s.setAttribute("width", 30); s.setAttribute("height", 30); s.setAttribute("viewBox", "0 0 30 30"); return s; }
      svgEl(s, "circle", { class: "body", cx: r, cy: r, r: r - 1 });
      svgEl(s, "circle", { class: "wheel", cx: r, cy: r, r: big ? 9 : 5.5 });
      if (big) { svgEl(s, "path", { class: "wheel", d: "M15 15 L24 15 M15 15 L10.5 22.8 M15 15 L10.5 7.2" }); svgEl(s, "circle", { class: "hub", cx: 15, cy: 15, r: 2.6 }); }
      return s;
    };
    const gate = g => h("div", { class: `pipe-row gate ${g.kind}` },
      h("div", { class: "pipe-name" }, g.names.map((nm, i) => h("div", { class: "one" }, mark(h("button", { type: "button" }, nm), g), g.subs[i] && h("span", { class: "sub" }, g.subs[i])))),
      h("div", { class: `pipe${g.names.length > 1 ? " two" : ""}` }, g.names.map(() => valve(g.kind))),
      h("div", { class: "pipe-side" }, g.stop && h("span", { class: "stop" }, g.stop), g.plain && h("span", { class: "nc" }, g.plain),
        g.dots && h("span", { class: "caught" }, g.caught), g.by && h("span", { class: "wsplit" }, g.by),
        g.dots && g.dots.length > 0 && h("div", { class: "tray" }, g.dots.map(dot))));
    const stage = (st, cls) => h("div", { class: `pipe-stage${cls ? ` ${cls}` : ""}` },
      h("div", { class: "pipe-row stage-head" }, h("div", { class: "t" }, st.n ? `${st.n} · ${st.name}` : st.name), h("div", { class: "pipe" }), h("div", { class: "n" }, st.note)),
      st.gates.map(gate));
    // The stages in their order by name: a looped one inside the track loop; before CI, the note that every pull request comes to it.
    const staged = P.stages.map(st => st.loop ? h("div", { class: "pipe-loop" }, h("span", { class: "loop-label" }, "once per track PR"), stage(st))
      : st.name === "CI on every pull request" ? [h("p", { class: "pipe-feed" }, "Every pull request comes through here: the spec change, each track and the close."), stage(st)] : stage(st));
    const end = (cls, text) => h("div", { class: `pipe-row ends ${cls}` }, h("div", { class: "end" }, text), h("div", { class: "pipe" }, h("div", { class: "end-cap" })), h("div"));
    // The split, the key and the readout sit in a panel beside the pipe that stays in view while the pipe scrolls past.
    put("g7-split",
      h("div", { class: "split", role: "img", "aria-label": P.phases.map(p => `${p.name} ${p.n}`).join(", ") },
        P.phases.map(p => h("div", { style: `flex:${Math.max(p.n, 0.0001)} 1 0` }, p.pct >= 6 ? `${p.pct}%` : ""))),
      h("div", { class: "split-key" }, P.phases.map(p => h("div", null, h("b", null, `${p.pct}%`), `${p.name} · ${p.n}`))));
    const pipeline = h("div", { class: "pipeline" },
      h("p", { class: "pipe-feed" }, "Beside every stage of the pipe, in the session:"), stage(P.hooks, "hooks-band"),
      h("div", { class: "pipe-body" },
        h("div", { class: "rail" }, h("span", null, `${P.escaped} got through a whole Day, caught on a later one`)),
        end("in", "A Day's work"), staged, end("out", "Next Day")),
      h("div", { class: "pipe-after" }, h("p", { class: "pipe-feed" }, "After a phase's last Day, outside the Day's pipe:"), stage(P.phase_end, "phase-end")));
    const sieve = h("div", { class: "sieve" },
      h("div", { class: "sieve-row head" }, h("div", { class: "sieve-day" }), h("div", { class: "sieve-gates" }, m.gates.map(g => h("div", { class: "sieve-gate" }, h("strong", null, g.name), h("span", null, g.sub)))),
        h("div", { class: "sieve-note" }, "Tags a second reader gave differently")),
      m.rows.map(r => forDays(h("div", { class: "sieve-row" }, h("div", { class: "sieve-day" }, `Day ${r.day}`),
        h("div", { class: "sieve-gates" }, r.cells.map(list => h("div", { class: "sieve-cell" }, list.slice(0, SIEVE_CAP).map(o => mark(h("button", { type: "button", class: `dot ${o.cause}${o.escaped ? " square" : ""}${o.back ? " ring" : ""}` }), o)),
          list.length > SIEVE_CAP ? h("span", { class: "sieve-more" }, `+${list.length - SIEVE_CAP}`) : null))),
        h("div", { class: "sieve-note mono" }, r.note)), [r.day])));
    // The same dots one row per Day: the only view that sets the Days side by side, to see whether catches move earlier.
    // Its own key, since it is read opened alone; a cell shows SIEVE_CAP dots and counts the rest, so one busy Day keeps its row's height.
    const sieveKey = h("div", { class: "legend sieve-key" }, m.key.map(k => h("span", null, h("i", { class: k.cls }), k.text)),
      h("span", null, `A cell shows at most ${SIEVE_CAP} dots; "+N" counts the rest. The share on the right: tags a blind reader gave differently, and ↑ or ↓ against the Day read before.`));
    put("g7-plot", pipeline);
    put("g7-days", h("details", { class: "by-day" }, h("summary", null, "By Day: each Day's catches side by side"), sieveKey, h("div", { class: "scroll-x" }, sieve)));
  });

  /* Graph 2 */
  graph("g2", (m, mark) => {
    key("g2-key", [["b-sw range", "Range of all Days"], ["b-sw last", "Last Day"], ["b-sw diamond", "Average so far"], ["b-sw kit", "The kit, with a person driving"]]);
    const pct = v => `${(100 * v).toFixed(1)}%`;
    // The trend, Day by Day, on the row's own scale; each Day's point lights with the Day buttons.
    const spark = (r, B) => {
      const s = document.createElementNS(SVG_NS, "svg"), X = p => (4 + p.x * 112).toFixed(1), Y = p => (30 - p.y * 26).toFixed(1);
      s.setAttribute("viewBox", "0 0 120 34"); s.setAttribute("class", "b-spark"); s.setAttribute("aria-hidden", "true");
      if (B.base != null) svgEl(s, "line", { class: "base", x1: 4, x2: 116, y1: Y({ y: B.base }), y2: Y({ y: B.base }) });
      svgEl(s, "path", { class: "trend", d: B.spark.map((p, i) => `${i ? "L" : "M"}${X(p)} ${Y(p)}`).join(" ") });
      B.spark.forEach((p, i) => forDays(svgEl(s, "circle", { class: i === B.spark.length - 1 ? "pt last" : "pt", cx: X(p), cy: Y(p), r: i === B.spark.length - 1 ? 2.8 : 1.8 }), [p.day]));
      return s;
    };
    put("g2-plot", h("div", { class: "bullets" },
      m.rows.flatMap(r => { const B = r.bullet; return [mark(h("div", { class: "b-row", tabindex: "0" },
        h("div", { class: "b-name" }, r.name, h("small", null, r.note)),
        h("div", { class: "b-bar" }, h("span", { class: "well" }), h("span", { class: "range", style: `left:${pct(B.lo)};width:${pct(Math.max(B.hi - B.lo, 0.005))}` }),
          h("span", { class: "last", style: `width:${pct(Math.max(B.last, 0.004))}` }), B.avg != null && h("span", { class: "diamond", style: `left:${pct(B.avg)}` }),
          B.base != null && h("span", { class: "kit", style: `left:${pct(B.base)}` })),
        spark(r, B),
        h("div", { class: "b-now" }, h("span", { class: B.cmp }, B.now), h("small", null, `Day ${B.day} · avg ${B.avgText}`))), B),
        r.foot && h("p", { class: "yard-foot" }, r.foot)]; }),
      m.waiting.map(w => h("div", { class: "b-row" }, h("div", { class: "b-name" }, w.name, h("small", null, "draws here once it is counted")), h("div", { class: "yard-wait" }, h("span", null, "Not measured yet: ", rich(w.why)))))));
  });

  /* Graph 10 */
  graph("g10", (m, mark) => {
    if (m.empty) { put("g10-plot", h("p", { class: "load-error" }, "Not measured yet: ", rich(m.empty))); return; }
    key("g10-key", [["sw busy", "Session busy"], ...m.runs.map(([k, text]) => [`sw run-${k}`, text]), ["", "Pull requests:"], ["sw spec", "Spec"], ["sw prod", "Code"], ["sw close", "The Day's close"], ["sw tooling", "Other (tooling, dashboard)"], ["sw failed", "Checks with a failure"], ["sw merge", "Merge"],
      ...(m.driver ? [["sw act", "The driver starts a session or sees a merge"], ["sw crash", "A session crashed"], ["sw park", "Parked, waiting for the maintainer"]] : [])]);
    const dates = m.dates.map(d => forDays(h("button", { type: "button", "aria-pressed": "false" }, d.label), d.days));
    put("g10-dates", h("span", null, "One date on the clock:"), dates);
    const show = i => {
      const d = m.dates[i];
      dates.forEach((c, j) => c.setAttribute("aria-pressed", j === i ? "true" : "false"));
      put("g10-plot", h("div", { class: "clock" },
        h("div", { class: "lane head" }, h("div", { class: "lane-name" }, m.zone), h("div", { class: "lane-bars" }, m.hours.map(x => h("span", { class: "hour", style: `left:${x.x.toFixed(2)}%` }, x.t)))),
        d.lanes.map(l => { const rows = Math.max(1, ...l.bars.map(b => (b.row || 0) + 1));
          return h("div", { class: "lane" }, h("div", { class: "lane-name" }, h("strong", null, l.name), h("span", null, l.sub)),
            h("div", { class: "lane-bars", style: rows > 1 ? `height:${26 + 20 * (rows - 1)}px` : null }, l.bars.map(b => forDays(mark(h("button", { type: "button", class: `lane-bar ${b.cls}`, style: `left:${b.x.toFixed(2)}%;width:${b.w.toFixed(2)}%${b.row ? `;top:${4 + 20 * b.row}px` : ""}` }), b), b.days)))); })));
      table("g10-table", d.table);
      mark.base(d.read);
      relight();
    };
    dates.forEach((c, i) => c.addEventListener("click", () => show(i)));
    onDay.push(day => { const i = m.dates.reduce((k, d, j) => d.days.includes(day) ? j : k, -1); if (i >= 0) show(i); });
    onDate.push(date => { const i = m.dates.findIndex(d => d.date === date); if (i >= 0) show(i); });
    show(m.at);
  });

  /* Graph 12, drawn beside graph 6: the plan against the specs, as the by-script mockup draws it (SVG) */
  /* The gene, first in its chapter: the plan read down to proved code */
  graph("gene", m => {
    if (m.empty) { put("gene-plot", h("p", { class: "load-error" }, "Not measured yet: ", rich(m.empty))); return; }
    // each class's sign beside its figure, as the picture draws it
    const sign = (w, hgt, ...marks) => { const s = document.createElementNS(SVG_NS, "svg"); s.setAttribute("width", w); s.setAttribute("height", hgt);
      s.setAttribute("viewBox", `0 0 ${w} ${hgt}`); s.setAttribute("aria-hidden", "true"); marks.forEach(([tag, attrs]) => svgEl(s, tag, attrs)); return s; };
    const dot = (cls, r) => sign(14, 14, ["circle", { class: cls, cx: 7, cy: 7, r }]);
    const SIGN = { proved: () => dot("proved", 6), unproved: () => dot("unproved", 5.2), unreplayable: () => dot("norun", 5.5), repair: () => dot("stale", 6), fails: () => dot("broken", 6),
      unbuilt: () => dot("unbuilt", 5.5), spliced: () => sign(22, 14, ["path", { class: "arc", d: "M1 12 Q11 -6 21 12" }], ["rect", { class: "ex skip", x: 7, y: 7, width: 8, height: 6, rx: 1.5 }]),
      regulatory: () => sign(12, 16, ["rect", { class: "rule", x: 1, y: 1, width: 10, height: 14 }]), switched: () => sign(12, 16, ["rect", { class: "notdue", x: 1, y: 1, width: 10, height: 14 }]),
      overdue: () => sign(12, 16, ["rect", { class: "overdue", x: 1, y: 1, width: 10, height: 14 }]) };
    put("gene-figs", m.figs.map(f => h("div", null, h("div", { class: "num" }, SIGN[f.cls](), String(f.n)), h("div", { class: "what" }, f.what), h("div", { class: "sub" }, f.sub))));
    $("gene-total").textContent = String(m.total);
    const fig = geneDraw(m, $("gene-plot"), $("gene-tip"), forDays);
    put("gene-finds", m.finds.map(f => {
      const li = h("li", { tabindex: f.ids.length ? 0 : null }, h("b", null, f.b), " ", rich(f.text));
      if (f.ids.length) { [["pointerenter", "focus"], ["pointerleave", "blur"]].forEach(([a, b], off) => [a, b].forEach(ev => li.addEventListener(ev, () => off ? fig.clear() : fig.light(f.ids)))); }
      return li; }));
    const plain = list => list.map(([b, text]) => h("li", null, h("b", null, rich(b)), rich(text)));
    put("gene-expected", plain(m.expected)); put("gene-bends", plain(m.bends));
  });

  /* The merge graph, in graph 6's place: the merges against the criteria they give evidence to. Its switch to the
     promises rewritten is wired first, so that in a browser mergeDraw's own listeners run after it and set the rows. */
  mrgViews($);
  {
    const m = M.mrg, failed = e => { put("mrg-scroll", h("p", { class: "load-error" }, `This graph could not be drawn: ${e}`)); console.error(`mrg: ${e}`); };
    if (m.error) failed(m.error);
    else if (m.empty) put("mrg-scroll", h("p", { class: "load-error" }, "Not measured yet: ", rich(m.empty)));
    else try { mergeDraw(m, $, onDay); } catch (e) { failed(String((e && e.message) || e)); }
  }
  [["rew", rewDraw]].forEach(([k, fn]) => {
    const g = M[k], failed = e => { put(`${k}-scroll`, h("p", { class: "load-error" }, `This graph could not be drawn: ${e}`)); console.error(`${k}: ${e}`); };
    if (g.error) failed(g.error);
    else if (g.empty) put(`${k}-scroll`, h("p", { class: "load-error" }, "Not measured yet: ", rich(g.empty)));
    else try { fn(g, $, onDay); } catch (e) { failed(String((e && e.message) || e)); }
  });

  graph("g12", m => {
    if (m.empty) { put("g12-plot", h("p", { class: "load-error" }, "Not measured yet: ", rich(m.empty))); return; }
    put("g12-say", rich(m.say));
    planBar(m, $("g12-plot"), $("g12-tip"), $("g12-panel"), forDays, resets);
    planLadder(m.chart, $("g12-ladder"), $("g12-ltip"));
  });

  /* the foot of the page */
  put("caveats", M.caveats.map(c => h("li", null, rich(c))));
  put("not-measured", M.notMeasured.map(([name, why]) => h("li", null, h("b", null, name), ": ", rich(why))));
  // the file map: placed and laid out in Python (spec_drift_files), so it takes no Day button
  try { filDraw(DATA.file_map, $); } catch (e) {
    put("fil-scroll", h("p", { class: "load-error" }, `This graph could not be drawn: ${(e && e.message) || e}`)); console.error(`fil: ${(e && e.message) || e}`);
  }
  document.addEventListener("keydown", e => { if (e.key === "Escape") resets.forEach(r => r()); });

  /* The closed line under each picture, read from what its fold holds, and read again when that changes (a list
     redrawn for a Day). A line is written only when it differs, so its own writing does not start it again. */
  try {
    const said = new Map();
    const line = fold => {
      try {
        const t = underLine(foldItems(fold));
        if (said.get(fold.id) === t.join("\n")) return;
        said.set(fold.id, t.join("\n"));
        put(`${fold.id}-n`, t.map(x => h("span", null, x)));
      } catch (e) { console.error(`${fold.id}: ${(e && e.message) || e}`); }
    };
    Array.from(document.querySelectorAll("details.under")).forEach(fold => {
      line(fold);
      if (typeof MutationObserver === "function") new MutationObserver(() => line(fold)).observe(fold, { childList: true, subtree: true, characterData: true });
    });
  } catch (e) { console.error(`under: ${(e && e.message) || e}`); }

  /* Two pages: the front, and the back with five graphs moved there as they were. A link, or the address on load,
     turns to the page that holds its target (viewFor); a button turns it by hand and goes to the top of the page shown.
     The graphs fit themselves on a resize, so one is sent for the page that has just been shown. */
  let route = null;
  try {
    const back = $("v-back"), backIds = new Set([back.id, ...Array.from(back.querySelectorAll("[id]")).map(e => e.id)]);
    const showPage = v => {
      $("v-front").hidden = v !== "front";
      $("v-back").hidden = v !== "back";
      document.documentElement.dataset.view = v;
      Array.from(document.querySelectorAll(".views [data-view]")).forEach(b => b.setAttribute("aria-pressed", String(b.getAttribute("data-view") === v)));
      if (typeof Event === "function") window.dispatchEvent(new Event("resize"));
    };
    put("back-n", `${back.querySelectorAll("section.graph").length} graphs`);
    document.addEventListener("click", e => {
      const v = viewButton(e.target);
      if (!v) return;
      showPage(v);
      try { history.replaceState(null, "", `#${v}`); } catch (x) { /* the address keeps its old name */ }
      const top = $(`v-${v}`);
      if (top && top.scrollIntoView) top.scrollIntoView({ block: "start" });
    });
    route = raw => { const v = viewFor(raw, backIds); if (v) showPage(v); };
  } catch (e) { console.error(`views: ${(e && e.message) || e}`); }
  foldLinks(route);
  // the old page, by its tag, on the repository the build read: the page names no repository of its own
  const blob = howBlob(DATA), old = document.getElementById("old-page");
  if (blob && old) old.setAttribute("href", blob.replace(/blob\/main\/$/, "tree/dashboard-v1/docs/dashboard"));
}

