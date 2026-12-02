/* "Where we are" as one turn of a cell's cycle, in the old panel's place: a segment per Day plan.md numbers, read
   clockwise from the top, each phase's arc outside its Days, a gate at each stop and a hand where the work stands.
   Layout only, as the mockup at #228 drew it: every count it prints is in DATA.where_ring, counted by
   dashboard/build/pipeline/counts/spec_drift_views.py (where_ring). `get` finds an element by its id; `onDay` is the page's Day buttons and
   `press(day)` presses one. Colours are in css/where-ring.css, under #whr. */
const RING_WORD = { done: "done", open: "closed, boxes open", active: "in progress", ready: "spec written", next: "next, no spec yet",
  planned: "provisional: plan.md names it, no spec yet", cut: "cut" };
function ringDraw(W, get, onDay, press) {
  const NS = "http://www.w3.org/2000/svg", $ = id => get("whr-" + id), fig = $("fig"), tip = $("tip");
  const el = (n, a, txt, parent) => { const e = document.createElementNS(NS, n); for (const k in a) if (a[k] != null) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; (parent || fig).appendChild(e); return e; };
  const h = (tag, cls, txt, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; if (parent) parent.appendChild(e); return e; };
  const n = (k, one, many) => `${k} ${k === 1 ? one : many}`;
  const span = ds => !ds.length ? "" : ds.length === 1 ? `Day ${ds[0]}` : `Days ${ds[0]} to ${ds[ds.length - 1]}`;
  const runs = ds => { const out = []; ds.forEach(d => { const r = out[out.length - 1]; if (r && d === r[1] + 1) r[1] = d; else out.push([d, d]); });
    return andList(out.map(([a, b]) => a === b ? String(a) : `${a} to ${b}`)); };
  const wrap = (s, w) => String(s).split(" ").reduce((ls, word) => { const l = ls[ls.length - 1]; if (l && (l + " " + word).length <= w) ls[ls.length - 1] = l + " " + word; else ls.push(word); return ls; }, []);
  const CX = 280, CY = 168, RO = 138, RI = 100, RP = 146, RL = 119, PAD = 3.6, GAP = 1.2, TRIM = 1.6, VW = 572, VH = 326;
  const S = W.slots, N = Math.max(1, S.length), PITCH = (360 - 2 * PAD + GAP) / N, f = v => v.toFixed(1);
  const pt = (a, r) => [CX + r * Math.sin(a * Math.PI / 180), CY - r * Math.cos(a * Math.PI / 180)];
  const P = (a, r) => pt(a, r).map(f).join(" ");
  const arc = (a0, a1, r) => `M${P(a0, r)} A${r.toFixed(1)} ${r.toFixed(1)} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${P(a1, r)}`;
  const band = (a0, a1) => `${arc(a0, a1, RO)} L${P(a1, RI)} A${RI.toFixed(1)} ${RI.toFixed(1)} 0 ${a1 - a0 > 180 ? 1 : 0} 0 ${P(a0, RI)} Z`;
  const start = i => PAD + PITCH * i, end = i => start(i) + PITCH - GAP, mid = i => start(i) + (PITCH - GAP) / 2;
  const phaseOf = p => W.phases.find(x => x.phase === p) || { name: "", days: [] };
  const phaseName = p => p == null ? "Before the plan's list" : `${p}. ${phaseOf(p).name}`;
  const closed = s => s.state === "done" || s.state === "open";
  const D = {};

  // the words each mark says when pointed at: the pointer box and the mark's label alike
  W.phases.forEach(p => {
    D[p.k] = { t: `Phase ${phaseName(p.phase)}`, l: [p.days.length ? `${span(p.days)}: ${p.closed} of ${p.total} closed`
      : `No Day of it is numbered yet: the plan says only that it starts at Day ${p.from_day}.`,
    p.stop != null ? `The plan stops for the maintainer after Day ${p.stop}: ${p.lifted ? "passed, lifted by a course correction" : "ahead"}.`
      : p.days.length ? "No stop after it: the next phase follows without waiting." : null] };
  });
  S.forEach(s => {
    if (s.state === "stub") { D[s.k] = { t: `From Day ${s.from_day} · not numbered yet`, l: [`Phase ${phaseName(s.phase)}`,
      `The plan names this phase and says it starts at Day ${s.from_day}. It numbers none of its Days yet, so the ring cannot say how long it is.`] }; return; }
    const spec = s.total || s.prs.n;
    D[s.k] = { t: `Day ${s.day} · ${RING_WORD[s.state]}`, q: s.title || s.name, l: [`Phase ${phaseName(s.phase)}`,
      ...(spec ? [`${n(s.total, "promise", "promises")}, ${s.ticked} ticked`, `${n(s.prs.n, "pull request", "pull requests")}: ${s.prs.code} code, ${s.prs.spec} spec, ${s.prs.close} close`,
        s.state === "active" && s.tracks ? `${s.merged} of ${s.tracks} tracks merged` : null,
        s.score != null ? `Score ${s.score} of 100; its lowest part: ${s.low}` : null] : ["No spec yet: no promises, no pull requests, no score"]),
      s.end ? "Ends a phase" : null,
      s.stop ? `A stop follows it: ${s.stop === "passed" ? "passed, lifted by a course correction" : "the work halts here until the maintainer lifts it"}` : null] };
  });
  const toGo = g => S.slice(0, g.slot + 1).filter(s => s.day != null && !closed(s) && s.state !== "cut").map(s => s.day);
  W.gates.forEach(g => {
    D[g.k] = { t: `Stop after Day ${g.day} · ${g.passed ? "passed" : "ahead"}`, l: ["The plan stops here for the maintainer. No phase starts after it until the maintainer says go on.",
      g.passed ? "The maintainer said go on: the stop was lifted by a course correction." : `${n(toGo(g).length, "Day", "Days")} to go before it: ${span(toGo(g))}.`] };
  });
  const [was, next] = W.now.between || [null, null], last = W.last;
  const nowWhere = W.now.day != null ? `The work stands in Day ${W.now.day}, in progress.` : was == null ? `The work stands before Day ${next}.`
    : next == null ? `The work stands after Day ${was}, the last Day the plan numbers.` : `The work stands between Day ${was} and Day ${next}.`;
  const openSay = W.open_prs.length ? `${n(W.open_prs.length, "pull request is", "pull requests are")} open.` : "No pull request is open.";
  D.now = { t: `Now · ${W.now.day != null ? `Day ${W.now.day} in progress` : "between Days"}`, l: [nowWhere, `Next step: ${W.next_step}`,
    last ? `Last merge: #${last.pr}${last.sha ? ` at ${last.sha}` : ""}. ${openSay}` : openSay] };
  const said = k => [D[k].t, D[k].q, ...D[k].l].filter(Boolean).join(". ");

  // the figure
  fig.replaceChildren();
  const where = W.now.day != null ? `Day ${W.now.day} is in progress` : `between ${was == null ? "the start" : `Day ${was}`} and ${next == null ? "the end" : `Day ${next}`}`;
  fig.setAttribute("viewBox", `0 0 ${VW} ${VH}`);
  fig.setAttribute("aria-label", `The plan as a ring read clockwise from the top: ${n(W.numbered, "Day", "Days")} in ${n(W.phases.length, "phase", "phases")}, ${W.closed} closed. Now: ${where}. Next step: ${W.next_step}`);
  el("path", { class: "start", d: `M${CX - 4}.0 ${CY - 125}.0 l0 12 l8 -6 z` });
  el("text", { class: "t-sub", x: CX, y: 13, "text-anchor": "middle" }, "start");
  const groups = [], labels = [];
  const group = (k, extra) => { const g = el("g", Object.assign({ class: "b", tabindex: 0, role: "img", "aria-label": said(k), "data-k": k }, extra || {})); groups.push(g); return g; };
  // the phases: an arc outside their Days, and their name beside it
  W.phases.forEach(p => {
    const at = S.map((s, i) => s.phase === p.phase ? i : -1).filter(i => i >= 0);
    if (!at.length) return;
    const a0 = start(at[0]) + 0.8, a1 = end(at[at.length - 1]) - 0.8, d = arc(a0, a1, RP), m = (a0 + a1) / 2, g = group(p.k);
    el("path", { class: `parc${p.days.length ? "" : " later"}`, d }, null, g);
    el("path", { d, fill: "none", stroke: "transparent", "stroke-width": 14 }, null, g);
    const sub = p.days.length ? span(p.days) : `from Day ${p.from_day}`;
    if (m < 50 || m > 310) labels.push({ top: true, x: m < 180 ? CX + 34 : CX - 34, anchor: m < 180 ? "start" : "end", name: phaseName(p.phase), sub });
    else { const right = m < 180, x = right ? CX + RP + 4.7 : CX - RP - 15.9, lines = wrap(phaseName(p.phase), Math.floor((right ? VW - x - 4 : x - 4) / 6.2));
      labels.push({ x, anchor: right ? "start" : "end", lines: [...lines, sub], y: CY - 170 * Math.cos(m * Math.PI / 180) - 7 * lines.length }); }
  });
  // the Days: one segment each, its number, and its score under it
  S.forEach((s, i) => {
    const first = !i || S[i - 1].phase !== s.phase, lastOf = i === S.length - 1 || S[i + 1].phase !== s.phase;
    const a0 = start(i) + (first ? TRIM : 0), a1 = end(i) - (lastOf ? TRIM : 0), g = group(s.k);
    el("path", { class: `seg s-${s.state}`, d: band(a0, a1) }, null, g);
    if (s.state === "active" && s.tracks) el("path", { class: "prog", d: arc(a0, a0 + (a1 - a0) * Math.max(0.04, s.merged / s.tracks), RO - 3) }, null, g);
    const [x, y] = pt(mid(i), RL), ny = y + 4.5 - (s.score != null ? 5 : 0);
    el("text", { class: `t-n${s.state === "planned" || s.state === "stub" ? " quiet" : ""}${s.state === "cut" ? " struck" : ""}`, x: f(x), y: f(ny) },
      s.day != null ? String(s.day) : `${s.from_day}+`, g);
    if (s.score != null) el("text", { class: "t-sc", x: f(x), y: f(ny + 12) }, String(s.score), g);
    if (s.state === "open") el("rect", { class: "box", x: f(x + 8.5), y: f(ny - 12.5), width: 7, height: 7, rx: 1 }, null, g);
    if (s.day != null) {
      g.addEventListener("click", () => press(s.day));
      g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); press(s.day); } });
    }
  });
  // the stops: a gate across the ring after their Day, open once the maintainer lifted it
  const gateAt = slot => start(slot + 1) - GAP / 2;
  W.gates.forEach(gt => {
    const a = gateAt(gt.slot), g = group(gt.k, { transform: `rotate(${a.toFixed(2)} ${CX} ${CY})` });
    el("rect", { class: "hit", x: f(CX - 8), y: "12.0", width: 16, height: "68.0", rx: 4 }, null, g);
    if (gt.passed) { el("rect", { class: "gate passed", x: f(CX - 3), y: "15.0", width: 6, height: 13, rx: 3 }, null, g); el("rect", { class: "gate passed", x: f(CX - 3), y: "70.0", width: 6, height: 11, rx: 3 }, null, g); }
    else el("rect", { class: "gate ahead", x: f(CX - 3), y: "15.0", width: 6, height: "62.0", rx: 3 }, null, g);
    const [px, py] = pt(a, 155), left = a > 180, below = py > CY, x = left ? px - 58 : px + 58, y = below ? py - 22 : py + 19;
    labels.push({ x, anchor: left ? "end" : "start", gate: true, lines: [gt.passed ? `stop after Day ${gt.day}, passed:` : `stop after Day ${gt.day}:`,
      gt.passed ? "the maintainer said go on" : "the maintainer says go on"], y, lead: [px, py] });
  });
  // where the work stands: in the middle of the Day in progress, or before the first Day not finished
  const na = W.now.day != null ? mid(W.now.slot) : gateAt(W.now.slot), ng = group("now", { transform: `rotate(${na.toFixed(2)} ${CX} ${CY})` });
  el("rect", { class: "hit", x: CX - 9, y: "2.0", width: 18, height: "72.0", rx: 4 }, null, ng);
  el("path", { class: "hand", d: `M${CX} 17.0 V70.0` }, null, ng);
  el("path", { class: "pin", d: `M${CX - 6.5} 5.0 h13 l-6.5 11 z` }, null, ng);
  { const [px, py] = pt(na, 172), left = na > 180;
    labels.push({ x: left ? px - 9 : px + 9, anchor: left ? "end" : "start", now: true, lines: ["now", W.now.day != null ? `in Day ${W.now.day}` : "between Days"], y: py }); }
  // the labels at the sides, each as near its own place as it fits: outside the ring (out to the outer edge of the
  // phase arcs), inside the picture, and clear of every label placed before it. Its box is worked out from its
  // length, 6.3 px a letter, a little over the average; a label pushed along keeps sliding away from the ring.
  const DISC = RP + 4, box = (l, x, y, w) => ({ x0: l.anchor === "start" ? x : x - w, x1: l.anchor === "start" ? x + w : x, y0: y - 10, y1: y + 14 * (l.lines.length - 1) + 4 });
  const hits = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
  const taken = labels.filter(l => l.top).map(l => { const w = (l.name.length + l.sub.length + 3) * 6.3;
    return { x0: l.anchor === "start" ? l.x : l.x - w, x1: l.anchor === "start" ? l.x + w : l.x, y0: 3, y1: 17 }; });
  const fit = (l, w, y) => {
    let x = l.anchor === "start" ? Math.min(l.x, VW - w - 2) : Math.max(l.x, w + 2);
    const b = box(l, x, y, w), dy = Math.max(b.y0 - CY, 0, CY - b.y1);
    if (dy < DISC) { const half = Math.sqrt(DISC * DISC - dy * dy); x = l.anchor === "start" ? Math.max(x, CX + half + 1) : Math.min(x, CX - half - 1); }
    if (l.anchor === "start" ? x + w > VW - 2 : x - w < 2) return null;
    const at = box(l, x, y, w);
    return taken.some(o => hits(o, at)) ? null : { x, at };
  };
  labels.filter(l => !l.top).sort((a, b) => a.y - b.y).forEach(l => {
    const w = Math.max(...l.lines.map(s => s.length)) * 6.3, lo = 13, hi = VH - 14 * l.lines.length + 10, want = Math.max(lo, Math.min(hi, l.y));
    let got = null;
    for (let k = 0; !got && k <= 2 * VH; k++) {  // nearest first: its own place, then 2 px lower, 2 px higher, and on
      const y = want + (k % 2 ? 1 : -1) * 2 * Math.ceil(k / 2);
      if (y >= lo && y <= hi) { const p = fit(l, w, y); if (p) got = { x: p.x, y, at: p.at }; }
    }
    if (!got) got = { x: l.anchor === "start" ? Math.min(l.x, VW - w - 2) : Math.max(l.x, w + 2), y: want };  // no room anywhere: where it wanted
    l.x = got.x; l.y = got.y; if (got.at) taken.push(got.at);
  });
  labels.forEach(l => {
    if (l.top) { const t = el("text", { class: "t-ph", x: l.x, y: 13, "text-anchor": l.anchor }, l.name); el("tspan", { class: "t-sub" }, ` · ${l.sub}`, t); return; }
    l.lines.forEach((line, j) => el("text", { class: j === l.lines.length - 1 ? "t-sub" : l.now ? "t-now" : l.gate ? "t-gate" : "t-ph", x: f(l.x), y: f(l.y + 14 * j), "text-anchor": l.anchor }, line));
    // a stop's lead runs from the end of its label nearest the gate, wherever the label had to go
    if (l.lead) { const [px, py] = l.lead, sy = Math.max(l.y - 8, Math.min(l.y + 14 * (l.lines.length - 1) + 2, py));
      el("path", { class: "lead", d: `M${f(l.x + (l.anchor === "start" ? -4 : 4))} ${f(sy)} L${f(px)} ${f(py)}` }); }
  });
  // the middle: the next step in the page's own words, and how far the next stop is
  const steps = wrap(W.next_step, 23), shown = steps.slice(0, 4);
  if (steps.length > 4) shown[3] = shown[3].replace(/.?$/, "…");
  let y = 109 + 8 * (3 - shown.length);
  el("text", { class: "t-kick", x: CX, y: f(y) }, W.now.day != null ? "IN PROGRESS" : "NEXT STEP");
  shown.forEach((s, j) => el("text", { class: "t-step", x: CX, y: f(y + 19 + 16 * j) }, s));
  y += 19 + 16 * (shown.length - 1) + 14;
  el("path", { class: "rule", d: `M${CX - 52} ${f(y)} H${CX + 52}` });
  const big = W.stop != null ? [n(W.left.length, "Day", "Days"), "left to the next stop,", `after Day ${W.stop}`] : [`${W.closed} of ${W.numbered}`, "Days closed", ""];
  el("text", { class: "t-big", x: CX, y: f(y + 32) }, big[0]);
  el("text", { class: "t-mid", x: CX, y: f(y + 49) }, big[1]);
  if (big[2]) el("text", { class: "t-mid", x: CX, y: f(y + 63) }, big[2]);

  // the figures beside it, and the next step among them
  const fig3 = (num, of, what, sub) => { const d = h("div"); const v = h("div", "num", String(num), d); if (of != null) h("small", "", ` of ${of}`, v); h("div", "what", what, d); h("span", "sub", sub, d); return d; };
  const nx = h("div", "next"); h("p", "kick", `Next step · ${W.now.day != null ? `Day ${W.now.day} in progress` : "between Days"}`, nx); h("p", "step", W.next_step, nx);
  $("figs").replaceChildren(fig3(W.closed, W.numbered, "Days closed", "of the Days the plan numbers"),
    W.stop != null ? fig3(W.left.length, null, `${W.left.length === 1 ? "Day" : "Days"} left to the next stop`, `the plan stops after Day ${W.stop}`)
      : fig3(W.left.length, null, `${W.left.length === 1 ? "Day" : "Days"} not finished`, "the plan names no stop ahead"),
    fig3(W.built, W.written, "promises built", "of the promises written so far"), nx);
  $("key-sc").textContent = W.score != null ? String(W.score) : "";
  const facts = $("facts"), fact = (dt, wide) => { const d = h("div", wide ? "wide" : ""); h("dt", "", dt, d); facts.appendChild(d); return h("dd", "", null, d); };
  facts.replaceChildren();
  if (last) { const dd = fact("Last merge"), b = h("b", "", null, dd);
    if (W.repo_url) { const a = h("a", "", `#${last.pr}`, b); a.setAttribute("href", `${W.repo_url}/pull/${last.pr}`); } else b.textContent = `#${last.pr}`;
    if (last.sha) { dd.append(" at "); h("code", "", last.sha, dd); }
    dd.append(`, ${last.date || ""}`); h("br", "", null, dd); dd.append(last.title); }
  { const dd = fact("Open pull requests"); if (!W.open_prs.length) h("b", "", "None", dd); else W.open_prs.forEach((p, i) => { if (i) h("br", "", null, dd); h("b", "", `#${p.pr}`, dd); dd.append(` ${p.title}`); }); }
  if (W.score != null) { const dd = fact("Score so far"); h("b", "", String(W.score), dd);
    dd.append(` of 100, the finished Days together${W.days_mean != null ? `; their own scores average ${W.days_mean}` : ""}`); }
  if (W.stop != null) { const dd = fact("Stop ahead", true); h("b", "", `Day ${W.stop}`, dd);
    dd.append(`${W.stop_name ? `, ${W.stop_name}` : ""}, ${W.left.length ? `${n(W.left.length, "Day", "Days")} to go` : "reached"}. The work halts there until the maintainer lifts it.`); }

  // the key, the lists and the stamp under the picture
  const sw = (cls, parent, extra) => { const s = el("svg", { width: 20, height: 14, viewBox: "0 0 20 14", "aria-hidden": "true" }, null, parent); el("rect", { class: `seg s-${cls}`, x: 1, y: 1, width: 18, height: 12, rx: 2.5 }, null, s);
    if (extra) el("rect", { class: "box", x: 7.5, y: 4.5, width: 5, height: 5, rx: 1, style: "stroke-width:1.2" }, null, s); return s; };
  const lg = $("lg"); lg.replaceChildren();
  const term = (dt, small) => { const t = h("dt", "", dt, lg); h("small", "", small, t); return h("dd", "", null, lg); };
  const item = (dd, mk, text) => { const s = h("span", "", null, dd); mk(s); s.append(text); };
  const inState = st => S.filter(s => s.state === st && s.day != null).map(s => s.day);
  const dayList = ds => ds.length === 1 ? `Day ${ds[0]}` : `Days ${runs(ds)}`;
  const STATES = [["done", "closed, every promise ticked"], ["open", "closed, a box open: closed with a promise not ticked"], ["active", "in progress"], ["ready", "spec written, not closed"],
    ["next", "next, and no spec yet"], ["planned", "no spec yet: plan.md names it, nothing more"], ["cut", "cut"]];
  let dd = term("A Day", "a stretch of the cycle");
  STATES.filter(([st]) => inState(st).length).forEach(([st, w]) => item(dd, s => sw(st, s, st === "open"), `${w} (${dayList(inState(st))})`));
  h("span", "", "The big number is the Day. The small number under it is the Day's score out of 100, the one the page's Day buttons show; a Day not finished has none.", dd);
  const absent = STATES.filter(([st]) => !inState(st).length).map(([, w]) => w.split(":")[0].replace(/, and no spec yet$/, ""));
  if (absent.length) h("span", "", `Not drawn today, since no Day is in that state: ${absent.join(", ")}.`, dd);
  dd = term("A phase", "a stretch of the plan");
  item(dd, s => { const v = el("svg", { width: 22, height: 8, viewBox: "0 0 22 8", "aria-hidden": "true" }, null, s); el("path", { class: "parc", d: "M2 6Q11 0 20 6", style: "stroke-width:3" }, null, v); },
    "the arc outside its Days, with its number and name as plan.md gives them");
  const stubs = S.filter(s => s.state === "stub");
  if (stubs.length) item(dd, s => sw("stub", s), `a phase whose Days are not numbered yet: one dashed segment, marked with the Day it starts from (${stubs.map(s => s.from_day + "+").join(", ")})`);
  if (W.gates.length) {
    dd = term("A stop", "a checkpoint");
    const gs = p => W.gates.filter(g => g.passed === p).map(g => `after Day ${g.day}`).join(", ");
    const gate = (s, p) => { const v = el("svg", { width: 8, height: 18, viewBox: "0 0 8 18", "aria-hidden": "true" }, null, s);
      if (p) { el("rect", { class: "gate passed", x: 1.5, y: 1, width: 5, height: 6, rx: 2.5 }, null, v); el("rect", { class: "gate passed", x: 1.5, y: 11, width: 5, height: 6, rx: 2.5 }, null, v); }
      else el("rect", { class: "gate ahead", x: 1.5, y: 1, width: 5, height: 16, rx: 2.5 }, null, v); };
    if (gs(true)) item(dd, s => gate(s, true), `stop, passed: the maintainer said go on, and the gate stands open (${gs(true)})`);
    if (gs(false)) item(dd, s => gate(s, false), `stop ahead: a bar across the ring, shut until the maintainer says go on (${gs(false)})`);
  }
  dd = term("Now", "where the cell is in its cycle");
  item(dd, s => { const v = el("svg", { width: 12, height: 18, viewBox: "0 0 12 18", "aria-hidden": "true" }, null, s); el("path", { class: "pin", d: "M1 1h10l-5 8z" }, null, v); el("path", { class: "hand", d: "M6 9V17" }, null, v); },
    `the line where the work stands: in the middle of a Day in progress, or before the first Day not finished (today: ${where})`);
  $("stamp").textContent = `Drawn from the page's data at ${W.head}${W.last_pr ? ` (#${W.last_pr})` : ""}, generated ${W.generated}`;

  const li = (ul, cls, b, text) => { const l = h("li", cls, null, ul); h("b", "", b, l); l.append(text); };
  const finds = $("finds"); finds.replaceChildren();
  const whole = W.phases.filter(p => p.total && p.closed === p.total), part = W.phases.filter(p => p.total && p.closed && p.closed < p.total);
  li(finds, "good", `${W.closed} of the ${W.numbered} Days the plan numbers are closed.`,
    (whole.length ? ` Phases closed whole: ${andList(whole.map(p => `${p.phase} (${span(p.days)})`))}.` : "") + part.map(p => ` Phase ${p.phase} has ${p.closed} of its ${p.total} closed.`).join(""));
  W.boxes.forEach(b => li(finds, "fix", `Day ${b.day} is closed with ${n(b.total - b.ticked, "box", "boxes")} open.`,
    ` ${b.ticked} of its ${b.total} promises are ticked; ${b.ids.length === 1 ? `the one not ticked is ${b.ids[0]}` : `not ticked: ${b.ids.join(", ")}`}.${W.built < W.written ? ` It is why the page counts ${W.built} promises built of ${W.written} written.` : ""}`));
  li(finds, "", W.now.day != null ? `Day ${W.now.day} is in progress.` : "No Day is in progress.",
    ` ${nowWhere} Next step: ${W.next_step}.${last ? ` The last merge is #${last.pr}${last.sha ? ` at ${last.sha}` : ""}, and ${W.open_prs.length ? n(W.open_prs.length, "pull request is", "pull requests are") + " open" : "no pull request is open"}.` : ""}`);
  if (W.stop != null) { const unspec = W.left.filter(d => { const s = S.find(x => x.day === d); return s && (s.state === "next" || s.state === "planned"); });
    li(finds, "", `${n(W.left.length, "Day", "Days")} to the next stop, after Day ${W.stop}.`,
      unspec.length ? ` ${dayList(unspec)} ${unspec.length === 1 ? "has" : "have"} no spec yet: ${unspec.length === 1 ? "it is" : "they are"} named only by plan.md.` : ""); }
  W.gates.filter(g => g.passed).forEach(g => { const after = W.phases.find(p => p.days.includes(g.day + 1) || p.from_day === g.day + 1);
    li(finds, "", `The stop after Day ${g.day} was passed.`, ` The plan stopped there for the maintainer, and a course correction lifted it.${after ? ` Phase ${after.phase} started after it.` : ""}`); });
  stubs.forEach(s => li(finds, "", `Phase ${s.phase} has no numbered Day.`, ` The plan says it starts at Day ${s.from_day} and names none of its Days, so the ring shows it as one dashed segment of unknown length.`));
  if (W.lo && W.hi) li(finds, "", `The closed Days score from ${W.lo.n} to ${W.hi.n} out of 100.`, ` The lowest is Day ${W.lo.day}, the highest Day ${W.hi.day}${W.score != null ? `; the finished Days together score ${W.score}` : ""}.`);
  const sized = S.filter(s => s.total), small = sized.reduce((a, s) => !a || s.total < a.total ? s : a, null), large = sized.reduce((a, s) => !a || s.total > a.total ? s : a, null);
  const lifted = W.gates.filter(g => g.passed).map(g => `the stop after Day ${g.day}`);
  const bends = $("bends"); bends.replaceChildren();
  [["A cell's cycle repeats; this plan runs once.", " After division a cell is back at the start. The ring is one turn only: it ends at the top and does not begin again, which is why it is left open there."],
    ["Nobody chooses a cell's phases.", ` The plan's phases and its stops were written by the maintainer in plan.md, and can be rewritten${lifted.length ? `: ${andList(lifted)} was lifted by a course correction` : ""}.`],
    ["A checkpoint tests the cell; a stop waits for a person.", " A cell passes when its own checks find nothing wrong. Here the checks run on every pull request, and the stop is a separate thing: the maintainer's decision to go on."],
    ["Every segment has the same width.", ` A Day is a step of the plan, not a length of time or an amount of work${small && large && small !== large ? `: Day ${small.day} has ${small.total} promises and Day ${large.day} has ${large.total}, and they are drawn alike` : ""}.`],
    ["Closed is not the same as proven.", " A filled segment says the Day is closed. How well its promises hold is the score, and the graphs below."],
    ...(stubs.length ? [["The last phase is drawn as one segment.", " That is a placeholder, not a count: the plan does not yet say how many Days it holds."]] : [])]
    .forEach(([b, t]) => li(bends, "", b, t));

  // the pointer box: what a mark is, built as text
  const show = k => { const d = D[k]; if (!d) return false; tip.replaceChildren(); h("div", "t", d.t, tip); if (d.q) h("div", "q", d.q, tip); d.l.filter(Boolean).forEach(l => h("div", "l", l, tip)); tip.hidden = false; return true; };
  const place = (x, y) => { const w = tip.offsetWidth, ht = tip.offsetHeight; let t = y + 18; if (t + ht > innerHeight - 8) t = Math.max(8, y - ht - 12);
    tip.style.left = Math.max(8, Math.min(x + 14, innerWidth - w - 8)) + "px"; tip.style.top = t + "px"; };
  const mark = e => e.target && e.target.closest ? e.target.closest(".b") : null;
  fig.addEventListener("pointerover", e => { const b = mark(e); if (b && show(b.getAttribute("data-k"))) place(e.clientX, e.clientY); else tip.hidden = true; });
  fig.addEventListener("pointermove", e => { if (!tip.hidden) place(e.clientX, e.clientY); });
  fig.addEventListener("pointerleave", () => { tip.hidden = true; });
  fig.addEventListener("focusin", e => { const b = mark(e); if (b && show(b.getAttribute("data-k"))) { const r = b.getBoundingClientRect(); place(r.left + r.width / 2, r.bottom - 10); } });
  fig.addEventListener("focusout", () => { tip.hidden = true; });
  if (typeof addEventListener === "function") addEventListener("scroll", () => { tip.hidden = true; }, { passive: true });
  // the page's Day buttons light a Day on the ring, and its phase
  // the chosen Day is also said to a screen reader, on its segment (aria-current): dimming the others says nothing to it
  onDay.push(day => groups.forEach(g => { const k = g.getAttribute("data-k"), m = /^d(\d+)$/.exec(k), p = /^p(\d+)$/.exec(k);
    if (m) g.setAttribute("aria-current", day != null && +m[1] === day ? "true" : "false");
    g.classList.toggle("mk-dim", day != null && (m ? +m[1] !== day : p ? !(phaseOf(+p[1]).days || []).includes(day) : false)); }));
  // at phone width the ring scrolls sideways in its card: open it centred on the ring, not on its left labels
  const sc = $("scroll"); if (sc.scrollWidth > sc.clientWidth) sc.scrollLeft = (sc.scrollWidth - sc.clientWidth) / 2;
  return fig;
}

