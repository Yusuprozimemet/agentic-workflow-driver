/* Graph 10 as an actogram: every date on one clock, 05:00 to 05:00, a row each. Every figure is counted in Python
   (spec_drift_views.actogram); this lays the rows out and words them. A row has five lanes, top to bottom: the main
   session, the sub-agents, the pull requests open, their checks, the merges. A lane is [its offset from the row's top,
   its height]; an hour is 35 px. A row opens graph 10, folded below, at its date. */
const ACT_GEO = { w: 1232, x0: 160, x1: 1000, top: 30, rh: 58, lanes: [[6, 10], [19, 7], [29, 7], [39, 7], [49, 6]] };
const ACT_LANES = [["main session", 14.3], ["sub-agents", 25.8], ["pull request", 35.8], ["checks", 45.8], ["merge", 55.3]];
function actDraw(A, get, onDay, onDate) {
  if (!A || A.empty) return null;
  const $ = id => get("act-" + id), fig = $("fig"), tip = $("tip"), G = ACT_GEO, D = A.dates, T = A.totals;
  const el = (n, a, txt, parent) => { const e = document.createElementNS(SVG_NS, n); for (const k in a) if (a[k] != null) e.setAttribute(k, a[k]); if (txt != null) e.textContent = txt; (parent || fig).appendChild(e); return e; };
  const f = v => String(Math.round(+v * 100) / 100), X = m => G.x0 + m * (G.x1 - G.x0) / 1440;
  const n = (k, one, many) => `${comma(k)} ${k === 1 ? one : many}`;
  const hm = m => `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(Math.floor(m % 60)).padStart(2, "0")}`, wall = m => hm((m + 300) % 1440);
  const hrs = m => `${(m / 60).toFixed(1)} h`, dur = m => { const r = Math.round(m); return r >= 60 ? `${Math.floor(r / 60)} h ${r % 60} min` : `${Math.max(r, m > 0 ? 1 : 0)} min`; };
  const pct = (a, b) => b ? Math.round(100 * a / b) : 0, sumRan = x => sum(x.ran);
  const daysOf = x => x.days.length ? daySpan(x.days) : "outside any Day", dateOf = x => [x.weekday, x.label].filter(Boolean).join(" ");
  const RUN_WORD = ["tests", "GitHub's checks", "other commands"];
  fig.replaceChildren();
  const pat = el("pattern", { id: "act-hatch", width: 5, height: 5, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, null, el("defs", {}));
  el("rect", { class: "act-hatch", width: 1.4, height: 5 }, null, pat);
  fig.setAttribute("viewBox", `0 0 ${G.w} ${G.top + G.rh * D.length + 6}`);
  // the head: the clock's hours over the lanes, the columns of figures at the right
  const W = G.x1 - G.x0, MID = X(1140), HOURLY = Array.from({ length: 25 }, (_, k) => X(k * 60));
  el("text", { class: "act-t-col", x: 8, y: 23 }, "date and Day worked on");
  el("text", { class: "act-t-hr", x: 147, y: 23 }, "05:00");
  [6, 9, 12, 15, 18, 21, 0, 3].forEach(hh => el("text", { class: "act-t-hr", x: f(X((hh * 60 - 300 + 1440) % 1440)), y: 23, "text-anchor": "middle" }, hm(hh * 60)));
  el("text", { class: "act-t-hr", x: G.x1, y: 23, "text-anchor": "middle" }, "05:00");
  el("text", { class: "act-t-col", x: 1012, y: 11 }, "a session busy");
  el("text", { class: "act-t-col", x: 1096, y: 11 }, "of it waiting");
  el("text", { class: "act-t-col", x: 1228, y: 11, "text-anchor": "end" }, "merged");
  // a stretch as a closed box of a path, at least `min` wide; the small bar at the right draws every row on one scale
  const box = (a, b, y, ht, min) => { const w = Math.max(min, X(b) - X(a)); return `M${f(X(a))} ${f(y)}h${f(w)}v${f(ht)}h-${f(w)}z`; };
  const SCALE = 150 / Math.max(1, ...D.map(d => d.busy));
  const rows = D.map((d, i) => {
    const y = G.top + i * G.rh, L = G.lanes.map(([at, ht]) => [y + at, ht]), w = sumRan(d);
    const longest = d.merges.length ? d.merges.reduce((a, b) => b.wait > a.wait ? b : a) : null;
    const g = el("g", { class: "act-row b", "data-k": i, tabindex: 0, role: "button",
      "aria-label": `${dateOf(d)}, ${daysOf(d)}. A session busy for ${hrs(d.busy)}, ${hrs(w)} of it waiting on commands. ${n(d.merged, "pull request", "pull requests")} merged. Opens graph 10 at this date.` });
    el("rect", { class: "act-bg", x: 1, y: f(y + 0.5), width: G.w - 2, height: G.rh - 1 }, null, g);
    el("path", { class: "act-trk", d: L.slice(0, 4).map(([at, ht]) => `M${G.x0} ${f(at)}h${W}v${ht}h-${W}z`).join("") }, null, g);
    el("path", { class: "act-base", d: `M${G.x0} ${f(y + 55.5)}H${G.x1}` }, null, g);
    el("path", { class: "act-grid", d: HOURLY.filter(x => x !== MID).map(x => `M${f(x)} ${y + 2}v54`).join("") }, null, g);
    el("path", { class: "act-mid", d: `M${f(MID)} ${y + 1}v56` }, null, g);
    el("text", { class: "act-t-date", x: 10, y: y + 20 }, dateOf(d), g);
    el("text", { class: "act-t-day", x: 10, y: y + 34 }, daysOf(d), g);
    ACT_LANES.forEach(([name, at]) => el("text", { class: "act-t-ln", x: 154, y: f(y + at), "text-anchor": "end" }, name, g));
    // lanes 0 and 1: a session busy, fainter while it waits on a command; over lane 0, a strip while two main sessions were busy
    const busy = (list, k) => list.forEach(([a, b]) => el("rect", { class: "act-s", x: f(X(a)), y: f(L[k][0]), width: f(Math.max(0.6, X(b) - X(a))), height: L[k][1] }, null, g));
    const path = (cls, list, at, ht, min) => { if (list.length) el("path", { class: cls, d: list.map(([a, b]) => box(a, b, at, ht, min)).join("") }, null, g); };
    const waits = k => (d.wait_segs || []).filter(s => (s[3] || 0) === k);
    busy(d.segs.filter(s => s[2] === "main"), 0);
    path("act-w", waits(0), L[0][0], L[0][1], 0.6);
    path("act-two", d.two || [], y + 3, 2.2, 0.8);
    busy(d.subs || [], 1);
    path("act-w", waits(1), L[1][0], L[1][1], 0.6);
    // lanes 2 to 4: each pull request open (one opened while another is open at half height), its checks, the merges
    (d.prs || []).forEach((p, j) => el("rect", { class: `act-b b act-p${p.half ? " act-p2" : ""} act-k-${p.kind}`, "data-k": `${i}:p:${j}`, x: f(X(p.from)),
      y: f(p.half ? y + 32.5 : L[2][0]), width: f(Math.max(1, X(p.to) - X(p.from))), height: p.half ? 3.5 : L[2][1] }, null, g));
    (d.checks || []).forEach(([a, b, failed], j) => el("rect", { class: `act-b b ${failed ? "act-failed" : "act-ok"}`, "data-k": `${i}:c:${j}`, x: f(X(a)),
      y: f(L[3][0]), width: f(Math.max(1, X(b) - X(a))), height: failed ? 7 : 4 }, null, g));
    d.merges.forEach((m, j) => el("rect", { class: "act-b b act-m", "data-k": `${i}:m:${j}`, x: f(X(m.at) - 0.8), y: f(L[4][0]), width: 1.6, height: L[4][1] }, null, g));
    // after the last count of the sessions: hatched over their two lanes, a dashed mark where the count ends
    if (d.up_to < 1440) { const x = X(d.up_to), rest = f(G.x1 - x);
      el("path", { class: "act-unc", d: [0, 1].map(k => `M${f(x)} ${f(L[k][0])}h${rest}v${L[k][1]}h-${rest}z`).join("") }, null, g);
      if (d.up_to > 0) { const say = `sessions counted to ${wall(d.up_to)}`, past = x + 6 + say.length * 4.8 > G.x1;
        el("path", { class: "act-cnt", d: `M${f(x)} ${y + 2}V${y + 27}` }, null, g);
        el("text", { class: "act-t-cnt", x: f(past ? x - 6 : x + 6), y: f(y + 14.5), "text-anchor": past ? "end" : null }, say, g); }
      else el("text", { class: "act-t-cnt", x: G.x0 + 6, y: f(y + 14.5) }, "sessions not counted yet", g); }
    // at the right: the hours busy, the hours of them waiting with their share, the merges, and both hours as one small bar
    el("text", { class: "act-t-num", x: 1012, y: y + 20 }, hrs(d.busy), g);
    el("tspan", { class: "act-pct" }, ` ${pct(w, d.busy)}%`, el("text", { class: "act-t-num", x: 1096, y: y + 20 }, hrs(w), g));
    el("text", { class: "act-t-num", x: 1228, y: y + 20, "text-anchor": "end" }, String(d.merged), g);
    const mini = SCALE * d.busy, miniW = SCALE * Math.min(w, d.busy);
    el("rect", { class: "act-mini", x: 1012, y: y + 28, width: f(mini), height: 5 }, null, g);
    el("rect", { class: "act-mini-w", x: f(1012 + mini - miniW), y: y + 28, width: f(miniW), height: 5 }, null, g);
    return { g, d, longest };
  });
  // a line between two rows, on the figure and not in a row
  D.forEach((d, i) => { if (i) el("path", { class: "act-sep", d: `M0 ${G.top + i * G.rh}H${G.w}` }); });
  fig.setAttribute("aria-label", `An actogram: one row for each of ${n(D.length, "date", "dates")}, on one clock from 05:00 to 05:00 (${A.zone}). In each row five lanes: the main session busy, sub-agents busy, pull requests open, their checks running, and the merges. At the right of each row, its hours with a session busy, the hours of that waiting on commands, and the pull requests merged.`);

  // the line of figures
  const fig4 = (num, small, what, sub) => h("div", null, h("div", { class: "act-num" }, num, small ? h("small", null, small) : null), h("div", { class: "act-what" }, what), h("div", { class: "act-sub" }, sub));
  const R = T.ran, ranAll = sum(R);
  // "on all 11 dates counted whole" when every date counted whole had one, "on 9 of the 11 dates counted whole" when not
  const wholeSay = T.after_midnight === T.whole ? `${T.whole === 1 ? "the one date" : `all ${T.whole} dates`} counted whole`
    : `${T.after_midnight} of the ${T.whole === 1 ? "one date" : `${T.whole} dates`} counted whole`;
  $("figs").replaceChildren(
    fig4(String(T.dates), null, `${T.dates === 1 ? "date" : "dates"} with a session`, T.first ? `${shortDate(T.first)} to ${shortDate(T.last)}; on ${wholeSay}, a session was still busy after midnight` : "none counted yet"),
    fig4((T.busy / 60).toFixed(1), "h", "with a session busy", `two sessions at once counted once; the main session alone ${hrs(T.main)}`),
    fig4(T.waiting_share == null ? "–" : String(Math.round(100 * T.waiting_share)), T.waiting_share == null ? null : "%", "of it waiting on commands",
      `${hrs(ranAll)}: tests ${dur(R[0])}, other commands ${dur(R[2])}, GitHub's checks ${dur(R[1])}`),
    fig4(T.median == null ? "–" : String(Math.round(T.median)), T.median == null ? null : "min", "median wait, opened to merged",
      T.merged ? `${n(T.merged, "pull request", "pull requests")}; ${T.over_hour} waited over an hour, the longest ${dur(T.longest.wait)} (#${T.longest.pr})` : "no pull request merged yet"));

  // what the picture shows (picked from the figures), and where the model bends
  const li = (list, b, t) => list.appendChild(h("li", null, h("b", null, b), t));
  const finds = $("finds"), bends = $("bends"); finds.replaceChildren(); bends.replaceChildren();
  const worked = D.filter(d => d.busy > 0), top = worked.length ? worked.reduce((a, b) => b.busy > a.busy ? b : a) : null;
  if (top) li(finds, `The busiest date was ${top.label}.`, ` ${hrs(top.busy)} with a session busy, ${pct(sumRan(top), top.busy)}% of it waiting on commands; ${n(top.merged, "pull request", "pull requests")} merged.`);
  if (ranAll >= 1) { const k = R.indexOf(Math.max(...R));
    li(finds, `${pct(ranAll, T.busy)}% of the busy time was a wait on a command.`, ` Most of it on ${RUN_WORD[k]}: ${hrs(R[k])} of ${hrs(ranAll)}.`); }
  if (T.merged) li(finds, `Half the pull requests merged within ${dur(T.median)} of opening.`, ` ${T.over_hour} of the ${T.merged} waited over an hour; the longest, #${T.longest.pr}, ${dur(T.longest.wait)}.`);
  if (T.whole && T.after_midnight) li(finds, "Work runs past midnight.", ` On ${wholeSay}, a session was still busy after 00:00.`);
  if (T.two >= 1) { const most = D.reduce((a, b) => (b.two_min || 0) > (a.two_min || 0) ? b : a);
    li(finds, `Two main sessions were busy at once for ${dur(T.two)}.`, ` The strip over the main session's lane marks it; the most on ${dateOf(most)}, ${dur(most.two_min)}.`); }
  [["A gap is not a rest.", " Only this repository's sessions are drawn; the maintainer's reading and typing leave no mark."],
    ["Two waits at once count twice.", " The waiting share is every session's waits, sub-agents' included, over the busy time counted once: two sessions waiting at the same time count twice, as graph 10 counts them."],
    R[1] >= 1 ? ["One wait is drawn twice.", ` A session waiting on GitHub's checks is fainter in its own lane (${dur(R[1])} in all), and the same minutes are a bar in the checks lane.`] : null,
    ["A date runs 05:00 to 05:00.", " Work after midnight stays on the evening it belongs to, so a row is a working day, not a calendar one."],
    ["Times are on the clock of the machine that recorded the sessions.", ` ${A.zone}; GitHub's times are moved to it.`]].filter(Boolean).forEach(([b, t]) => li(bends, b, t));

  // the exact numbers
  const td = v => h("td", { class: "r" }, v);
  $("table").replaceChildren(h("tr", null, ["Date", "Days", "A session busy", "Main session", "Sub-agents", "Two main at once", "Waiting on commands", "Share", "Pull requests open", "Checks running",
    "Merged", "Median wait"].map(x => h("th", null, x))),
    ...D.map(d => h("tr", null, h("td", null, dateOf(d)), h("td", null, daysOf(d)), td(hrs(d.busy)), td(hrs(d.main)), td(hrs(d.sub || 0)), td(dur(d.two_min || 0)), td(dur(sumRan(d))),
      td(`${pct(sumRan(d), d.busy)}%`), td(String(d.open || 0)), td(dur(d.checks_min || 0)), td(String(d.merged)), td(d.median == null ? "–" : dur(d.median)))));

  // what the pointer says: a pull request, a check or a merge says its own; anywhere else in a row, the date's figures
  const early = x => x.cut ? "; it opened on an earlier date" : "";
  const said = { p: (d, p) => [`Pull request #${p.pr} · ${KINDS[p.kind] || p.kind}`,
      p.state === "merged" ? `Open ${wall(p.from)} to ${wall(p.to)}, ${dur(p.wait)} before it merged${early(p)}.`
        : p.state === "closed" ? `Open ${wall(p.from)} to ${wall(p.to)}, ${dur(p.wait)} before it was closed without merging${early(p)}.`
          : `Open from ${wall(p.from)}: still open, not merged or closed yet${early(p)}.`,
      p.half ? "Drawn at half height: it opened while another pull request was open." : null],
    c: (d, c) => [`Checks on pull request #${c[3]}`, `${wall(c[0])} to ${wall(c[1])}: ${c[2] ? "a run failed" : "passed"}.`],
    m: (d, m) => [`Merged #${m.pr} at ${wall(m.at)}`, `${dur(m.wait)} after it opened${early(m)}.`] };
  const dateSaid = r => { const d = r.d, w = sumRan(d);
    return [`${dateOf(d)} · ${daysOf(d)}`,
      `Busy ${hrs(d.busy)}, two sessions at once counted once; the main session alone ${hrs(d.main)}.`,
      `Sub-agents busy ${dur(d.sub || 0)}; two main sessions at once ${dur(d.two_min || 0)}.`,
      `Waiting on commands ${dur(w)}, ${pct(w, d.busy)}%: tests ${dur(d.ran[0])}, GitHub's checks ${dur(d.ran[1])}, other commands ${dur(d.ran[2])}.`,
      `${n(d.open || 0, "pull request", "pull requests")} open; checks running ${dur(d.checks_min || 0)}.`,
      `${n(d.merged, "pull request", "pull requests")} merged${d.median != null ? `, median wait ${dur(d.median)}` : ""}.`,
      r.longest ? `The longest wait: #${r.longest.pr}, ${dur(r.longest.wait)}${r.longest.cut ? ", opened on an earlier date" : ""}.` : null,
      d.up_to < 1440 ? `Counted up to ${wall(d.up_to)}.` : null]; };
  const fill = key => { const [at, kind, j] = String(key).split(":"), r = rows[+at]; if (!r) return false;
    const mark = kind ? ({ p: r.d.prs, c: r.d.checks, m: r.d.merges }[kind] || [])[+j] : null;
    if (kind && !mark) return false;
    // a line left out is not handed over: a browser writes a null as the word
    tip.replaceChildren(...(mark ? said[kind](r.d, mark) : dateSaid(r)).filter(Boolean).map((t, k) => h("div", { class: k ? "l" : "t" }, t)));
    tip.hidden = false; return true; };
  pointerBox(fig, tip, key => key != null ? fill(key) : false, b => b.getAttribute("data-k"));
  // a row opens graph 10, folded below, at its date; a click on a mark opens its row's
  const open = g => { const r = rows[+g.getAttribute("data-k")]; if (!r) return; (onDate || []).forEach(fn => fn(r.d.date)); openFolds(get("g10")); };
  const rowOf = e => e.target && e.target.closest ? e.target.closest(".act-row") : null;
  fig.addEventListener("click", e => { const g = rowOf(e); if (g) open(g); });
  fig.addEventListener("keydown", e => { const g = rowOf(e); if (g && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); open(g); } });
  // the page's Day buttons dim every date not of that Day
  onDay.push(day => rows.forEach(r => r.g.classList.toggle("mk-dim", day != null && !r.d.days.includes(day))));
  return fig;
}


/* Under graph 10: every merged pull request step by step. Every figure and sentence is made in Python
   (spec_drift_views.pr_times); a red cell says why when pointed at, and the last
   pull requests with a flag are written out above the table. */
function prTimesShow(T, get, blob) {
  const box = get("pr-times"), eyebrow = h("p", { class: "graph-n" }, "Graph 10 · every pull request, step by step");
  if (!T || T.missing) {
    box.replaceChildren(eyebrow, h("p", { class: "ptm-say" }, `Not measured yet: ${T ? T.missing : "no pull request is timed in this data."}`));
    return;
  }
  const repo = blob ? blob.replace(/\/blob\/main\/$/, "") : null, dash = v => v == null ? "—" : v;
  const pr = (n, title) => repo ? h("a", { href: `${repo}/pull/${n}`, title }, `#${n}`) : h("span", { title }, `#${n}`);
  const td = (v, why) => h("td", { class: why ? "r ptm-red" : "r", title: why }, dash(v));
  const head = ["pull request", "kind", "red flags", "lines", ...T.head];
  const row = r => h("tr", { class: "ptm-row" }, h("td", null, pr(r.number, r.title)), h("td", null, r.kind),
    r.flags.length ? h("td", { class: "ptm-red", title: r.flags.join("; ") }, String(r.flags.length)) : h("td", { class: "ptm-none", title: r.none[1] }, r.none[0]),
    td(r.lines), r.cells.map(([v, why]) => td(v, why)));
  const usual = u => h("tr", { class: "ptm-usual" }, h("td", null, `usual, ${u.kind}`), h("td", null, `of ${u.count}`), h("td", null, ""), h("td", null, ""), u.cells.map(v => td(v)));
  box.replaceChildren(eyebrow, h("h3", null, "Which step of a pull request took far longer than usual?"),
    h("p", { class: "ptm-say" }, `${T.say} Times are minutes and seconds, newest first; a dash is a step with no time recorded. A "usual" row is the median the next one of that kind is held to, for each changed line too; a dash there means fewer than ${T.need} times.`),
    T.listed.length ? h("ul", { class: "ptm-flags" }, T.listed.map(([n, flags]) => h("li", null, pr(n), h("ul", null, flags.map(f => h("li", null, f)))))) : "",
    h("div", { class: "exact ptm-scroll" }, h("table", { "aria-label": "Every merged pull request, the time of each step and its red flags" },
      h("thead", null, h("tr", null, head.map((x, k) => h("th", { scope: "col", class: k > 2 ? "r" : null }, x)))),
      h("tbody", null, T.rows.map(row)), h("tfoot", null, T.usual.map(usual)))),
    h("details", { class: "exact" }, h("summary", null, "How each number is measured"),
      h("ul", { class: "act-plain" }, T.how.map(([b, t]) => h("li", null, h("b", null, b), " ", t)))),
    h("p", { class: "ptm-say" }, repo ? h("a", { href: `${repo}/blob/${T.branch}/${T.file}` }, "Open the data file") : `The data file: ${T.file} on the ${T.branch} branch`));
}
