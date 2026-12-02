/* Graph 9 as growth rings, as the mockup at #228 draws it: a ring for each Day, as wide as the lines its own pull
   requests changed, and below, a hatched ring for the work no Day owns, at the furthest Day begun when it merged. Counted in
   dashboard/build/pipeline/counts/spec_drift_views.py (rings): every ring's lines, share and pull requests; this turns lines into px with one
   scale for both strips, and words them. Colours are in css/growth-rings.css, under #rng. */
const RNG_NAME = { prod: "Production code", test: "Tests", spec: "Specs", context: "Agent context", tooling: "Tooling" };
// The layout, from the mockup's coordinates. A strip is 120 px tall (upper y 47, lower y 236); its rings start at x 7,
// 2 px apart. A ring's left edge is one quadratic, x = x0 + 20t(1 - t), its control 10 px right at mid-height; a band
// is the sub-curve of it from its start to its end share, and its right edge the same curve `w` px further. One px of
// width is the same number of lines in both strips: the larger of the upper strip's lines over 745 px and the lower
// strip's over 1182 px, less the gaps. A ring under 20 px is named under its strip, under a lead.
const RNG_GEO = { h: 120, gap: 2, x0: 7, up: 47, low: 236, upW: 745, lowW: 1182, label: 20 };
function rngDraw(R, get, onDay) {
  if (!R || R.empty) return null;
  const $ = id => get("rng-" + id), fig = $("fig"), tip = $("tip"), G = RNG_GEO;
  const el = (n, a, txt, parent) => { const e = document.createElementNS(SVG_NS, n); for (const k in a) if (a[k] != null) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; (parent || fig).appendChild(e); return e; };
  const f = v => String(Math.round(+v * 100) / 100);
  const n = (k, one, many) => `${comma(k)} ${k === 1 ? one : many}`;
  fig.replaceChildren();
  const pat = el("pattern", { id: "rng-hatch", width: 5, height: 5, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, null, el("defs", {}));
  el("rect", { class: "hatch", width: 2.1, height: 5 }, null, pat);
  const D = R.days, O = R.outside, up = sum(D, x => x.lines), low = sum(O, x => x.lines);
  const L = Math.max(up / Math.max(1, G.upW - G.gap * Math.max(0, D.length - 1)), low / Math.max(1, G.lowW - G.gap * Math.max(0, O.length - 1)), 1e-9);
  // a point of a ring's left edge at t, and the control point of its sub-curve from t0 to t1 (de Casteljau)
  const bx = (x0, t) => x0 + 20 * t * (1 - t), cx = (x0, t0, t1) => x0 + 10 * (t0 + t1 - 2 * t0 * t1);
  const ringName = r => r.day != null ? `Day ${r.day}` : `at Day ${r.at}`;
  const aria = r => `${r.day != null ? `Day ${r.day}` : `Outside any Day, at Day ${r.at}`}: ${n(r.lines, "line", "lines")} changed in ${n(r.prs, "pull request", "pull requests")}. `
    + r.k.filter(k => r.day != null || k[1]).map(k => `${lower(RNG_NAME[k[0]])} ${k[2]}`).join(", ");
  const groups = [];
  // a word's box, about 5.6 px a character, from 9 px above its baseline to 2 below, and whether two boxes touch
  const box = (x, y, len, end) => { const w = 5.6 * len, x0 = end ? x - w : x; return [x0, x0 + w, y - 9, y + 2]; };
  const hits = (p, q) => p[0] < q[1] + 2 && q[0] < p[1] + 2 && p[2] < q[3] && q[2] < p[3];
  // `taken`: the boxes of the words already under the strip (its pith and bark); each run's words are added to it
  const strip = (rings, y0, hatched, taken) => {
    let x = G.x0; const mid = y0 + G.h / 2, y1 = y0 + G.h, thin = [];
    rings.forEach(r => {
      const w = r.lines / L;
      if (w >= G.label) { el("text", { class: "t-day", x: f(x + w / 2), y: f(y0 - 19), "text-anchor": "middle" }, ringName(r));
        el("text", { class: "t-lines", x: f(x + w / 2), y: f(y0 - 7), "text-anchor": "middle" }, comma(r.lines)); }
      else thin.push({ r, x, w });
      const b = el("g", { class: hatched ? "b out" : "b", tabindex: 0, role: "img", "data-k": r.key, "aria-label": aria(r) });
      let t0 = 0, seams = [], pills = [];
      r.k.forEach(([k, lines, share, frac]) => { if (!lines) return; const t1 = Math.min(1, t0 + frac), ya = y0 + G.h * t0, yb = y0 + G.h * t1, c = cx(x, t0, t1), cy = y0 + G.h * (t0 + t1) / 2;
        el("path", { class: `k-${k}`, d: `M${f(bx(x, t0))} ${f(ya)} Q${f(c)} ${f(cy)} ${f(bx(x, t1))} ${f(yb)}L${f(bx(x, t1) + w)} ${f(yb)} Q${f(c + w)} ${f(cy)} ${f(bx(x, t0) + w)} ${f(ya)}Z` }, null, b);
        if (t1 < 0.9999) seams.push([bx(x, t1), yb]);
        // a band tall enough, in a ring wide enough, carries its share on a pill
        const pw = 5.89 * share.length + 7;
        if (yb - ya >= 16 && w >= pw + 4) pills.push([bx(x, (t0 + t1) / 2) + w / 2, (ya + yb) / 2, pw, share]);
        t0 = t1; });
      if (hatched) el("path", { class: "over", fill: "url(#rng-hatch)", d: `M${f(x)} ${y0} Q${f(x + 10)} ${mid} ${f(x)} ${y1}L${f(x + w)} ${y1} Q${f(x + w + 10)} ${mid} ${f(x + w)} ${y0}Z` }, null, b);
      seams.forEach(([sx, sy]) => el("path", { class: "seam", d: `M${f(sx)} ${f(sy)} H${f(sx + w)}` }, null, b));
      pills.forEach(([px, py, pw, s]) => { el("rect", { class: "pill", x: f(px - pw / 2), y: f(py - 6.5), width: f(pw), height: 13, rx: 3 }, null, b);
        el("text", { class: "t-share", x: f(px), y: f(py + 3.3), "text-anchor": "middle" }, s, b); });
      el("path", { class: "late", d: `M${f(x + w)} ${y0} Q${f(x + w + 10)} ${mid} ${f(x + w)} ${y1}` }, null, b);
      const hw = Math.max(5, w), hx = x + w / 2 - hw / 2;
      el("path", { class: "hit", d: `M${f(hx)} ${y0} Q${f(hx + 10)} ${mid} ${f(hx)} ${y1}L${f(hx + hw)} ${y1} Q${f(hx + hw + 10)} ${mid} ${f(hx + hw)} ${y0}Z` }, null, b);
      groups.push({ b, r });
      x += w + G.gap;
    });
    // the rings too thin for a label: one lead under each run of them, and their names and lines after it. Words that
    // would touch words already there go to the run's other side, or a line lower on a longer lead, until they touch none.
    const runs = []; thin.forEach(t => { const last = runs[runs.length - 1]; if (last && Math.abs(last[last.length - 1].x + last[last.length - 1].w + G.gap - t.x) < 0.01) last.push(t); else runs.push([t]); });
    runs.forEach(run => { const a = run[0].x + 0.5, z = Math.max(a, run[run.length - 1].x + run[run.length - 1].w - 0.5);
      const words = run.map(t => `${ringName(t.r)}: ${comma(t.r.lines)}`).join(" · "), right = a + 5.6 * words.length > 1100;
      let at = null;
      for (let k = 0; !at; k++) for (const end of right ? [true, false] : [false, true]) {
        const x = end ? z : Math.max(1, a - 0.5), y = y1 + 17 + 12 * k, b = box(x, y, words.length, end);
        if (!at && (k > 8 || (b[0] >= 0 && b[1] <= 1198 && !taken.some(t => hits(t, b))))) at = { x, y, end, b };
      }
      // a longer lead runs down to its words, and is not drawn where it would cross words already there
      const lx = at.end ? z : a, stop = at.y - 10;
      let more = "", from = y1 + 6;
      if (at.y > y1 + 17) {
        taken.filter(t => t[0] <= lx && lx <= t[1]).map(t => [t[2] - 1, t[3] + 1]).sort((p, q) => p[0] - q[0]).forEach(([c0, c1]) => {
          if (Math.min(c0, stop) - from > 0.5) more += ` M${f(lx)} ${f(from)} V${f(Math.min(c0, stop))}`;
          from = Math.max(from, c1); });
        if (stop - from > 0.5) more += ` M${f(lx)} ${f(from)} V${f(stop)}`;
      }
      taken.push(at.b);
      el("path", { class: "lead", d: `M${f(a)} ${y1 + 6} V${y1 + 3} H${f(z)} V${y1 + 6}` + more });
      el("text", { class: "t-lines", x: f(at.x), y: at.y, "text-anchor": at.end ? "end" : null }, words); });
    return x - G.gap;
  };
  const head1 = el("text", { class: "t-head", x: 7, y: 10 }, "Inside the Days ");
  el("tspan", { class: "t-note" }, `· each ring is a Day’s own pull requests · ${n(R.inside.lines, "line", "lines")} in ${n(R.inside.prs, "pull request", "pull requests")}`, head1);
  // the pith's and the bark's words are placed first, so the thin rings' words keep clear of them
  const bark = G.x0 + sum(D, r => r.lines / L) + G.gap * Math.max(0, D.length - 1) + 2.5, endY = G.up + G.h + 12;
  const pith = D.length ? `pith · Day ${D[0].day}, ${D[0].first}` : "", barkW = D.length ? `bark · Day ${D[D.length - 1].day}, ${D[D.length - 1].last}` : "";
  const upTaken = D.length ? [box(1, endY, pith.length, false), box(bark + 3.5, endY, barkW.length, true)] : [];
  strip(D, G.up, false, upTaken);
  if (D.length) {
    el("circle", { class: "pith", cx: 3, cy: G.up + G.h / 2, r: 2.6 });
    el("path", { class: "bark", d: `M${f(bark)} ${G.up} Q${f(bark + 10)} ${G.up + G.h / 2} ${f(bark)} ${G.up + G.h}` });
    el("text", { class: "t-end", x: 1, y: endY }, pith);
    el("text", { class: "t-end", x: f(bark + 3.5), y: endY, "text-anchor": "end" }, barkW);
  }
  // the lower strip moves down as far as the upper strip's words reach, 4 px clear of its heading's top
  const LOW = G.low + Math.max(0, Math.max(0, ...upTaken.map(b => b[3])) + 4 - (G.low - 46));
  const head2 = el("text", { class: "t-head", x: 7, y: LOW - 37 }, "Outside any Day ");
  el("tspan", { class: "t-note" }, O.length ? `· each ring is the work merged at that Day, while it was open or after it closed · ${n(R.out.lines, "line", "lines")} in ${n(R.out.prs, "pull request", "pull requests")}` : "· no pull request on no Day’s branch has merged yet", head2);
  const lowTaken = O.length ? [box(1195, LOW + G.h + 17, "bark · today".length, true)] : [];
  const lowEnd = strip(O, LOW, true, lowTaken);
  if (O.length) { el("path", { class: "bark", d: `M${f(lowEnd + 2.5)} ${LOW} Q${f(lowEnd + 12.5)} ${LOW + G.h / 2} ${f(lowEnd + 2.5)} ${LOW + G.h}` });
    el("text", { class: "t-end", x: 1195, y: LOW + G.h + 17, "text-anchor": "end" }, "bark · today"); }

  // the two columns at the top right: the whole project by kind, inside the Days and outside; the narrower is 24 px
  const sides = [[R.inside, `The ${n(R.inside.n_days, "Day", "Days")}`, "all", false], ...(R.out.lines ? [[R.out, "Outside any Day", "out", true]] : [])];
  const x1 = Math.max(bark, 300) + 41.5, x2 = (x1 + 1196) / 2 - 4.4, narrow = Math.min(...sides.map(s => s[0].lines)) || 1;
  const ht = el("text", { class: "t-head", x: f(x1), y: 10 }, "The whole project ");
  el("tspan", { class: "t-note" }, `· ${n(R.drawn, "line", "lines")}, by what the file is`, ht);
  sides.forEach(([S, name, key, hatched], i) => {
    const x = i ? x2 : x1, w = 24 * S.lines / narrow, right = x + w;
    el("text", { class: "t-day", x: f(x), y: 28 }, name); el("text", { class: "t-lines", x: f(x), y: 40 }, `${comma(S.lines)} · ${S.share}`);
    const b = el("g", { class: hatched ? "b out" : "b", tabindex: 0, role: "img", "data-k": key, "aria-label": `${name}: ${n(S.lines, "line", "lines")} changed. ` + S.k.map(k => `${lower(RNG_NAME[k[0]])} ${k[2]}`).join(", ") });
    let y = G.up; const marks = [];
    S.k.forEach(([k, lines, share, frac]) => { if (!lines) return; const hgt = G.h * frac;
      el("rect", { class: `k-${k}`, x: f(x), y: f(y), width: f(w), height: f(Math.max(0.4, hgt)) }, null, b);
      marks.push({ k, lines, share, mid: y + hgt / 2 }); y += hgt; });
    if (hatched) el("rect", { class: "over", fill: "url(#rng-hatch)", x: f(x), y: G.up, width: f(w), height: G.h }, null, b);
    el("rect", { class: "hit", x: f(x), y: G.up, width: f((i || sides.length === 1 ? 1196 : x2 - 6) - x), height: G.h }, null, b);
    groups.push({ b, r: S });
    // the leads: each kind's label at its band's middle, pushed apart to 12.5 px, between y 52 and 163
    marks.forEach((m, j) => { m.y = Math.max(m.mid, j ? marks[j - 1].y + 12.5 : 52); });
    for (let j = marks.length - 1; j >= 0; j--) marks[j].y = Math.min(marks[j].y, j < marks.length - 1 ? marks[j + 1].y - 12.5 : 163);
    marks.forEach(m => { el("path", { class: "lead", d: `M${f(right + 1)} ${f(m.mid)} L${f(right + 6)} ${f(m.y)} H${f(right + 10)}` });
      const t = el("text", { class: "t-kind", x: f(right + 12), y: f(m.y + 3.5) }, `${RNG_NAME[m.k]} `);
      el("tspan", { class: "t-lines" }, `${comma(m.lines)} · ${m.share}`, t); });
  });
  fig.setAttribute("viewBox", `0 0 1198 ${Math.round(Math.max(379 + LOW - G.low, ...lowTaken.map(b => b[3] + 4)))}`);
  fig.setAttribute("aria-label", `Two strips of rings on one scale. Above, one ring for each Day${D.length ? ` from ${D[0].day} to ${D[D.length - 1].day}` : ""}, as wide as the lines its own pull requests changed, ${comma(R.inside.lines)} in all. Below, ${n(O.length, "ring", "rings")} of work outside any Day, ${n(R.out.lines, "line", "lines")}. Each ring is cut into bands by kind of file. Beside them, the whole project by kind`);

  // the line of figures, the scale, the stamp
  const fig4 = (num, what, sub) => h("div", null, h("div", { class: "num" }, num), h("div", { class: "what" }, what), h("div", { class: "sub" }, sub));
  const day = i => D[i], ow = i => O[i];
  $("figs").replaceChildren(
    fig4(comma(R.drawn), `lines changed in ${n(R.prs, "merged pull request", "merged pull requests")}`, `${comma(R.inside.lines)} inside the ${n(R.inside.n_days, "Day", "Days")}, ${comma(R.out.lines)} outside any Day`),
    fig4(R.prod_share, "of them are production code", `${n(R.prod_lines, "line", "lines")}. Inside the Days alone: ${R.inside.k[0][2]}`),
    R.ratio != null ? fig4(R.ratio.toFixed(1), "lines of tests for each line of production code", `inside the Days.${R.ratio_low && R.ratio_high ? ` From ${R.ratio_low[0].toFixed(1)} on Day ${R.ratio_low[1]} to ${R.ratio_high[0].toFixed(1)} on Day ${R.ratio_high[1]}` : ""}`)
      : fig4("–", "lines of tests for each line of production code", "no production code inside the Days yet"),
    R.heavy != null ? fig4(`Day ${day(R.heavy).day}`, `is the heaviest: ${n(day(R.heavy).lines, "line", "lines")}`, `the lightest is Day ${day(R.light).day}, ${comma(day(R.light).lines)}.`
      + (R.wide_out != null ? ` The widest ring outside a Day: at Day ${ow(R.wide_out).at}, ${comma(ow(R.wide_out).lines)}` : "")) : null);
  $("scale").textContent = comma(L);
  $("stamp").textContent = `Drawn from the page’s data at ${R.head || "?"}${R.last_pr ? ` (#${R.last_pr})` : ""}, generated ${R.generated} · ${n(R.merges, "merge", "merges")}${D.length ? ` · ${daySpan(D.map(x => x.day))}` : ""}`
    + (R.before.lines ? ` · ${n(R.before.lines, "line", "lines")} before Day 1, in no ring` : "") + (R.unplaced.lines ? ` · ${n(R.unplaced.lines, "line", "lines")} on neither strip` : "");

  // what the picture shows, and where the model bends
  const li = (list, b, t) => list.appendChild(h("li", null, h("b", null, b), t));
  const finds = $("finds"), bends = $("bends"); finds.replaceChildren(); bends.replaceChildren();
  const I = R.inside, X = R.out, pctOf = (a, b) => b ? Math.round(100 * a / b) : 0;
  li(finds, X.lines > I.lines ? "Most of the wood is outside the Days." : "Most of the wood is inside the Days.", ` ${comma(X.lines)} of the ${comma(R.drawn)} lines (${pctOf(X.lines, R.drawn)}%) merged in ${n(X.prs, "pull request", "pull requests")} outside any Day. The ${n(I.n_days, "Day", "Days")}’ own ${n(I.prs, "pull request", "pull requests")} changed ${comma(I.lines)}.`);
  const isAre = k => k === "test" || k === "spec" ? "are" : "is";
  if (X.lines) { const top = [...X.k].sort((a, b) => b[1] - a[1]).slice(0, 2).filter(k => k[1]), inK = k => I.k.find(x => x[0] === k);
    li(finds, "That work is another tissue.", ` Outside the Days, ${top.map((k, i) => `${k[2]}${i ? "" : " of the lines"} are ${lower(RNG_NAME[k[0]])}`).join(" and ")}. Inside them, ${top.map(k => `${lower(RNG_NAME[k[0]])} ${isAre(k[0])} ${inK(k[0])[2]}`).join(" and ")}.`);
    if (O.length > 2 && 2 * R.top_out.lines > X.lines) li(finds, "Two rings hold most of it.", ` The work at ${andList(R.top_out.at.map(a => `Day ${a}`))} is ${comma(R.top_out.lines)} of the ${comma(X.lines)} lines outside any Day (${R.top_out.share}).`); }
  li(finds, "Production code grows inside the Days.", ` ${comma(I.w.prod)} of its ${comma(R.prod_lines)} lines are in a Day’s own pull requests.${X.w.prod ? ` Only ${comma(X.w.prod)} ${X.w.prod === 1 ? "is" : "are"} outside.` : ""}`);
  const [tk, tc] = R.tallest.length ? R.tallest[0] : ["test", 0];
  if (D.length) li(finds, `${RNG_NAME[tk]} ${isAre(tk)} the tallest band in ${tc === D.length ? "all" : `${tc} of the`} ${n(D.length, "Day’s ring", "Days’ rings")}.`, `${R.spec_over_test.length ? ` Counted with specs and agent context as one kind, that kind is larger than tests on ${daySpan(R.spec_over_test)}.` : ""} Over the Days: tests ${comma(I.w.test)}, specs and agent context ${comma(I.w.spec + I.w.context)} (${comma(I.w.spec)} and ${comma(I.w.context)}), production code ${comma(I.w.prod)}, tooling ${comma(I.w.tooling)}.`);
  if (R.spread != null) li(finds, X.lines ? "The Days’ rings differ less than the others." : "How much the Days’ rings differ.", ` The widest Day is ${R.spread} times the narrowest (Day ${day(R.heavy).day} against Day ${day(R.light).day}).`
    + (O.length ? ` Outside the Days the widest ring is ${n(ow(R.wide_out).lines, "line", "lines")} and the narrowest ${comma(ow(R.thin_out).lines)}.` : ""));
  const seasons = R.seasons.map(([k, c]) => `${n(c, "Day", "Days")} took ${n(k, "calendar date", "calendar dates")}`);
  [["A tree grows one tissue.", " A ring of wood is the same material all through. A Day’s ring is five kinds of file, and the bands are the point of the picture."],
    ["A deleted line is growth here.", " A ring’s width is lines added plus lines deleted, so removing code widens a ring."],
    ["A Day is not a season.", ` A tree’s ring is one year. A Day is a step of the plan${seasons.length ? `: ${andList(seasons)}` : ""}. Ring width says how much changed, not how fast.`],
    ["Old rings do not stay whole.", " Wood laid down stays where it is. A merged Day cannot be changed, but a later Day rewrites the same files, so a ring is what changed then, not what stands today."],
    ["A tree has no work between its rings.", ` Here the lower strip is ${low > up ? "wider" : "narrower"} than the upper one. It is not a second tree: its rings sit between the Days’ rings in time, and are drawn apart so the Days stay readable.`],
    ["Some lines are not counted.", " Files a tool writes and binary files are left out. Breaks on purpose never merge, so checking did more than its lines show."]].forEach(([b, t]) => li(bends, b, t));

  // the exact numbers
  const td = v => h("td", { class: "r" }, v);
  const outAt = d => O.find(o => o.at === d);
  $("table").replaceChildren(h("tr", null, ["Day", ...Object.values(RNG_NAME), "All", "Pull requests merged", "Test lines for each production line", "Outside any Day: lines", "Outside any Day: pull requests"].map(x => h("th", null, x))),
    // spread: replaceChildren() does not flatten an array, it writes it as text
    ...D.map(r => h("tr", null, h("td", null, `Day ${r.day}`), r.k.map(k => td(comma(k[1]))), td(comma(r.lines)), td(r.prs), td(r.ratio == null ? "–" : r.ratio.toFixed(1)),
      td(comma(outAt(r.day) ? outAt(r.day).lines : 0)), td(outAt(r.day) ? outAt(r.day).prs : 0))),
    h("tr", null, h("td", null, h("b", null, "All")), I.k.map(k => td(h("b", null, comma(k[1])))), td(h("b", null, comma(I.lines))), td(h("b", null, String(I.prs))),
      td(h("b", null, I.ratio == null ? "–" : I.ratio.toFixed(1))), td(h("b", null, comma(X.lines))), td(h("b", null, String(X.prs)))),
    h("tr", null, h("td", null, "Outside any Day"), X.k.map(k => td(comma(k[1]))), td(comma(X.lines)), td(X.prs), td("·"), td(""), td("")));

  // what the pointer says: the ring's lines by kind, its pull requests and its test lines for each production line
  const byKey = new Map(groups.map(g => [g.b.getAttribute("data-k"), g.r]));
  const fill = key => { const r = byKey.get(key); if (!r) return false;
    const name = key === "all" ? `The ${n(I.n_days, "Day", "Days")}` : key === "out" ? "Outside any Day" : r.day != null ? `Day ${r.day}` : `Outside any Day, at Day ${r.at}`;
    tip.replaceChildren(h("div", { class: "t" }, `${name} · ${n(r.lines, "line", "lines")} changed`), r.title ? h("div", { class: "q" }, r.title) : null,
      h("div", { class: "kt" }, r.k.map(k => [h("i", { class: `rng-sw k-${k[0]}` }), h("span", null, RNG_NAME[k[0]]), h("span", { class: "n" }, comma(k[1])), h("span", { class: "p" }, k[2])])),
      h("div", { class: "l" }, `${n(r.prs, "pull request", "pull requests")}${r.pr_kinds.length ? ` (${r.pr_kinds.map(([k, c]) => `${c} ${k}`).join(", ")})` : ""}${r.pr_list.length && r.pr_list.length <= 30 ? `: ${r.pr_list.map(p => `#${p}`).join(", ")}` : ""}.`),
      r.ratio != null ? h("div", { class: "l" }, `${r.ratio.toFixed(1)} test lines for each line of production code.`) : null);
    tip.hidden = false; return true; };
  pointerBox(fig, tip, key => key ? fill(key) : false, b => b.getAttribute("data-k"));
  // the page's Day buttons dim every ring not of that Day, or not placed at it
  onDay.push(d => groups.forEach(g => g.b.classList.toggle("mk-dim", d != null && g.r.key !== "all" && g.r.key !== "out" && (g.r.day != null ? g.r.day : g.r.at) !== d)));
  return fig;
}

