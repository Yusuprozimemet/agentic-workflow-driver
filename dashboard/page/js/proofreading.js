/* Graph 7 as proofreading, as the mockup at #228 draws it: one stream of defects, thinning left to right at each layer
   of checking. Counted in dashboard/build/pipeline/counts/spec_drift_views.py (proofreading), by graph 7's rules; this lays it out and words
   it, and counts nothing. `get` finds an element by its id; `onDay` is the page's Day buttons. Colours are in
   css/proofreading.css, under #prf. */
const PRF_MEM = [316, 704, 872, 1060];  // each layer's membrane, left to right
// The trays under the stream, [x, width]: one per layer for its gates, the leak's after the first layer, the marks'.
const PRF_TRAY = { layers: [[20.5, 299], [514.5, 193], [726.5, 149], [894.5, 169]], leak: [338.5, 165], out: [1084.5, 167] };
const PRF_WORD = ["no", "one", "two", "three", "four", "five", "six"];
// one count of a checking agent on its known cases, as a sentence: its rate, its clean cases, and the catches read with it
function prfCount(c) {
  const clean = c.clean_of ? `raised nothing on ${c.clean} of ${c.clean_of} clean case${c.clean_of === 1 ? "" : "s"}` : "has no clean case";
  const on = !c.caught ? "no catch is read with it yet" : `read for ${daySpan(c.days)}, ${comma(c.caught)} ${c.caught === 1 ? "catch" : "catches"}${c.early ? `, ${comma(c.early)} of them from before it` : ""}`;
  return `Its count of ${shortDate(c.since)} names ${c.named} of ${c.of} known faults at worst (${c.hit_pct}%) and ${clean}: ${on}.`;
}
function prfDraw(P, get, onDay) {
  if (!P || P.empty) return null;  // without the gates' runs and cost there is no stream: the section says why
  const $ = id => get("prf-" + id), fig = $("fig"), tip = $("tip");
  const el = (n, a, txt, parent) => { const e = document.createElementNS(SVG_NS, n); for (const k in a) if (a[k] != null) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; (parent || fig).appendChild(e); return e; };
  const f = v => (+v).toFixed(1).replace(/\.0$/, "");
  const n = (k, one, many) => `${k} ${k === 1 ? one : many}`;
  const G = P.gates, L = P.layers.map(x => Object.assign({ leak: 0, gated: x.caught, gated_pct: x.pct }, x)), T = P.total, k = Math.min(0.4, 143.6 / T), Y0 = 66, last = L.length - 1;
  const leak = G.find(g => g.key === P.leak), lower1 = s => s.charAt(0).toLowerCase() + s.slice(1);
  const layerWord = i => lower1(L[i].name), gateAt = key => (G.find(g => g.key === key) || {}).at;
  fig.replaceChildren();
  fig.setAttribute("aria-label", "All defects as one stream running left to right through four layers of checking; under each layer a tray of the defects caught there, one dot each, grouped by gate; at the right what the Days' own checks let through; below, the hooks' refusals");
  const defs = el("defs", {});
  const grad = el("linearGradient", { id: "prf-grad-in", x1: 0, x2: 1, y1: 0, y2: 0 }, null, defs);
  el("stop", { offset: 0, "stop-color": "var(--prf-flow)", "stop-opacity": 0 }, null, grad);
  el("stop", { offset: 1, "stop-color": "var(--prf-flow)", "stop-opacity": 1 }, null, grad);
  const pat = el("pattern", { id: "prf-pat-leak", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, null, defs);
  el("rect", { width: 6, height: 6, fill: "var(--prf-flow)" }, null, pat);
  el("rect", { width: 2.2, height: 6, fill: "var(--prf-flow-2)" }, null, pat);

  // the stream: each layer's catches drop out at its membrane, the leak's before the second layer's gates
  const drops = [];
  L.forEach((x, i) => {
    if (leak && leak.layer === i) drops.push({ n: leak.caught, R: PRF_TRAY.leak[0] + 131.5, leak: true, layer: i });
    drops.push({ n: x.caught - (leak && leak.layer === i ? leak.caught : 0), R: PRF_MEM[i] - 5, layer: i });
  });
  let left = T;
  drops.forEach(d => { d.before = left; left -= d.n; d.after = left; d.w = d.n * k; d.x0 = d.R - d.w - 9; });
  const shown = drops.filter(d => d.n > 0);
  el("rect", { class: "flow-in", x: 20, y: Y0, width: 34, height: f(T * k) });
  let from = 53.5;
  shown.forEach(d => { el("rect", { class: "flow", x: f(from), y: Y0, width: f(d.x0 + 0.5 - from), height: f(d.before * k) }); from = d.x0; });
  if (left > 0) el("rect", { class: "flow", x: f(from), y: Y0, width: f(1252 - from), height: f(left * k) });
  shown.forEach(d => { const top = Y0 + d.after * k, w = d.w, R = d.R;
    const p = `M${f(d.x0)} ${f(top)}A${f(w + 9)} ${f(w + 9)} 0 0 1 ${f(R)} ${f(top + w + 9)}V245H${f(R - w)}V${f(top + w + 9)}A9 9 0 0 0 ${f(d.x0)} ${f(top + w)}Z`;
    el("path", { class: "flow", d: p });
    if (d.leak) el("path", { class: "leakflow", d: p }); });
  el("path", { class: "tail", d: "M1070 67H1252" });

  // the trays, each gate's dots in it; a tray grows when its gates need more room than the mockup's
  const trays = L.map((x, i) => ({ xw: PRF_TRAY.layers[i], layer: i, gates: G.filter(g => g.layer === i && g !== leak) }));
  if (leak) trays.splice(leak.layer, 0, { xw: PRF_TRAY.leak, layer: leak.layer, gates: [leak], leak: true });
  const bins = trays.map(t => el("rect", { class: t.leak ? "bin leak" : "bin", x: t.xw[0], y: 240.5, width: t.xw[1], height: 275, rx: 6 }));
  shown.forEach(d => { el("rect", { class: "flow", x: f(d.R - d.w), y: 238, width: f(d.w), height: 6 });
    if (d.leak) el("rect", { class: "leakflow", x: f(d.R - d.w), y: 238, width: f(d.w), height: 6, style: "stroke:none" }); });
  const index = new Map(P.defects.map((o, i) => [o, i])), ix = new Map(P.defects.map((o, i) => [o.id, i]));
  const dotEls = [], dotsOf = {}, grpOf = {}, perOf = {};
  const cost = g => [g.runs != null ? `${n(g.runs, "run", "runs")} · ${money(g.cost)}` : "", g.per != null ? `about ${money(g.per)} a catch` : "",
    g.by ? `by: tracks ${g.by.track} · self ${g.by.self} · other ${g.by.other}` : "", g.caught ? "" : (g.none || "none in the Notes yet")].filter(Boolean);
  let deepest = 0;
  trays.forEach(t => {
    const [x, w] = t.xw, per = Math.floor((w - 23) / 13), hx = x + 6.5, hw = w - 13, tx = hx + 5, rx = hx + hw - 5;
    let bottom = null;
    t.gates.forEach(g => {
      const gi = G.indexOf(g);
      let y = 253;
      if (bottom != null) { el("path", { class: "sep", d: `M${f(tx)} ${f(bottom + 6)}H${f(rx)}` }); y = bottom + 10; }
      const grp = el("g", { class: "b grp", "data-k": "g", "data-v": gi, "data-per": per, tabindex: 0, role: "group", "aria-label": `${g.label}: ${g.caught} caught` });
      const hit = el("rect", { class: "hit", x: f(hx), y: f(y), width: f(hw), height: 0, rx: 4 }, null, grp);
      el("text", { x: f(tx), y: f(y + 14), class: "t-g" }, g.label, grp);
      el("text", { x: f(rx), y: f(y + 14), class: "t-gn", "text-anchor": "end" }, String(g.caught), grp);
      if (g.sub) el("text", { x: f(tx), y: f(y + 26), class: "t-gs" }, g.sub, grp);
      const top = y + (g.sub ? 32 : 20), mine = P.causes.flatMap(c => P.defects.filter(o => o.gate === g.key && o.cause === c));
      grpOf[gi] = grp; perOf[gi] = per; dotsOf[gi] = [];
      mine.forEach((o, j) => {
        const cx = tx + (j % per) * 13, cy = top + Math.floor(j / per) * 13, c = `c-${o.cause}`, i = index.get(o);
        const b = el("g", { class: ["b", "d", o.escaped && "sq", o.back && "bk"].filter(Boolean).join(" "), "data-k": "d", "data-v": i, "data-g": gi, tabindex: -1, role: "img",
          "aria-label": `${o.id}, Day ${o.day}, ${o.cause}, ${g.at}${o.back ? ", came back" : ""}${o.escaped ? ", made on an earlier Day" : ""}` });
        el("rect", { class: "hit", x: f(cx), y: f(cy), width: 13, height: 13 }, null, b);
        if (o.escaped && o.back) { el("rect", { class: "rg", x: f(cx + 0.8), y: f(cy + 0.8), width: 11.4, height: 11.4, rx: 2.6 }, null, b);
          el("rect", { class: c, x: f(cx + 2.8), y: f(cy + 2.8), width: 7.4, height: 7.4, rx: 1.2 }, null, b); }
        else if (o.escaped) el("rect", { class: c, x: f(cx + 2.8), y: f(cy + 2.8), width: 7.4, height: 7.4, rx: 1.2 }, null, b);
        else if (o.back) { el("circle", { class: "rg", cx: f(cx + 6.5), cy: f(cy + 6.5), r: 5.6 }, null, b); el("circle", { class: c, cx: f(cx + 6.5), cy: f(cy + 6.5), r: 3.4 }, null, b); }
        else el("circle", { class: c, cx: f(cx + 6.5), cy: f(cy + 6.5), r: 4 }, null, b);
        dotEls[i] = { b, o }; dotsOf[gi].push(b);
      });
      let ly = top + Math.ceil(mine.length / per) * 13;
      cost(g).forEach(s => { ly += 12; el("text", { x: f(tx), y: f(ly), class: "t-cost" }, s, grp); });
      bottom = ly + 5;
      hit.setAttribute("height", f(bottom - y));
    });
    // the close's tray ends with the second reader, who reads every Day's tags at its close
    if (t.layer === 2 && !t.leak) {
      const sy = (bottom == null ? 247 : bottom + 6), R = P.reader;
      el("path", { class: "sep", d: `M${f(tx)} ${f(sy)}H${f(rx)}` });
      el("text", { x: f(tx), y: f(sy + 18), class: "t-g" }, "A second reader");
      el("text", { x: f(tx), y: f(sy + 30), class: "t-gs" }, "relabel.py, the defect-rater");
      const said = R ? [`${comma(R.differ)} of ${comma(R.tags)} tags read`, "differently"] : ["no Day's tags read", "yet"];
      said.forEach((s, j) => el("text", { x: f(tx), y: f(sy + 42 + 12 * j), class: "t-cost" }, s));
      bottom = sy + 42 + 12 * (said.length - 1) + 5;
    }
    deepest = Math.max(deepest, bottom || 0);
  });

  // the layers: a membrane each, and what it caught of what reached it
  L.forEach((x, i) => { const mx = PRF_MEM[i];
    el("rect", { class: "mem", x: f(mx - 3.5), y: 57, width: 7, height: 180, rx: 3.5 });
    el("path", { class: "mem-c", d: `M${mx} 62V232` });
    const say = x.leak > 0 ? `gates catch ${x.gated} of ${x.reached} · ${x.gated_pct}%` : i === last && x.caught === x.reached ? `finds the last ${x.caught}: no rate` : `catches ${x.caught} of ${x.reached} · ${x.pct}%`;
    const b = el("g", { class: "b lay", "data-k": "L", "data-v": i, tabindex: 0, role: "group", "aria-label": `Layer ${i + 1}, ${x.name}: ${say}` });
    el("rect", { class: "hit", x: f(mx + 4 - 172), y: 6, width: 172, height: 48, rx: 4 }, null, b);
    const t = el("text", { x: f(mx + 4), y: 20, class: "t-name", "text-anchor": "end" }, null, b);
    el("tspan", { class: "k" }, String(i + 1), t); el("tspan", {}, ` ${x.name}`, t);
    el("text", { x: f(mx + 4), y: 33, class: "t-bio", "text-anchor": "end" }, x.bio.toUpperCase(), b);
    el("text", { x: f(mx + 4), y: 48, class: "t-sec", "text-anchor": "end" }, say, b); });
  el("text", { x: 20, y: 48, class: "t-note" }, "Every defect in the Days' Notes");
  // how many are still in the stream: before the first drop, and after each membrane
  const label = (x, count, first) => { const hh = count * k, cap = first ? "defects, none caught yet" : "still uncaught";
    if (hh >= 100) { el("text", { x: f(x), y: f(Y0 + hh / 2 + 5), class: "t-on", "text-anchor": "middle" }, comma(count)); el("text", { x: f(x), y: f(Y0 + hh / 2 + 22), class: "t-cap", "text-anchor": "middle" }, cap); }
    else if (hh >= 40) { el("text", { x: f(x), y: f(Y0 + hh / 2 + 2), class: "t-on m", "text-anchor": "middle" }, comma(count)); el("text", { x: f(x), y: f(Y0 + hh / 2 + 17), class: "t-cap", "text-anchor": "middle" }, cap); }
    else el("text", { x: f(x), y: f(Y0 + hh / 2 + (hh >= 16 ? 4.6 : 4)), class: hh >= 16 ? "t-on s" : "t-on xs", "text-anchor": "middle" }, `${comma(count)} ${cap}`); };
  if (shown.length) label((53.5 + shown[0].x0 + 0.5) / 2, T, true);
  L.slice(0, last).forEach((x, i) => { const next = shown.find(d => d.layer > i);
    if (x.went_on > 0) label((PRF_MEM[i] + (next ? next.x0 : 1252)) / 2, x.went_on, false); });
  shown.forEach(d => { const word = d.leak ? `${comma(d.n)}, no gate` : `${comma(d.n)} caught`;
    if (d.w >= 60) el("text", { x: f(d.R - d.w / 2), y: 232, class: "t-drop in", "text-anchor": "middle" }, word);
    else el("text", { x: f(d.x0 + 3), y: 228, class: "t-drop", "text-anchor": "end" }, word); });

  // past every layer: what the Days' own checks let through, the escapes and the problems that came back
  const out = el("rect", { class: "bin out", x: PRF_TRAY.out[0], y: 240.5, width: PRF_TRAY.out[1], height: 275, rx: 6 });
  el("text", { x: 1084, y: 20, class: "t-name" }, "Past every layer");
  el("text", { x: 1084, y: 33, class: "t-bio" }, "WHAT SURVIVES IS A MUTATION");
  const N = P.never;
  if (N && N.left != null) {
    const k = N.estimated;
    el("text", { x: 1084, y: 48, class: "t-sec" }, `about ${comma(N.left)} never found`);
    el("text", { x: 1084, y: 61, class: "t-sec" }, `an estimate: ${comma(N.low)} to ${comma(N.high)}`);
    ["The count itself ends at zero:", "a defect is counted only once", "somebody found it. The", `estimate is from what ${PRF_WORD[k] || k}`,
      k === 1 ? "agent misses on faults known" : "agents miss on faults known", "to be there."].forEach((s, j) => el("text", { x: 1084, y: 91 + 13 * j, class: "t-note" }, s));
  } else {
    el("text", { x: 1084, y: 48, class: "t-sec" }, "never found: not estimated");
    ["The count ends at zero: a", "defect is counted only once", "somebody found it. What nobody", "found is not here."].forEach((s, j) => el("text", { x: 1084, y: 91 + 13 * j, class: "t-note" }, s));
  }
  el("text", { x: 1096, y: 267, class: "t-g" }, "Let through by a Day's");
  el("text", { x: 1096, y: 280, class: "t-g" }, "own checks");
  const M = P.marks, perLayer = m => m.layers.map((c, i) => c ? `${layerWord(i)} ${c}` : "").filter(Boolean);
  let my = 288;
  [["esc", M.escaped, `${M.escaped.n} made on an earlier Day, caught on a later one`, ["made on an earlier Day,", "caught on a later one"]],
    ["back", M.back, `${M.back.n} the same problem as an earlier defect, back again`, ["the same problem as an", "earlier defect, back again"]]].forEach(([key, m, aria, sec]) => {
    const b = el("g", { class: "b mk", "data-k": "mk", "data-v": key, tabindex: 0, role: "group", "aria-label": aria });
    const hit = el("rect", { class: "hit", x: 1091, y: my, width: 154, height: 0, rx: 4 }, null, b);
    if (key === "esc") el("rect", { class: "c-other", x: 1097, y: my + 8, width: 9, height: 9, rx: 1.4 }, null, b);
    else { el("circle", { class: "rg", cx: 1102, cy: my + 14, r: 6.4 }, null, b); el("circle", { class: "c-other", cx: 1102, cy: my + 14, r: 3.8 }, null, b); }
    el("text", { x: 1116, y: my + 23, class: "t-big" }, comma(m.n), b);
    sec.forEach((s, j) => el("text", { x: 1096, y: my + 36 + 13 * j, class: "t-sec" }, s, b));
    const lines = perLayer(m);
    lines.forEach((s, j) => el("text", { x: 1096, y: my + 64 + 12 * j, class: "t-cost" }, s, b));
    const bottom = lines.length ? my + 64 + 12 * (lines.length - 1) + 6 : my + 55;
    hit.setAttribute("height", f(bottom - my)); my = bottom + 2;
  });
  el("text", { x: 1096, y: f(my + 9), class: "t-gs" }, `${n(M.both, "dot carries", "dots carry")} both marks`);
  deepest = Math.max(deepest, my + 9);
  const H = Math.max(275, deepest + 14 - 240.5);
  [...bins, out].forEach(r => r.setAttribute("height", f(H)));

  // the hooks, beside the stream: they refuse a call, they catch no defect
  const B = 240.5 + H + 22, HK = P.hooks || { guards: [], refused: 0 }, most = Math.max(1, ...HK.guards.map(g => g.refused)), sc = Math.min(2.2, 250 / most);
  const BH = Math.max(66, 16 * HK.guards.length + 18);
  el("rect", { class: "bin out", x: 20.5, y: f(B), width: 1231, height: BH, rx: 6 });
  el("text", { x: 32, y: f(B + 20.5), class: "t-name" }, "The hooks");
  el("text", { x: 98, y: f(B + 20.5), class: "t-bio" }, "REFLEXES");
  el("text", { x: 32, y: f(B + 37.5), class: "t-sec" }, "They refuse a call. They do not catch a defect,");
  el("text", { x: 32, y: f(B + 51.5), class: "t-sec" }, "so they are not in the stream.");
  let end = 434;
  HK.guards.forEach((g, i) => { const w = g.refused * sc, y = B + 16 * i;
    const b = el("g", { class: "b hk", "data-k": "h", "data-v": g.guard, tabindex: 0, role: "img", "aria-label": `${g.guard}: ${g.refused} refused` });
    el("rect", { class: "hit", x: 342, y: f(y + 9.5), width: f(w + 132), height: 15, rx: 3 }, null, b);
    el("text", { x: 426, y: f(y + 20.5), class: "t-sec", "text-anchor": "end" }, g.guard, b);
    el("rect", { class: "hbar", x: 434, y: f(y + 12.5), width: f(w), height: 9, rx: 1.5 }, null, b);
    el("text", { x: f(434 + w + 6), y: f(y + 21), class: "t-gn" }, comma(g.refused), b);
    end = Math.max(end, 434 + w); });
  el("text", { x: f(end + 70), y: f(B + 29.5), class: "t-big" }, comma(HK.refused));
  el("text", { x: f(end + 70 + 51), y: f(B + 29.5), class: "t-sec" }, "calls refused, all dates");
  if (HK.runs != null) el("text", { x: f(end + 70), y: f(B + 47.5), class: "t-cost" }, `${n(HK.runs, "run", "runs")} · ${money(HK.cost)}`);
  ["cap-output trims long output.", "It never refuses, so it has", "no count here."].forEach((s, j) => el("text", { x: 1014, y: f(B + 23.5 + 14 * j), class: "t-note" }, s));
  fig.setAttribute("viewBox", `0 0 1272 ${f(B + BH + 9.5)}`);

  // the line of figures, the key's counts, CI's counts and the stamp
  const fig4 = (num, small, what, sub) => h("div", null, h("div", { class: "num" }, num, small && h("small", null, small)), h("div", { class: "what" }, what), h("div", { class: "sub" }, sub));
  const priced = G.filter(g => g.per != null).sort((a, b) => a.per - b.per), cheap = priced[0], dear = priced[priced.length - 1];
  const late = P.late.length ? `; ${daySpan(P.late)} left out, merged after it` : "";
  const reachedLast = L[last].reached;
  $("figs").replaceChildren(
    fig4(comma(T), null, "defects", `in the Notes of ${n(P.days.length, "Day", "Days")}; ${P.cause_counts.spec} ${P.cause_counts.spec === 1 ? "was" : "were"} in a spec`),
    fig4(`${L[0].share}%`, null, "caught before any code", `${L[0].caught} of ${T}, by the auditors and the spec-change pull request`),
    fig4(`${Math.round(100 * reachedLast / T)}%`, null, `reached "${lower1(L[last].name)}"`, `${reachedLast} of ${T} got past the close`),
    priced.length ? fig4(money(cheap.per), priced.length > 1 ? `to ${money(dear.per)}` : null, priced.length > 1 ? "a catch, cheapest and dearest gate" : "a catch, at the one gate with a cost",
      `${priced.length > 1 ? `${cheap.at}; ${dear.at}` : cheap.at}. Of the ${n(priced.length, "gate", "gates")} with a cost on record, over the catches of the Days merged by the count${late}`)
      : fig4("–", null, "a catch", "no gate has a cost on record yet"));
  const icon = (shape, cls) => { const s = document.createElementNS(SVG_NS, "svg"); const a = { width: 9, height: 9, viewBox: "-4.5 -4.5 9 9", "aria-hidden": "true" };
    for (const x in a) s.setAttribute(x, a[x]); const c = document.createElementNS(SVG_NS, shape); c.setAttribute("class", cls); c.setAttribute("r", 4); s.appendChild(c); return s; };
  $("k-total").textContent = comma(T);
  $("k-causes").replaceChildren(...P.causes.filter(c => P.cause_counts[c]).map(c => h("span", null, icon("circle", `c-${c}`), `${c} ${comma(P.cause_counts[c])}`)));
  $("k-back").textContent = comma(M.back.n); $("k-esc").textContent = comma(M.escaped.n); $("k-leak").textContent = comma(leak ? leak.caught : 0);
  const CI = P.ci, ciName = w => w === "Evidence replay" ? "Evidence replay (the close's rehearsal)" : w, rehearsal = G.find(g => g.key === "rehearsal");
  $("ci").replaceChildren(h("span", { class: "h" }, "CI on every pull request"), ...CI.workflows.map(w => h("span", null, h("b", null, comma(w.failed)), ciName(w.name))),
    h("span", { class: "rest" }, CI.counted ? `Pull requests each workflow failed on, of ${comma(CI.merged)} merged; ${comma(CI.failed_any)} had at least one failed workflow. From Day ${CI.from_day} CI is a gate in the stream (found: CI in the Notes), with ${comma(CI.caught)} so far; before it the Notes credit it no defect, except through the close's rehearsal, which has ${rehearsal ? rehearsal.caught : 0} so far.`
      : `No workflow run is counted yet. From Day ${CI.from_day} CI is a gate in the stream (found: CI in the Notes); before it the Notes credit it no defect, except through the close's rehearsal.`));
  const at = P.counted_at ? ` · the gates' runs and dollars are counted up to ${String(P.counted_at).slice(0, 16).replace("T", " ")}` : "";
  $("stamp").textContent = `Drawn from the page's data at ${P.head || "?"}${P.last_pr ? ` (#${P.last_pr})` : ""}, generated ${P.generated}${at}`;

  // what the picture shows, and where the model bends
  const li = (list, b, t) => list.appendChild(h("li", null, h("b", null, b), t));
  const finds = $("finds"), bends = $("bends"); finds.replaceChildren(); bends.replaceChildren();
  li(finds, "Each layer, of what reached it.", " " + L.map((x, i) => x.leak > 0
    ? `${x.name}: the gates caught ${comma(x.gated)} of ${comma(x.reached)} (${x.gated_pct}%), and ${comma(x.leak)} more were only noticed in the work.`
    : i === last && x.caught === x.reached
    ? `${x.name}: the last ${comma(x.caught)}, all of them, because nothing uncaught is counted.` : `${x.name}: ${comma(x.caught)} of ${comma(x.reached)} (${x.pct}%).`).join(" "));
  if (leak) { const Lk = L[leak.layer], gated = G.filter(g => g.layer === leak.layer && g !== leak), by = leak.by || { track: 0, self: 0, other: 0 };
    const above = G.filter(g => g !== leak && g.caught > leak.caught);
    const rank = !above.length ? "more than any gate caught" : above.length <= 2 ? `more than any gate caught except ${andList(above.map(g => g.at))}` : `fewer than ${above.length} of the gates caught`;
    li(finds, `The leak is ${comma(leak.caught)}.`, ` Of the ${comma(Lk.caught)} that left the stream ${lower1(Lk.name)}, the ${PRF_WORD[gated.length] || gated.length} gates caught ${comma(Lk.caught - leak.caught)} and ${comma(leak.caught)} ${leak.caught === 1 ? "was" : "were"} only noticed in the work (tracks ${by.track}, the session itself ${by.self}${by.other ? `, other ${by.other}` : ""}). That is ${T ? Math.round(100 * leak.caught / T) : 0}% of all defects, ${rank}.`); }
  if (N && N.left != null) li(finds, `About ${comma(N.left)} were never found.`, ` An estimate, between ${comma(N.low)} and ${comma(N.high)}.`
    + " Each catch is read with the agent's count on its known cases that was in force when the catch's Day closed; one made before the agent was first counted is read with its first count."
    + N.agents.map(a => a.estimated
      ? ` The ${a.agent}'s gate caught ${comma(a.caught)}. ${a.counts.map(prfCount).join(" ")} So it missed about ${comma(a.missed)}; later checks found ${comma(a.later)} of them, which leaves about ${comma(a.left)}.`
      : ` The ${a.agent} is not in it: ${a.why}.`).join("")
    + ` A clean case is work with nothing wrong in it, where an agent should raise nothing. It leans high: the known faults are ones that got past an agent once, and each count is the worst of its runs. A spec fault both agents missed is counted under each. A gate with no known cases adds nothing to it, so what only such a gate could catch is not counted. Whose miss a defect was: the Notes say where a line has catchable: (every line from Day ${N.catchable_from}), ${N.exact} so far; a line without it is read by a rule: a spec defect found after the spec-change pull request is the spec-auditor's, and any other found past the track-reviewer from Day ${N.reviewer_from} is the track-reviewer's.`);
  else if (N) li(finds, "What nobody found is not estimated.", N.agents.filter(a => !a.estimated).map(a => ` The ${a.agent}: ${a.why}.`).join(""));
  const unpriced = G.filter(g => g.per == null && g !== leak).map(g => g.at);
  li(finds, "A catch costs", priced.length ? `, cheapest first, over the catches of the Days merged by the count: ${priced.map(g => `about ${money(g.per)} at ${g.at} (${money(g.cost)} over ${n(g.in_count, "catch", "catches")})`).join("; ")}.`
    + (P.late.length ? ` ${daySpan(P.late)} had a pull request merge after the count, so ${P.late.length === 1 ? "its" : "their"} catches share none of the dollars.` : "")
    + (unpriced.length ? ` The other gates have no cost on record (${andList(unpriced)}).` : "") : ": no gate has a cost on record yet.");
  const lastN = M.escaped.layers[last];
  li(finds, `${comma(M.escaped.n)} escaped a Day.`, M.escaped.n ? ` They were made on an earlier Day and found on a later one: ${perLayer(M.escaped).join(", ")}.`
    + (lastN < M.escaped.n ? ` Only ${lastN} of them sit${lastN === 1 ? "s" : ""} in the last layer, because a later Day found the rest while writing or closing its own work.` : " All of them sit in the last layer.") : " None was made on an earlier Day.");
  const backAt = G.filter(g => g.back).sort((a, b) => b.back - a.back).map(g => `${g.at} ${g.back}`);
  li(finds, `${comma(M.back.n)} came back.`, (M.back.n ? ` The same problem as an earlier defect, caught again: ${backAt.join(", ")}. ${M.both} of them ${M.both === 1 ? "is" : "are"} also escapes.` : " No defect names an earlier one as the same problem.")
    + ` They are not the ${comma(M.after_merge)} caught after the merge: the two sets share ${comma(M.shared)}.`);
  const R = P.reader;
  li(finds, "A second reader", R ? ` gave ${comma(R.differ)} of ${comma(R.tags)} tags differently.` + (R.stage ? ` For the tag that decides the tray, the gate that caught it, that is ${comma(R.stage[0])} of ${comma(R.stage[1])} defects (${R.stage[1] ? Math.round(100 * R.stage[0] / R.stage[1]) : 0}%).` : "")
    : " has read no Day's tags yet.");
  if (P.hooks) li(finds, "The hooks", ` refused ${n(P.hooks.refused, "call", "calls")}${P.hooks.guards.length ? ` (${P.hooks.guards.map(g => `${g.guard} ${g.refused}`).join(", ")})` : ""}${P.hooks.cost != null ? ` for ${money(P.hooks.cost)}` : ""}. No defect in the Notes is credited to them.`);
  [["Only what was found.", " A defect here is one somebody found and wrote in a Day's Notes. So the stream itself ends at zero; what nobody found is an estimate, written past the last layer. In a cell, what survives is exactly what is not seen."],
    ["The checks are not fixed machinery.", " A cell's three checks do not change. Here a gate is added or changed between Days: the close's rehearsal is counted only from Day 12, and before that its catches sit with the evidence replay."],
    [`${n(P.days.length, "Day", "Days")} in one stream.`, " Each Day passes the layers once; the picture pools them. A square dot in \"while writing\" passed all four layers of the Day that made it and is drawn where a later Day noticed it."],
    ["Later is drawn further right,", " not lower as on the pipe below. Inside a layer the order means nothing: the leak is drawn before the gates only to keep it apart."],
    ["The leak is not a membrane.", " \"Noticed in the work\" is where a defect goes when its line names no gate. A catch by a gate the Notes do not name is counted there too."],
    ["The cost of a catch", " divides a gate's dollars by its catches on the Days whose pull requests all merged by the count, as graph 7 does: the dollars end at the count, and a Day still merging would share them with catches not yet paid for. It ignores what the gate prevented, and a gate that catches nothing has no price at all."]].forEach(([b, t]) => li(bends, b, t));

  // what the pointer says
  const where = o => typeof o.made === "number" && o.made !== o.day ? `Made on Day ${o.made} and caught on Day ${o.day}` + (o.made < o.day ? `: it escaped for ${n(o.day - o.made, "Day", "Days")}.` : ".")
    : typeof o.made === "number" ? `Made and caught on Day ${o.day}.` : o.made === "none" ? "Made outside any Day: in the plan, a tool or a machine." : `Caught on Day ${o.day}; its line does not say which Day made it.`;
  const causes = g => P.causes.map((c, i) => g.causes[i] ? `${c} ${g.causes[i]}` : "").filter(Boolean).join(", ");
  const extra = g => g.by ? `By: tracks ${g.by.track}, the session itself ${g.by.self}, other ${g.by.other}.` : g.key === "rehearsal" && CI.counted ? `CI's Evidence replay check failed on ${n(CI.rehearsal, "pull request", "pull requests")}.` : "";
  const hookDoes = g => (HOOKS.gates.find(x => x.guard === g) || {}).does;
  const say = (kind, v) => {
    if (kind === "d") { const o = P.defects[+v], g = G.find(x => x.key === o.gate);
      return { t: `${o.id} · Day ${o.day} · ${o.cause}`, l: [`Caught by: ${g.at} (${layerWord(o.layer)}).`, where(o), o.back ? `Came back: the same problem as ${o.same_as}, back again.` : "", o.noticed ? `Noticed by: ${o.noticed}.` : ""] }; }
    if (kind === "g") { const g = G[+v];
      return { t: g.label + (g.sub ? ` · ${g.sub}` : ""), l: [`${n(g.caught, "defect", "defects")} caught` + (g.caught ? `: ${causes(g)}.` : "."),
        g.runs != null ? `${n(g.runs, "run", "runs")} · ${money(g.cost)}` + (g.per != null ? ` · about ${money(g.per)} a catch, over its ${n(g.in_count, "catch", "catches")} on the Days merged by the count.` : ".") : "Its runs and cost are not counted.", extra(g), g.does] }; }
    if (kind === "L") { const x = L[+v]; return { t: `${x.name} · ${x.bio}`, l: [x.leak > 0 ? `${x.reached} reached it. Its gates caught ${x.gated} (${x.gated_pct}%); ${x.leak} more were only noticed in the work, with no gate. ${x.went_on} went on.`
      : +v === last && x.caught === x.reached ? `${x.reached} reached it and all ${x.caught} were found here. That is not a catch rate: a defect is counted only once somebody found it.`
      : `${x.reached} reached it. ${x.caught} caught here (${x.pct}%). ${x.went_on} went on.`, x.what] }; }
    if (kind === "h") { const g = HK.guards.find(x => x.guard === v); return g ? { t: `${g.guard} · ${n(g.refused, "call", "calls")} refused`, l: [hookDoes(g.guard)] } : null; }
    if (kind === "mk" && v === "esc") return { t: `${n(M.escaped.n, "defect", "defects")} made on an earlier Day`, l: ["Counted as graph 7 counts it: the line's made: names a Day, and it is not the Day whose Notes record the defect. A line that says none (made in the plan, a tool or a machine) is not counted.",
      `Drawn square, in the tray of the gate that caught it on the later Day: ${perLayer(M.escaped).join(", ") || "none"}.`] };
    if (kind === "mk" && v === "back") return { t: `${n(M.back.n, "problem", "problems")} that came back`, l: ["Counted as graph 7 counts it: the defect's line names an earlier defect as the same problem.",
      `Drawn ringed, where it was caught again: ${perLayer(M.back).join(", ") || "none"}.`, `Came back is not after the merge: of the ${comma(M.after_merge)} caught after the merge, ${comma(M.shared)} came back.`] };
    return null;
  };
  // pointing at a ringed dot lights the defect it repeats; at a gate, its dots; at a mark, the dots that carry it
  let lit = [];
  const clear = () => { fig.classList.remove("foc"); lit.forEach(e => e.classList.remove("lit")); lit = []; };
  const light = list => { if (!list.length) return; list.forEach(e => { e.classList.add("lit"); lit.push(e); }); fig.classList.add("foc"); };
  const focusOn = b => { const kind = b.getAttribute("data-k"), v = b.getAttribute("data-v");
    if (kind === "d") { const o = P.defects[+v], j = o.same_as != null ? ix.get(o.same_as) : null; if (j != null && dotEls[j]) light([b, dotEls[j].b]); }
    else if (kind === "mk") light(dotEls.filter(x => x && (v === "esc" ? x.o.escaped : x.o.back)).map(x => x.b));
    else if (kind === "g") light(dotsOf[v] || []); };
  pointerBox(fig, tip, (key, b) => { clear(); const d = key && say(...key.split("|")); if (!d) return false; focusOn(b); return tipFill(tip, d); },
    b => `${b.getAttribute("data-k")}|${b.getAttribute("data-v")}`);
  // the arrow keys walk a gate's dots, a row at a time up and down; Escape goes back to the gate
  fig.addEventListener("keydown", e => { const b = e.target && e.target.closest ? e.target.closest(".b") : null; if (!b) return;
    const kind = b.getAttribute("data-k"), gi = kind === "g" ? b.getAttribute("data-v") : kind === "d" ? b.getAttribute("data-g") : null; if (gi == null) return;
    const dots = dotsOf[gi] || [], i = dots.indexOf(b), per = perOf[gi], grp = grpOf[gi];
    if (e.key === "Escape" && kind === "d") { grp.focus(); e.preventDefault(); return; }
    if (!dots.length) return;
    const to = { ArrowRight: i + 1, ArrowLeft: i < 0 ? null : i - 1, ArrowDown: i < 0 ? 0 : i + per, ArrowUp: i < 0 ? null : i - per, Home: 0, End: dots.length - 1 }[e.key];
    if (to == null) return;
    e.preventDefault();
    if (to < 0) grp.focus(); else dots[Math.min(to, dots.length - 1)].focus(); });
  // the page's Day buttons dim every other Day's dots
  onDay.push(day => dotEls.forEach(x => x && x.b.classList.toggle("mk-dim", day != null && x.o.day !== day)));
  return fig;
}

