/* ---------- the model: what each graph draws and says, from the data alone ---------- */
function model(DATA) {
  const now = DATA.now || {}, days = [...(DATA.days || [])].sort((a, b) => a.day - b.day), current = now.current_day;
  const named = (DATA.user_stories || {}).abilities || [];
  const safe = fn => { try { return fn(); } catch (e) { return { error: String((e && e.message) || e) }; } };
  const done = days.filter(finished).map(d => d.day);
  const daysSay = (done.length ? `${daySpan(done)} ${done.length === 1 ? "is" : "are"} closed` : "No Day is closed yet")
    + (current != null ? ` and Day ${current} is in progress.` : ".");
  // The dollars, refusals, gate runs and sessions are counted on the maintainer's computer and end at that count
  // (counted.json on the dashboard-data branch); the pull requests come from GitHub and go on. What sets one against the other
  // takes only the pull requests merged by then. With no count on record, nothing is left out and nothing is claimed.
  const countedAt = (DATA.counted || {}).at || null, countedMs = countedAt ? Date.parse(countedAt) : null;
  const countedSay = countedAt ? `${countedAt.slice(11, 16)} on ${shortDate(countedAt)}` : "";
  const TIMES = ((DATA.clock || {}).prs || []).filter(p => p.opened && p.merged);
  // One rule for which Day a pull request belongs to, on every graph: the Day its branch names (`own_day`).
  // A dashboard/ or tooling/ pull request is no Day's work: it is placed by `at`, the furthest Day begun when it merged,
  // and says whether that Day was open or closed by then. A row's `day` is the gap's "Day reached" and is not read here.
  const dayOrder = DATA.order || [], rankOf = d => dayOrder.includes(d) ? dayOrder.indexOf(d) : d;
  let top = 0; const shut = new Set();
  const PLACED = (DATA.rows || []).map(r => {
    const own = r.pr && r.own_day != null ? r.own_day : null;
    if (own != null && (!top || rankOf(own) > rankOf(top))) top = own;
    const kind = r.kind in KINDS ? r.kind : "other";
    const p = { own, at: own != null ? own : top, area: !!r.pr && own == null, kind: r.pr && own == null && (kind === "code" || kind === "close") ? "other" : kind,
      whose: !r.pr ? "before Day 1" : own != null ? `Day ${own}` : !top ? "outside any Day, merged before Day 1 began"
        : `outside any Day, merged ${shut.has(top) ? `after Day ${top} closed` : `while Day ${top} was open`}` };
    if (own != null && kind === "close") shut.add(own);
    return p;
  });

  // The counts and the re-check rows come from the dashboard-data branch alone (spec-drift.py, data_source): with the
  // branch or one of its files missing, the page says what it leaves out, rather than draw nothing and say nothing.
  const DATA_WHAT = { "token-usage.json": "the dollars", "refusals.json": "the hooks' refusals", "gates.json": "the gates' runs and cost",
    "sessions.json": "the sessions' times", "counted.json": "when the sessions were last counted", "driver-runs.json": "the driver's steps",
    "replay-history.json": "the re-checks of finished promises" };
  function dataMissing() {
    const D = DATA.data;
    if (!D) return null;
    const what = names => andList(names.map(n => DATA_WHAT[n] || n));
    // Without the gates' runs and cost, the proofreading stream (spec_drift_views.proofreading) is not drawn at all;
    // without the dollars, the energy budget (spec_drift_views.budget) is not.
    const stream = " The error-correction stream is not drawn.", beads = " The energy budget is not drawn.";
    if (!D.commit) return `The ${D.branch} branch is missing, so this page leaves out ${what(Object.keys(DATA_WHAT))}.${stream}${beads}`;
    if (!(D.absent || []).length) return null;
    return `The ${D.branch} branch has no ${andList(D.absent)}, so this page leaves out ${what(D.absent)}.${D.absent.includes("gates.json") ? stream : ""}`
      + (D.absent.includes("token-usage.json") ? beads : "");
  }
  function head() {
    const g = now.generated || "", when = g.length >= 16 ? `${shortDate(g)} ${g.slice(0, 4)} at ${g.slice(11, 16)}` : g;
    // A Day is a step of the plan and not a calendar day: how many dates the closed Days' own pull requests ran over says so.
    // `worked` is a Day's first and last merge date; a pull request outside any Day that merged between two Days is not its work.
    const closed = days.filter(d => finished(d) && (d.worked || []).length === 2), dates = new Set();
    closed.forEach(d => { for (let t = Date.parse(d.worked[0]); t <= Date.parse(d.worked[1]); t += 86400000) dates.add(t); });
    const took = closed.length ? `${daySpan(closed.map(d => d.day))} took ${plural(dates.size, "date", "dates")}` : "";
    return { project: (DATA.meta || {}).project || "", when, commit: String(now.head || "").slice(0, 7), demo: DATA.demo === true,
      missing: dataMissing(), now: daysSay, next: String(now.next_step || ""), open: (now.open_prs || []).length, took };
  }

  /* The promises: each criterion with the state dashboard/build/pipeline/counts/spec_drift_views.py (criterion_states) gave it; the page only
     reads it. The model's promises key counts them by state, for the merge graph's line in dashboard/build/dashboard-reconcile.py. */
  function promises() {
    const tiles = (DATA.criteria_index || []).map(c => ({ id: c.id, day: c.day, status: STATES[c.state] ? c.state : "unchecked" }));
    const n = (list, s) => list.filter(t => t.status === s).length, counted = list => list.filter(t => COUNTED.includes(t.status)).length;
    return { tiles, n, counted };
  }

  /* Graph 6: every merge, with the gap it left, how long it was open, and whether a check failed on it */
  function mergeGraph() {
    const R = DATA.rows || [], V = new Map((DATA.verification || []).map(v => [v.number, v]));
    const gaps = R.map(r => r.gap_full).filter(g => g != null);
    const lo = gaps.length ? Math.floor((Math.min(...gaps) - 1) / 5) * 5 : 0, hi = gaps.length ? Math.ceil((Math.max(...gaps) + 1) / 5) * 5 : 90;
    // From the two timestamps, as graph 10 reads them: the hours beside them are rounded, and gave another minute.
    const open = new Map(TIMES.map(p => [p.number, (Date.parse(p.merged) - Date.parse(p.opened)) / 60000]));
    const mins = R.map(r => { const v = V.get(r.pr); return open.has(r.pr) ? open.get(r.pr) : v && v.hours != null ? v.hours * 60 : null; });
    const top = Math.max(120, ...mins.filter(m => m != null)), barAt = m => (6 + Math.log2(Math.max(m, 1)) / Math.log2(top) * 54) / 60;
    let before = null;
    const merges = R.map((r, i) => {
      const placed = PLACED[i], kind = placed.kind, v = V.get(r.pr) || {}, m = mins[i], failed = (v.failed || 0) > 0, g = r.gap_full;
      const moved = g == null || before == null ? null : g - before;
      if (g != null) before = g;
      const says = [g == null ? "The gap was not measured at this merge." : `Spec and code ${g.toFixed(1)}° apart${moved == null ? "" : Math.abs(moved) < 0.05 ? ", unchanged" : `, ${moved > 0 ? "up" : "down"} ${Math.abs(moved).toFixed(1)}° from the merge before`}.`,
        m == null ? "" : `Open for ${openFor(m)} before it merged.`,
        !r.pr ? "" : failed ? `A check failed on it first${(v.failed_in || []).length ? ` (${v.failed_in.join(", ")})` : ""}.` : "No check failed on it."].filter(Boolean).join(" ");
      return { pr: r.pr, kind, day: placed.own || 0, at: placed.at, date: r.date, gap: g, moved, mins: m, failed, y: g == null ? null : (hi - g) / (hi - lo), h: m == null ? 0 : barAt(m),
        t: `${r.pr ? `Pull request #${r.pr}` : "The first commit"} · ${KINDS[kind]} · ${placed.whose}`, b: [r.title, says].filter(Boolean) };
    });
    const bands = [];
    merges.forEach(m => { const b = bands[bands.length - 1]; if (b && b.day === m.at) b.n++; else bands.push({ day: m.at, n: 1 }); });
    const nKind = k => merges.filter(m => m.kind === k).length, withPr = merges.filter(m => m.pr), nFailed = merges.filter(m => m.failed).length;
    const mean = k => { const ms = merges.filter(m => m.kind === k && m.moved != null); return ms.length ? sum(ms, m => m.moved) / ms.length : null; };
    const last = R[R.length - 1] || {}, band = last.gap_chance_band, spec = mean("spec"), code = mean("code");
    const signed = x => `${x > 0 ? "up" : "down"} by ${Math.abs(x).toFixed(1)}°`;
    const b = [last.gap_full != null && band ? (last.gap_full < band[0] ? "The specs and the code share more names than chance would" : last.gap_full > band[1] ? "The specs and the code share fewer names than chance would" : "That is within what chance gives")
        + `: nineteen times in twenty, chance gives ${band[0].toFixed(1)}° to ${band[1].toFixed(1)}°.` : "",
      spec != null && code != null ? `On average a spec merge moved the dot ${signed(spec)} and a code merge ${signed(code)}.` : "",
      withPr.length ? `${nFailed} of ${plural(withPr.length, "pull request", "pull requests")} had a check of any workflow fail before ${withPr.length === 1 ? "it" : "they"} merged.` : ""].filter(Boolean);
    const step = hi - lo > 30 ? 10 : 5, ticks = [];
    for (let t = lo + step; t < hi; t += step) ticks.push({ label: `${t}°`, y: (hi - t) / (hi - lo) });
    return { merges, bands, ticks, barTicks: [[1, "1 min"], [10, "10 min"], [top, top >= 90 ? `${Math.round(top / 60)} h` : `${Math.round(top)} min`]].map(([m, label]) => ({ label, h: barAt(m) })),
      key: [["spec", `Spec merge ${nKind("spec")}`], ["code", `Code merge ${nKind("code")}`], ["close", `A Day's close ${nKind("close")}`],
        ["other", `Other (tooling, dashboard) ${nKind("other")}`], ["failed", `A check failed before the merge ${nFailed}`]],
      say: `One column per merge, ${merges.length} in all, oldest on the left. The dot is the angle between the specs and the code over the names the specs use, in degrees: lower means closer. The bar under it is how long the pull request stayed open. The first column is the first commit, before any pull request.`,
      read: { t: last.gap_full == null ? "No gap is measured yet" : `Now ${last.gap_full.toFixed(1)}° apart` + (last.gap_chance != null ? `, where chance alone would give ${last.gap_chance.toFixed(1)}°` : ""), b: [b.join(" ")].filter(Boolean) },
      table: { head: ["Merge", "Kind", "Day", "Date", "Gap, degrees", "Minutes open", "Checks failed"],
        rows: merges.map(m => [m.pr ? `#${m.pr}` : "start", KINDS[m.kind], m.day || "", m.date || "", m.gap == null ? "" : m.gap.toFixed(1), m.mins == null ? "" : Math.round(m.mins), m.failed ? "yes" : ""]) } };
  }

  /* Graph 7: the sieve. Each defect at the gate that caught it. Its rules are counted in dashboard/build/pipeline/counts/spec_drift_views.py
     (proofreading), the same fields the proofreading stream reads: the gates, each defect's gate, layer, cause and
     marks, the four phases, and the cost per catch over the Days merged by the count. */
  function sieveGraph() {
    const PR = DATA.proofreading || {}, gateList = PR.gates || [], layerList = PR.layers || [];
    const read7 = new Map((PR.defects || []).map(o => [`${o.day}:${o.i}`, o]));
    const rows = days.map(d => {
      const dots = (d.defects || []).map((x, i) => {
        const o = read7.get(`${d.day}:${i}`), gate = o && gateList.find(g => g.key === o.gate);
        if (!gate) return null;
        const made = typeof o.made === "number" ? o.made : null, cause = o.cause;
        const where = o.escaped ? `Made on Day ${made} and caught on Day ${d.day}` + (made < d.day ? `: it escaped for ${plural(d.day - made, "Day", "Days")}.` : ".")
          : made != null ? `Made and caught on Day ${d.day}.` : o.made === "none" ? "Made outside any Day: in the plan, a tool or a machine."
          : `Caught on Day ${d.day}; its line does not say which Day made it.`;
        // Who noticed a defect caught in the work (`by`): a track, the session itself, or something else.
        return { id: o.id, day: d.day, gate: gate.key, layer: o.layer, cause, escaped: o.escaped, back: o.back, by: o.by,
          t: `${o.id} · ${cause} · caught by: ${lower(gate.name)}`,
          b: [where + (o.back ? ` The same problem as ${o.same_as}, back again.` : "") + (o.noticed ? ` Noticed by: ${o.noticed}.` : "")] };
      }).filter(Boolean);
      const R = d.relabel ? Object.values(d.relabel) : null;
      return { day: d.day, dots, cells: gateList.map(g => dots.filter(o => o.gate === g.key)), differ: R ? sum(R, r => r[1] - r[0]) : null, tags: R ? sum(R, r => r[1]) : null,
        note: R ? `${sum(R, r => r[1] - r[0])} of ${sum(R, r => r[1])}` : finished(d) ? "not read yet" : "read at its close" };
    });
    // The By Day view's note: each read Day's share of tags read differently, and whether it rose or fell since the last read Day (#213, B10).
    let prevPct = null;
    rows.forEach(r => { if (!r.tags) return; const pct = Math.round(100 * r.differ / r.tags);
      r.note += ` · ${pct}%${prevPct == null ? "" : pct > prevPct ? " ↑" : pct < prevPct ? " ↓" : " ="}`; prevPct = pct; });
    const all = rows.flatMap(r => r.dots), at = k => all.filter(o => o.gate === k).length, by = c => all.filter(o => o.cause === c).length;
    // A gate with runs on record (gates.json, on the data branch) says them; with the branch or the file missing, none does.
    const gates = gateList.map(g => ({ key: g.key, name: g.name, n: at(g.key), per: g.per,
      sub: `${at(g.key)} caught` + (g.runs != null ? ` · ${plural(g.runs, "run", "runs")} · ${money(g.cost)}` : g.key === "work" ? " · tracks, the session" : "") }));
    // A gate's dollars end at the count, so they are shared over the catches of the Days whose pull requests were all merged by then.
    const late = PR.late || [];
    const each = gateList.filter(g => g.per != null).map(g => [g.per, g.at]).sort((a, b) => a[0] - b[0]);
    const read = rows.filter(r => r.tags), nEsc = all.filter(o => o.escaped).length, nBack = all.filter(o => o.back).length;
    const b = [by("spec") ? `${by("spec")} ${by("spec") === 1 ? "was" : "were"} in a spec.` : "",
      `${nEsc} escaped from an earlier Day and ${nBack} came back.`,
      read.length ? `A second reader gave ${sum(read, r => r.differ)} of ${sum(read, r => r.tags)} tags differently.` : "",
      each.length ? `Each catch cost about ${andList(each.map(([c, name]) => `${money(c)} at ${name}`))}${late.length ? `, over the catches of the Days in the count: ${daySpan(late)} had a pull request merge after it` : ""}.` : "",
      countedAt && gateList.some(g => g.runs != null) ? `The gates' runs and dollars are counted up to ${countedSay}.` : ""].filter(Boolean);
    // The pipeline: the same dots, at the same gates, with how often the other gates stopped something, over all dates.
    const per = new Map(gateList.filter(g => g.per != null).map(g => [g.key, g.per]));
    const refused = {}, failed = {};
    (DATA.refusals || []).forEach(r => { refused[r.guard] = (refused[r.guard] || 0) + (r.refused || 0); });
    (DATA.verification || []).forEach(v => new Set(v.failed_in || []).forEach(w => { failed[w] = (failed[w] || 0) + 1; }));
    const merged = (DATA.rows || []).filter(r => r.pr).length, hooks = PR.hooks && PR.hooks.cost != null ? PR.hooks : null;
    const runs = keys => { const s = keys.map(k => gateList.find(g => g.key === k)).filter(g => g && g.runs != null);
      return s.length ? `${plural(sum(s, x => x.runs), "run", "runs")} · ${money(sum(s, x => x.cost))}` : ""; };
    const nRefused = sum(Object.values(refused)), prFails = failed["PR checks"] || 0;
    const notes = { "Before any code": runs(["auditor"]) && `auditors: ${runs(["auditor"])}`,
      "Writing a track, on this machine": runs(["seen red", "break on purpose"]) && `seen red and breaks: ${runs(["seen red", "break on purpose"])}`,
      [HOOKS.name]: (DATA.refusals || []).length ? `${plural(nRefused, "refusal", "refusals")}${hooks ? ` · ${money(hooks.cost)}` : ""}` : "",
      "CI on every pull request": (DATA.verification || []).length ? `the PR checks workflow failed on ${plural(prFails, "pull request", "pull requests")}; graph 6 counts any workflow` : "",
      "After the merge": runs(["evidence replay"]) && `replay: ${runs(["evidence replay"])}` };
    const prs = n => plural(n, "pull request", "pull requests");
    const segment = (st, n) => ({ n, name: st.name, loop: !!st.loop, note: notes[st.name] || "", gates: st.gates.map(g => {
      const dots = g.pile ? CAUSES.flatMap(c => all.filter(o => o.gate === g.pile && o.cause === c)) : null;
      const stop = g.guard ? `${refused[g.guard] || 0} refused` : g.ci ? `failed on ${prs(failed[g.ci] || 0)}` : g.merged ? `${prs(merged)} merged`
        : g.relabel && read.length ? `${sum(read, r => r.differ)} of ${sum(read, r => r.tags)} tags read differently` : "";
      const n = k => dots.filter(o => o.by === k).length;
      const caught = dots && `${dots.length} caught` + (per.has(g.pile) && dots.length ? ` · about ${money(per.get(g.pile))} a catch` : "");
      const plain = g.kit ? "nothing to check here" : g.nc ? "not counted yet" : g.inPr ? "in the PR checks' count" : "";
      return { names: g.names, subs: g.subs || [], kind: g.leak ? "leak" : g.kit ? "kit" : g.inPr ? "small" : "valve", dots, stop, plain, caught,
        by: g.pile === "work" && dots.length ? `by: tracks ${n("track")} · self ${n("self")} · other ${n("other")}` : "",
        t: g.names.join(" and "), b: [g.does, [caught, stop, plain].filter(Boolean).join("; ") + "."].filter(s => s !== ".") };
    }) });
    const stages = PIPE.map((st, si) => segment(st, si + 1)), band = segment(HOOKS, null), phaseEnd = segment(PHASE_END, null);
    const phases = layerList.map((L, i) => { const c = all.filter(o => o.layer === i).length; return { name: L.name, n: c, pct: all.length ? Math.round(100 * c / all.length) : 0 }; });
    const pipe = { stages, hooks: band, phase_end: phaseEnd, phases, escaped: nEsc, gates: sum([...stages, band], s => sum(s.gates, g => g.names.length)) };
    return { gates, rows, pipe,
      key: [...CAUSES.filter(c => c !== "other" || by(c)).map(c => ({ cls: `dot ${c}`, text: `${c.charAt(0).toUpperCase() + c.slice(1)} ${by(c)}` })),
        { cls: "dot ring", text: `Ringed: the same problem came back ${nBack}` }, { cls: "dot square", text: `Square: made on an earlier Day ${nEsc}` }],
      say: `Work flows down the pipe, through ${pipe.gates} gates in ${stages.length} stages, with the hooks beside them all; the spec change, each track and the close are each a pull request, and each passes CI and your merge. Each dot is one defect from a Day's Notes, ${all.length} in all, at the gate that caught it: the lower its tray, the later the catch. A grey number is how often a gate stopped something, over all dates. Point at a gate's name for what it checks.`,
      read: { t: !all.length ? "No defect is recorded yet" : at("auditor") ? `${plural(all.length, "defect", "defects")}; the auditors caught ${at("auditor")} of them before any code was written` : `${plural(all.length, "defect", "defects")} in the Days' Notes`,
        b: all.length ? [b.join(" ")] : [] },
      table: { head: ["Day", ...gateList.map(g => g.name), ...CAUSES.map(c => `Cause: ${c}`), "Escaped", "Came back", "Tags read differently", "Tags"],
        rows: rows.map(r => [`Day ${r.day}`, ...r.cells.map(c => c.length), ...CAUSES.map(c => r.dots.filter(o => o.cause === c).length),
          r.dots.filter(o => o.escaped).length, r.dots.filter(o => o.back).length, r.differ == null ? "" : r.differ, r.tags == null ? "" : r.tags]) } };
  }

  /* Graph 2: the plan's yardsticks, each on its own scale, against the kit's baseline where it has one */
  // The parks row on a Day with driver steps and no figure in the lab notebook: the parks over those steps stand in for it.
  // Only the figure is filled in; no average is worked out from it.
  const parksFromRuns = r => {
    const steps = (DATA.driver_runs || {}).steps || null;
    if (r.key !== "parks" || !steps) return r;
    const values = [...(r.values || [])];
    [...new Set(steps.map(s => s.day))].filter(d => d != null).forEach(day => {
      const i = values.findIndex(v => v.day === day);
      if (i >= 0 && values[i].value != null) return;
      const n = sum(steps.filter(s => s.day === day), s => (s.parks || []).length);
      const v = { day, value: n, text: `${plural(n, "park", "parks")}, counted from the driver's run log; the lab notebook has no figure for this Day yet.` };
      if (i >= 0) values[i] = v; else values.push(v);
    });
    return { ...r, values };
  };
  // Which yardsticks are better lower: the maintainer's judgement, kept in dashboard/build/pipeline/counts/spec_drift_views.py (LOWER_BETTER) and
  // read from the gel's panels, so graph 2 and the gel judge alike.
  const lowerBetter = new Set(((DATA.gel || {}).panels || []).filter(p => p.lower_better).map(p => p.key));
  function yardGraph() {
    const Y = DATA.yardsticks || {}, all = (Y.rows || []).map(parksFromRuns), cols = [...new Set([...days.map(d => d.day), ...(Y.days || [])])].sort((a, b) => a - b);
    const show = (r, v) => r.unit === "$" ? `$${v.toFixed(r.decimals)}` : `${v.toFixed(r.decimals)}${r.unit || ""}`;
    const has = r => (r.values || []).some(v => v.value != null);
    // A row as a bullet: the last Day's bar, every Day's range, the average so far and the kit's tick, on the row's own
    // scale (0 to 1), and the Day by Day trend beside it. Green or amber says whether the last Day beat the average,
    // for the yardsticks where lower is better; refusals have no better direction.
    const bullet = (r, every, lastAvg, fine) => {
      // Only the columns' Days: the driver's run log can name a Day of the project it drove, which this page has no column for.
      const inCols = every.filter(v => cols.includes(v.day)), vals = inCols.length ? inCols : every;
      const last = vals[vals.length - 1], lo = Math.min(...vals.map(v => v.value)), hi = Math.max(...vals.map(v => v.value));
      const top = Math.max(hi, r.baseline || 0, lastAvg ? lastAvg.value : 0) * 1.08 || 1, at = v => v / top;
      const cmp = !lastAvg || !lowerBetter.has(r.key) ? "" : last.value < lastAvg.value ? "better" : last.value > lastAvg.value ? "worse" : "";
      return { lo: at(lo), hi: at(hi), last: at(last.value), avg: lastAvg ? at(lastAvg.value) : null, base: r.baseline != null ? at(r.baseline) : null, cmp,
        spark: cols.map((day, i) => { const v = r.values.find(x => x.day === day); return v && v.value != null ? { day, x: cols.length > 1 ? i / (cols.length - 1) : 0.5, y: at(v.value) } : null; }).filter(Boolean),
        now: show(r, last.value), day: last.day, avgText: lastAvg ? show(fine, lastAvg.value) : "–",
        t: `${r.name}: ${show(r, last.value)} on Day ${last.day}`,
        b: [`Every Day between ${show(r, lo)} and ${show(r, hi)}${lastAvg ? `, average so far ${show(fine, lastAvg.value)}` : ""}${r.baseline != null ? `; the kit with a person driving every step: ${show(r, r.baseline)}` : "; no kit figure to compare"}.`
          + (cmp ? ` The last Day was ${cmp} than the average.` : "")] };
    };
    const rows = all.filter(has).map(r => {
      // The average so far is drawn on the same scale, so the scale must reach it too.
      const vals = r.values.filter(v => v.value != null), avgs = (r.average || []).map((a, i) => ({ a, day: (r.values[i] || {}).day })).filter(x => x.a != null);
      const max = Math.max(...vals.map(v => v.value), ...avgs.map(x => x.a), r.baseline || 0) || 1;
      // An average of whole counts is rarely whole: it keeps one decimal where the day's own figure has none.
      const fine = { ...r, decimals: Math.max(1, r.decimals || 0) };
      const avg = avgs.map(x => ({ day: x.day, value: x.a, text: show(fine, x.a), y: x.a / max })), lastAvg = avg[avg.length - 1];
      const noun = { "pull requests": "pull request", days: "Day" }[r.average_over];
      const cells = cols.map(day => {
        const v = r.values.find(x => x.day === day);
        if (!v || v.value == null) return { day, text: "·", h: 0, over: false, t: `${r.name} · Day ${day}`,
          b: [v && v.text ? v.text : day === current ? `Day ${day} is in progress: it is counted at its close.` : `Not counted for Day ${day}.`] };
        const over = r.baseline != null && v.value > r.baseline;
        return { day, value: v.value, text: show(r, v.value), h: v.value ? Math.max(0.06, v.value / max) : 0.03, over,
          t: `${r.name} · Day ${day}: ${show(r, v.value)}` + (r.baseline != null ? `${over ? ", above" : ", within"} the baseline of ${show(r, r.baseline)}` : ""), b: [v.text || ""] };
      });
      // The cost row's count changed at Day 7 (outside work counted until then): the row says so, and graph 8's columns by Day have the split.
      return { key: r.key, name: r.name, foot: r.key === "cost" ? "Days 1 to 6 count every pull request merged since the last count, outside work included; from Day 7 on, each Day counts its own only. The two halves of the row do not compare; graph 8, with a column for each Day, has the split." : null,
        cells, line: r.baseline != null ? r.baseline / max : null, base: r.baseline != null ? show(r, r.baseline) : "",
        over: cells.filter(c => c.over).length, n: vals.length, last: vals[vals.length - 1],
        note: r.baseline != null ? `kit's baseline: ${show(r, r.baseline)}` : `no baseline${YARD_HINT[r.key] ? `; ${YARD_HINT[r.key]}` : ""}`, show: v => show(r, v),
        avg, avgNote: lastAvg ? `average so far: ${lastAvg.text}${noun ? ` over every ${noun}` : ""}` : "", bullet: bullet(r, vals, lastAvg, fine) };
    });
    const waiting = all.filter(r => !has(r)).map(r => ({ name: r.name, why: (((r.values || []).filter(v => v.text).pop() || {}).text || "nothing is counted yet").replace(/^none(?: yet)?[:,]\s*/i, "") }));
    const based = rows.filter(r => r.line != null);
    return { cols, rows: rows.map(({ show: _, last: __, ...r }) => r), waiting,
      read: { t: !rows.length ? "No yardstick is counted yet" : based.length ? "Above the kit's baseline " + based.map((r, i) => `${i ? "and " : ""}on ${r.over} of ${plural(r.n, "Day", "Days")} for ${r.key}`).join(", ")
          : `${plural(rows.length, "yardstick", "yardsticks")}, counted at each Day's close`,
        b: [based.map(r => `${r.name}: ${r.show(r.last.value)} on Day ${r.last.day}, against ${r.base} with a person driving every step.`).join(" ")
          + ((Y.problems || []).length ? ` ${plural(Y.problems.length, "cell", "cells")} could not be read.` : "")].filter(s => s.trim()) },
      table: { head: ["Yardstick", "Kit's baseline", ...cols.map(d => `Day ${d}`), "Average so far"], rows: rows.map(r => [r.name, r.base, ...r.cells.map(c => c.value == null ? "" : c.text), r.avgNote]) } };
  }

  /* Graph 1: how far to the next stop. One column per merge, then the tracks of the open day that are specified and
     not merged, then the days the plan has no spec for yet, which cannot be drawn. */
  function lookGraph() {
    const L = DATA.look_ahead || {}, R = DATA.rows || [], C = L.columns || [], P = L.pending || null, ledger = L.hand_offs || [];
    const order = DATA.order || [], stop = now.stop_after != null ? now.stop_after : null, last = C[C.length - 1] || {};
    const ceil = (n, step) => Math.max(step, Math.ceil(n / step) * step);
    // The tracks, then the close, in the order the day runs them; each adds its promises to the running total.
    let run = last.built || 0;
    const ahead = P ? [...(P.tracks || []).map(t => ({ label: t.track, ids: t.ids || [], close: false })),
      { label: "close", ids: P.at_close || [], close: true }].map(a => { run += a.ids.length; return { ...a, day: P.day, built: run }; }) : [];
    const pMax = ceil(Math.max(0, ...C.map(c => c.written || 0), ...C.map(c => c.built || 0), ...ahead.map(a => a.built)), 20);
    const hMax = ceil(Math.max(0, ...C.map(c => c.open_numbered || 0)), 6);
    const written = last.written || 0, built = last.built || 0;
    const merges = C.map((c, i) => {
      const r = R[i] || {}, placed = PLACED[i] || {}, kind = placed.kind || "other", day = placed.own || 0, got = c.got || [], open = c.open_numbered || 0;
      const moved = i ? (c.written || 0) - (C[i - 1].written || 0) : 0;
      const says = [moved > 0 ? `Its spec wrote ${plural(moved, "promise", "promises")}.` : moved < 0 ? `Its spec dropped ${plural(-moved, "promise", "promises")}.` : "",
        got.length ? `Built ${got.join(", ")}.` : "Built no promise.", `${c.built || 0} of ${c.written || 0} built after it.`,
        `${plural(open, "hand-off", "hand-offs")} open after it.`].filter(Boolean).join(" ");
      return { pr: c.pr, kind, day, at: placed.at || 0, built: c.built || 0, written: c.written || 0, open, got, yb: 1 - (c.built || 0) / pMax, yw: 1 - (c.written || 0) / pMax, h: open / hMax,
        t: `${c.pr ? `Pull request #${c.pr}` : "The first commit"} · ${KINDS[kind]} · ${placed.whose}`, b: [r.title, says] };
    });
    const aheadOut = ahead.map(a => ({ label: a.label, close: a.close, ids: a.ids, day: a.day, built: a.built, yb: 1 - a.built / pMax,
      t: a.close ? `Day ${P.day}'s close · specified, not merged` : `Day ${P.day} track ${a.label} · specified, not merged`,
      b: [a.close ? "The close ticks each promise with its evidence and leaves the hand-offs for the Days after."
        : a.ids.length ? `Would build ${a.ids.join(", ")}.` : "Builds no promise of its own.", `${a.built} of ${written} built after it.`] }));
    // Days after today with no spec, up to the stop: the plan cannot draw their size, and the hand-offs that wait for them say so.
    const at = order.indexOf(current), have = new Set(days.map(d => d.day));
    const unknown = (at < 0 ? [] : order.slice(at + 1)).filter(d => !have.has(d) && (stop == null || d <= stop)).map(day => {
      const waiting = ledger.filter(x => x.closed == null && x.id && (x.to || []).includes(day)), waits = waiting.length;
      return { day, waits, ids: waiting.map(x => x.id), t: `Day ${day} · no spec yet`,
        b: ["Its size cannot be drawn until its spec is written.", waits ? `${plural(waits, "numbered hand-off waits", "numbered hand-offs wait")} for it (${waiting.map(x => x.id).join(", ")}).` : ""].filter(Boolean) };
    });
    const bands = [];
    merges.forEach(m => { const b = bands[bands.length - 1]; if (b && b.day === m.at) b.n++; else bands.push({ day: m.at, n: 1 }); });
    if (aheadOut.length) { const b = bands[bands.length - 1]; if (b && b.day === P.day) b.n += aheadOut.length; else bands.push({ day: P.day, n: aheadOut.length }); }
    const nKind = k => merges.filter(m => m.kind === k).length;
    const left = aheadOut.length ? aheadOut[aheadOut.length - 1].built - built : 0;
    const parts = [left > 0 ? plural(left, "promise", "promises") : "", ...unknown.map(u => `Day ${u.day}`)].filter(Boolean);
    // Written and not built, and no track or close ahead builds it: a closed Day left it (Day 8's unticked box). The readout names them.
    const gotIds = new Set(C.flatMap(c => c.got || [])), aheadIds = new Set(ahead.flatMap(a => a.ids));
    const closedDays = new Set(days.filter(finished).map(d => d.day));
    const never = (DATA.criteria_index || []).filter(c => c && c.id && closedDays.has(c.day) && !gotIds.has(c.id) && !aheadIds.has(c.id)).map(c => c.id);
    const unbuilt = never.length;
    const tracks = P ? (P.tracks || []) : [];
    const b = [P ? (tracks.length ? `Day ${P.day} has ${plural(tracks.length, "track left", "tracks left")} (${tracks.map(t => `${t.track}: ${(t.ids || []).length}`).join(", ")}) and its close.`
        : `Day ${P.day} has only its close left.`) : "",
      unbuilt ? `${plural(unbuilt, "promise", "promises")} written on a closed Day ${unbuilt === 1 ? "was" : "were"} never built, and nothing ahead builds ${unbuilt === 1 ? "it" : "them"} (${never.join(", ")}).` : "",
      ...unknown.map(u => `Day ${u.day} has no spec, so its size cannot be drawn.` + (u.waits ? ` ${plural(u.waits, "numbered hand-off waits", "numbered hand-offs wait")} for it (${u.ids.join(", ")}).` : "")),
      stop != null ? `After Day ${stop} the plan stops for the maintainer. What comes after is not specified, so the graph ends there and gives no percentage of the whole plan.` : ""].filter(Boolean);
    // The ladder starts at the project's own count when the driver's count holds steps; Level 2 is drawn when its count is in.
    const DR = DATA.driver_runs || {}, steps = DR.steps, L2 = DR.level_2 || {};
    const counted2 = typeof L2.run === "number" && typeof L2.of === "number";
    // Each level card says who holds the wheel: `who` pairs a person ("maintainer" or "driver") with what they do.
    const lv0 = { lv: "Level 0", name: "The maintainer starts each step and merges", who: [["maintainer", "starts"], ["maintainer", "merges"]] };
    const lv1 = { lv: "Level 1", name: "The driver starts each step", who: [["driver", "starts"], ["maintainer", "merges"]] };
    const lv2 = { lv: "Level 2", name: "The driver merges", who: [["driver", "starts"], ["driver", "merges"]], need: "15 pull requests in a row with no change asked." };
    const rung2 = counted2 ? { ...lv2, cls: "", state: `${L2.run} of ${L2.of} in a row`, run: L2.run, of: L2.of } : { ...lv2, cls: "wait", state: "Not counted yet" };
    const rung3 = { lv: "Level 3", name: "Phases chain", who: [["driver", "runs whole phases"]], need: "One whole phase at level 2 with no escape.",
      cls: "wait", state: counted2 ? "Waits on level 2" : "Not counted yet" };
    const ladder = Array.isArray(steps) && steps.length ? [
      { ...lv0, cls: "", state: "Passed at the Day 8 trial" },
      { ...lv1, cls: "now", state: `Where the trial's project is: ${plural(steps.length, "step", "steps")} run` },
      rung2, rung3]
      : [{ ...lv0, cls: "now", state: "Where the project is" }, { ...lv1, cls: "", state: "Enters at the Day 8 trial" }, rung2, rung3];
    const ticks = [], every = pMax > 120 ? 40 : 20;
    for (let t = 0; t <= pMax; t += every) ticks.push({ label: String(t), y: 1 - t / pMax });
    return { merges, ahead: aheadOut, unknown, stop, pMax, hMax, ticks, bands, barTicks: [{ label: String(hMax / 2), h: 0.5 }, { label: String(hMax), h: 1 }],
      key: [["pt spec", `Spec merge ${nKind("spec")}`], ["pt code", `Code merge ${nKind("code")}`], ["pt close", `A Day's close ${nKind("close")}`],
        ["pt other", `Other (tooling, dashboard) ${nKind("other")}`], ["sw built", "Promises built"], ["sw written", "Promises written"],
        ["sw handoff", "Hand-offs open"], ["pt todo", "Specified, not merged"], ["sw unknown", "Not specified yet"]],
      say: `One column per merge, ${merges.length} in all, oldest on the left. The dot is the number of promises built once that merge landed; the dashed line above it is the number written. The bar under it is the numbered hand-offs still open. Right of today, the outlined dots are tracks that are specified and not merged. The first column is the first commit, before any pull request.`,
      ladder,
      read: !C.length ? { t: "Nothing is merged yet", b: [] }
        : { t: `${built} of ${written} promises built` + (parts.length ? ` · ${andList(parts)}${stop != null ? " before the stop" : " still to come"}` : "")
          + (unbuilt ? ` · ${unbuilt} never built` : ""), b },
      table: { head: ["Merge", "Kind", "Day", "Built", "Written", "Hand-offs open"],
        rows: [...merges.map(m => [m.pr ? `#${m.pr}` : "start", KINDS[m.kind], m.day || "", m.built, m.written, m.open]),
          ...aheadOut.map(a => [a.close ? "close" : `track ${a.label}`, "not merged", a.day, a.built, written, ""])] } };
  }

  // "Needs attention": what is open is counted once, in Python (spec_drift_views.needs_attention), and this only puts
  // it into words. A line of many ids shows the first few and folds the rest; a line names the graphs that draw it by
  // their titles; a chip is its graph's own figure. Data without the key (a page built before the rule) draws no panel.
  function attention() {
    const N = DATA.needs_attention;
    if (!N || !Array.isArray(N.lines)) return null;
    const count = N.count || 0, cap = s => s.charAt(0).toUpperCase() + s.slice(1);
    const line = l => {
      const ids = (l.ids || []).map(x => String(x.id)), few = ids.length > NEEDS_FEW + 1 ? NEEDS_FEW : ids.length;
      const day = ids.length === 1 && l.ids[0].day != null ? ` · Day ${l.ids[0].day}` : "";
      return { mark: l.mark, ids: ids.slice(0, few).join(" ") + day, more: ids.slice(few), text: l.text || "",
        at: (l.graphs || []).map(g => ({ id: g, title: NEEDS_TITLES[g] || g })) };
    };
    const section = g => ({ key: g.key, mark: NEEDS_GROUP_MARK[g.key], n: g.n, name: g.name, sub: g.sub || "", title: `${cap(g.name)} · ${g.n}`,
      lines: N.lines.filter(l => l.group === g.key).map(line) });
    const ends = new Set((((DATA.meta || {}).where || {}).rows || []).map(r => (r.days || [])[(r.days || []).length - 1]));
    const name = d => d.day == null ? "no Day" : `Day ${d.day}`;
    const days = (N.days || []).map(d => ({ day: d.day, label: d.day == null ? "no Day" : String(d.day), n: d.n, end: d.day != null && ends.has(d.day),
      marks: (d.marks || []).map(k => ({ mark: k.mark, tip: `${k.id}: ${NEEDS_MARKS[k.mark] || k.mark}` })) }));
    const on = days.filter(d => d.n).map(d => `${d.n} on ${name(d)}`), rest = days.reduce((s, d) => s + d.marks.length, 0) - count;
    const folded = (N.folded || []).filter(f => f.n).map(section);
    return { count,
      head: (count ? `${count} ${count === 1 ? "needs" : "need"} a decision or a fix` : "Nothing needs a decision or a fix"),
      at: N.last_pr ? `, at pull request #${N.last_pr}` : "",
      below: folded.map(f => ({ mark: f.mark, text: `${f.n} ${f.name}` })),
      days, daysSay: "The marks under the Day each belongs to." + (on.length ? ` Of the ${count} that ${count === 1 ? "needs" : "need"} a decision or a fix: ${andList(on)}.` : "")
        + (rest > 0 ? ` ${cap(plural(rest, "mark is", "marks are"))} of what is folded below.` : ""),
      groups: (N.groups || []).map(section), folded,
      unread: (N.unread || []).map(u => `${u.text} (${u.n})`),
      chips: Object.fromEntries(Object.entries(N.chips || {}).map(([g, cs]) => [g, cs.map(c => ({ mark: c.mark, n: c.n, name: c.name, text: `${c.n} ${c.name}` }))])) };
  }

  // Graph 10: one date on the clock. The sessions (sessions.json on the dashboard-data branch) are stamped with the offset of the
  // machine that recorded them, so the clock is the maintainer's and not the reader's; GitHub's times are UTC and
  // are moved to that offset. A stretch that crosses 05:00, where a date ends, is clipped to each date it touches.
  const LANES = [["main", "Main session"], ["implementer", "Implementer"], ["auditors", "Auditors"], ["other", "Other subagents"]];
  const laneOf = a => a === "main" || a === "implementer" ? a : /-auditor$|^defect-rater$/.test(a) ? "auditors" : "other";
  const offsetOf = s => { const m = /(Z|[+-]\d\d:\d\d)$/.exec(s || ""); return !m || m[1] === "Z" ? 0 : (m[1][0] === "-" ? -1 : 1) * (+m[1].slice(1, 3) * 60 + +m[1].slice(4, 6)); };
  const hm = m => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(Math.floor(m % 60)).padStart(2, "0")}`;
  const span = m => { const r = Math.round(m); return r >= 60 ? `${Math.floor(r / 60)} h ${r % 60} min` : plural(Math.max(1, r), "minute", "minutes"); };
  // What a session waited on inside a busy stretch (tooling/token-usage.py's RUN_KINDS): its key, its legend and its words in a sentence.
  const RUNS = [["tests", "waiting on tests", "tests"], ["checks", "waiting on GitHub's checks", "GitHub's checks"], ["other", "waiting on another command", "other commands"]];
  function clockGraph() {
    const C = DATA.clock || {}, S = (C.sessions || []).filter(s => s.from && s.to), PRS = (C.prs || []).filter(p => p.opened);
    const none = { head: ["Lane", "What", "From", "To", "Minutes"], rows: [] };
    // The driver's runs: the sessions it started, the merges it saw and its parks. Its times are UTC and are moved to the
    // sessions' clock like the pull requests' are; a park's step is the one whose park names its issue, for its Day.
    const DR = DATA.driver_runs || {}, DSTEPS = DR.steps || null, DPARKS = DR.parks || null, DCOUNT = DR.counted || null;
    const DSESS = (DSTEPS || []).flatMap(s => (s.sessions || []).filter(x => x.start).map(x => ({ x, s })));
    const DMERGES = (DSTEPS || []).filter(s => s.merged), stepOfPark = i => (DSTEPS || []).find(s => (s.parks || []).some(p => p.issue === i.number));
    if (!S.length && !PRS.length && !DSESS.length && !DMERGES.length && !(DPARKS || []).length) return { empty: "no session, pull request or check times are recorded yet. The maintainer's sessions count their transcripts into `sessions.json` on the dashboard-data branch (`dashboard/build/publish-counts.py`); the pull requests' and checks' times come from GitHub.",
      dates: [], at: -1, hours: [], read: { t: "No times are recorded yet.", b: [] }, table: none };
    const counts = new Map();
    S.forEach(s => counts.set(offsetOf(s.from), (counts.get(offsetOf(s.from)) || 0) + 1));
    const zone = S.length ? [...counts.entries()].sort((a, b) => b[1] - a[1])[0][0] : 0;
    const zoneText = zone ? `UTC${zone > 0 ? "+" : "−"}${hm(Math.abs(zone))}` : "UTC";
    // A working date runs from 05:00 to 05:00 local time, so work after midnight stays on the evening it belongs to: a moment's
    // date is the local date of the moment five hours earlier. Minutes on the clock count from the date's 05:00.
    const dateOf = s => new Date(Date.parse(s) + (zone - 300) * 60000).toISOString().slice(0, 10);
    const dayStart = date => Date.parse(`${date}T05:00:00Z`) - zone * 60000;
    const wall = m => hm((m + 300) % 1440);
    // An interval on one date, in minutes from its 05:00, or null when it misses the date.
    const clip = (date, a, b) => { const t0 = dayStart(date), x = (Date.parse(a) - t0) / 60000, y = (Date.parse(b) - t0) / 60000; return y < 0 || x > 1440 || isNaN(x) || isNaN(y) ? null : [Math.max(0, x), Math.min(1440, Math.max(y, x))]; };
    // A pull request not merged yet has no end: its bar runs to the date's end.
    const OPEN_TO = "9999-12-31T23:59:59Z";
    const dates = [...new Set([...S.map(s => dateOf(s.from)), ...PRS.flatMap(p => [p.opened, p.merged || p.closed].filter(Boolean).map(dateOf)),
      ...DSESS.map(({ x }) => dateOf(x.start)), ...DMERGES.map(s => dateOf(s.merged)), ...(DPARKS || []).flatMap(i => [i.opened, i.closed || DCOUNT]).filter(Boolean).map(dateOf)])].sort();
    const laneKeys = LANES.filter(([k]) => k !== "other" || S.some(s => laneOf(s.agent) === "other"));
    const bar = (cls, [a, b], t, b2, day) => ({ x: a / 14.4, w: (b - a) / 14.4, cls, t, b: b2, days: day ? [day] : [], mins: b - a, from: wall(a), to: wall(b) });
    // Bars of one lane that overlap go on sub-rows: the first row free when the bar starts, three rows at most, and the third
    // takes the rest, so every bar stays drawn and hoverable. A wait is drawn on its session's row (stackLane).
    const stack = bars => { const ends = []; [...bars].sort((u, v) => u.x - v.x).forEach(b => { let r = ends.findIndex(e => e <= b.x + 1e-9);
      if (r < 0) r = Math.min(ends.length, 2); ends[r] = r < ends.length ? Math.max(ends[r], b.x + b.w) : b.x + b.w; b.row = r; }); return bars; };
    const stackLane = (bars, waits) => { stack(bars); waits.forEach(w => { const own = bars.find(b => b.src === w.src); w.row = own ? own.row : 0; }); return [...bars, ...waits]; };
    const prKind = p => p.kind in KINDS && p.kind !== "origin" ? p.kind : "other";
    // A pull request's checks: the stretches its workflow runs were running in, so the time between two pushes is in none
    // of them. Data written before the stretches were kept has only the first start and the last end.
    const spansOf = ch => ch.spans && ch.spans.length ? ch.spans : [[ch.start, ch.end, ch.failed]];
    const whole = ([a, b]) => (Date.parse(b) - Date.parse(a)) / 60000, kindOf = r => (RUNS.find(k => k[0] === r[2]) || RUNS[2])[0];
    // A run GitHub cancelled, or one still queued long after the merge, never passed: say so rather than "all passed".
    const runsSay = ch => { const runs = `${plural(ch.runs, "workflow run", "workflow runs")}${ch.pushes ? ` over ${plural(ch.pushes, "push", "pushes")}` : ""}`;
      if (!ch.cancelled && !ch.unfinished) return `${runs}${ch.failed ? `, ${ch.failed} of them failed.` : ", all passed."}`;
      const passed = Math.max(0, ch.runs - (ch.failed || 0) - (ch.cancelled || 0) - (ch.unfinished || 0));
      return `${runs}: ${andList([passed ? `${passed} passed` : "", ch.failed ? `${ch.failed} failed` : "", ch.cancelled ? `${ch.cancelled} cancelled` : "",
        ch.unfinished ? `${ch.unfinished} never finished` : ""].filter(Boolean))}.`; };
    const ACT_BY = new Map(((DATA.actogram || {}).dates || []).map(x => [x.date, x]));
    const out = dates.map(date => {
      const days = new Set(), lanes = [], busy = [], rows = [];
      // The minute of this date the sessions are counted up to: all of it, none of it, or part of it.
      const upTo = countedMs == null ? 1440 : Math.max(0, Math.min(1440, (countedMs - dayStart(date)) / 60000));
      const unseen = upTo <= 0 ? "not counted yet" : upTo < 1440 ? `nothing recorded up to ${wall(upTo)}` : "nothing recorded";
      const add = (name, bars, sub, busyFor) => { lanes.push({ name, sub, bars, busyFor }); bars.forEach(b => { b.days.forEach(d => days.add(d)); rows.push([name, b.what || b.t.split(" · ")[0], b.from, b.to, Math.round(b.mins)]); }); return bars; };
      // The date's figures, counted in Python (dashboard/build/pipeline/counts/spec_drift_views.py, actogram); without them the sentences that need them are left out.
      const F = ACT_BY.get(date) || null, ran = F ? F.ran : null, who = s => s.agent === "main" ? "Main session" : s.agent;
      let counted = false;  // a stretch written before the waits were counted has no `ran`: the date then says nothing about them
      laneKeys.forEach(([k, name]) => {
        const mine = S.filter(s => laneOf(s.agent) === k).map(s => ({ s, c: clip(date, s.from, s.to) })).filter(x => x.c);
        // What a stretch waited on, for the part of it on this date.
        const part = (s, c) => { const all = (Date.parse(s.to) - Date.parse(s.from)) / 60000; return all > 0 ? (c[1] - c[0]) / all : 1; };
        // A wait of a minute or more has its own times and is cut to the date; only the rest of `ran`, the shorter waits, is shared by the part of the stretch on it.
        const bars = mine.map(({ s, c }) => { const mins = RUNS.map(([kind]) => { const long = (s.runs || []).filter(r => kindOf(r) === kind);
            return sum(long, r => { const x = clip(date, r[0], r[1]); return x ? x[1] - x[0] : 0; }) + Math.max(0, ((s.ran || {})[kind] || 0) / 60 - sum(long, whole)) * part(s, c); }), all = sum(mins);
          return { ...bar("busy", c, `${who(s)} · busy ${wall(c[0])} to ${wall(c[1])}`, [`${plural(s.replies, "reply", "replies")}, with no gap longer than 5 minutes.`
            + (all >= 1 ? ` ${span(all)} of it waiting on commands it ran: ${andList(RUNS.map(([, , word], i) => mins[i] >= 1 ? `${span(mins[i])} on ${word}` : "").filter(Boolean))}.` : "")], s.day), ran: mins, counted: Boolean(s.ran || s.runs), src: s }; });
        const waits = mine.flatMap(({ s }) => (s.runs || []).map(([a, b, kind]) => { const c = clip(date, a, b), run = RUNS.find(r => r[0] === kind) || RUNS[2];
          return c && { ...bar(`run ${run[0]}`, c, `${who(s)} · ${run[1]} ${wall(c[0])} to ${wall(c[1])}`, [`${span(c[1] - c[0])} inside a busy stretch: the session had run a command and was waiting for it to finish.`], s.day), what: `${who(s)}, ${run[1]}`, src: s }; }).filter(Boolean));
        busy.push(...bars);
        counted = counted || bars.some(b => b.counted);
        // A lane's busy minutes (two of its sessions at once counted once) and its waits are counted in Python (actogram).
        const mins = F && bars.length ? F.lanes[k] : null, wait = F && bars.length ? F.waits[k] : null;
        add(name, stackLane(bars, waits), !bars.length ? unseen : mins == null ? "busy"
          : `busy ${span(mins)}${wait >= 1 ? `, ${span(wait)} of it waiting on commands` : ""}`, mins != null ? span(mins) : "");
      });
      // A pull request is drawn from its opening to its merge, to its close without a merge, or to the date's end while it is still open.
      const open = PRS.map(p => { const c = clip(date, p.opened, p.merged || p.closed || OPEN_TO); if (!c) return null; const ch = p.checks, at = wall(c[0]), to = wall(c[1]),
        earlier = c[0] === 0 && Date.parse(p.opened) < dayStart(date) ? ", opened on an earlier date" : "";
        return { ...bar(prKind(p), c, `Pull request #${p.number} · ${p.branch} · ${p.merged ? `open ${at} to ${to}` : p.closed ? `closed without merging ${at} to ${to}` : `still open from ${at}`}`,
          [p.merged ? `Open for ${span(whole([p.opened, p.merged]))} before it merged${earlier}.` : p.closed ? `Open for ${span(whole([p.opened, p.closed]))} before it was closed without merging${earlier}.`
            : `Still open: not merged or closed yet${earlier}.`, ch ? `Its checks were running for ${span(sum(spansOf(ch), whole))}: ${runsSay(ch)}` : "No check is recorded for it."], p.day),
          pr: p.number, state: p.merged ? "merged" : p.closed ? "closed" : "open" }; }).filter(Boolean);
      const stillOpen = open.filter(b => b.state === "open").length, unmerged = open.filter(b => b.state === "closed").length;
      add("Pull request open", stack(open), open.length ? `${plural(open.length, "pull request", "pull requests")}, ${span(sum(open, b => b.mins))} in all${stillOpen ? `, ${stillOpen} still open` : ""}${unmerged ? `, ${unmerged} closed without merging` : ""}` : "none open");
      const checks = PRS.flatMap(p => !p.checks ? [] : spansOf(p.checks).map(([a, b, failed]) => { const c = clip(date, a, b);
        return c && { ...bar(failed ? "failed" : "ok", c, `Checks on pull request #${p.number} · ${wall(c[0])} to ${wall(c[1])}`, [`On this pull request in all: ${runsSay(p.checks)}`], p.day), pr: p.number }; }).filter(Boolean));
      busy.push(...checks);
      const checked = new Set(checks.map(b => b.pr)), red = new Set(checks.filter(b => b.cls === "failed").map(b => b.pr));
      // The date's pull requests with no check run on it are named, so a reader does not take the lane for all of them.
      const unchecked = open.map(b => b.pr).filter(n => !checked.has(n));
      add("Checks running", stack(checks), checks.length ? `on ${plural(checked.size, "pull request", "pull requests")}, running for ${span(covered(checks.map(b => [b.x * 14.4, b.x * 14.4 + b.mins])))}, ${red.size} with a failure${unchecked.length ? `; none on ${unchecked.map(n => `#${n}`).join(", ")}` : ""}` : "none");
      const merged = PRS.filter(p => p.merged && dateOf(p.merged) === date).map(p => ({ p, wait: (Date.parse(p.merged) - Date.parse(p.opened)) / 60000 }));
      const merges = merged.map(({ p, wait }) => { const at = (Date.parse(p.merged) - dayStart(date)) / 60000; return bar("merge", [at, at], `Merged pull request #${p.number} · at ${wall(at)}`, [`The maintainer merged it ${span(wait)} after it opened.`], p.day); });
      add("Maintainer merges", merges, plural(merges.length, "merge", "merges"));
      // The driver's lanes come first and are not busy time: a mark for each session it started, each merge it saw and each
      // crashed session (the run log does not say when it was on or off, so no lane shows that), and its parks as bars.
      const minuteOf = t => (Date.parse(t) - dayStart(date)) / 60000, sessionsOn = DSESS.filter(({ x }) => dateOf(x.start) === date);
      const acts = [...sessionsOn.map(({ x, s }) => bar("act", [minuteOf(x.start), minuteOf(x.start)], `The driver started a session · ${wall(minuteOf(x.start))}`, [s.step], s.day)),
        ...DMERGES.filter(s => dateOf(s.merged) === date).map(s => bar("act", [minuteOf(s.merged), minuteOf(s.merged)], `The driver saw pull request ${s.pr != null ? `#${s.pr}` : "a pull request"} merged · ${wall(minuteOf(s.merged))}`, [s.step], s.day))];
      const crashes = sessionsOn.filter(({ x }) => x.crashed).map(({ x, s }) => bar("crash", [minuteOf(x.start), minuteOf(x.start)], `A session crashed · started ${wall(minuteOf(x.start))}`, ["The run log has no end for it."], s.day));
      const parks = (DPARKS || []).map(i => { const end = i.closed || DCOUNT, c = end ? clip(date, i.opened, end) : null;
        return c && bar("park", c, `Parked · ${wall(c[0])} to ${wall(c[1])}`, [i.closed ? `Waited ${span((Date.parse(i.closed) - Date.parse(i.opened)) / 60000)}: ${i.title}` : `Still waiting at the count: ${i.title}`], (stepOfPark(i) || {}).day); }).filter(Boolean);
      // A date with no driver step and no park has neither lane: the readout says so instead. A missing park list keeps its lane.
      const quiet = DSTEPS && DPARKS && !acts.length && !crashes.length && !parks.length;
      const drv = DSTEPS && !quiet ? [{ name: "Driver", sub: acts.length || crashes.length ? `${plural(acts.length, "act", "acts")}, ${plural(crashes.length, "crashed session", "crashed sessions")}` : unseen, bars: [...acts, ...crashes] },
        { name: "Parked for the maintainer", sub: !DPARKS ? "the parked issues could not be read" : parks.length ? `${plural(parks.length, "park", "parks")}, ${span(sum(parks, b => b.mins))} in all` : "none", bars: stack(parks) }] : [];
      drv.forEach(l => l.bars.forEach(b => { b.days.forEach(d => days.add(d)); rows.push([l.name, b.what || b.t.split(" · ")[0], b.from, b.to, Math.round(b.mins)]); }));
      lanes.unshift(...drv);
      const driverSay = quiet ? "The driver started no step and nothing was parked on this date." : DSTEPS && (sessionsOn.length || parks.length) ? `The driver started ${plural(sessionsOn.length, "session", "sessions")} and waited ${parks.length ? `${span(sum(parks, b => b.mins))} on ${plural(parks.length, "park", "parks")}` : "on no park"}.` : "";
      // What the date says as a whole: the merges and the typical wait, who was busy how long, the longest stretch with nothing running, the longest waits.
      const median = F ? F.median : null, sessionBars = busy.some(b => b.cls === "busy");
      const was = lanes.filter(l => l.busyFor).map((l, i) => `${i ? "the " : "The "}${lower(l.name)} ${i ? "" : "was busy "}for ${l.busyFor}`);
      const waited = !counted || !ran ? "" : sum(ran) < 1 ? "None of that was a wait on a command of a minute or more."
        : `Of that, the sessions waited ${span(sum(ran))} on commands they had run: ${andList(RUNS.map(([, , word], i) => ran[i] >= 1 ? `${span(ran[i])} on ${word}` : "").filter(Boolean))}.${ran[1] >= 1 ? " The wait on GitHub's checks is drawn again under Checks running." : ""}`;
      const idle = busy.map(b => [b.x * 14.4, b.x * 14.4 + b.mins]).sort((a, b) => a[0] - b[0]).reduce((acc, [a, b]) => { if (acc.end != null && a - acc.end > acc.gap && a <= upTo) { acc.gap = a - acc.end; acc.from = acc.end; acc.to = a; } acc.end = acc.end == null ? b : Math.max(acc.end, b); return acc; }, { end: null, gap: 0 });
      const longest = merged.sort((a, b) => b.wait - a.wait).slice(0, 3);
      const read = { t: F ? `${shortDate(date)}: ${plural(F.merged, "pull request", "pull requests")} merged${median != null ? `, half of them open for ${span(median)} or less` : ""}` : shortDate(date),
        b: [days.size ? `Work of ${daySpan([...days].sort((a, b) => a - b))}.` : "", was.length ? `${andList(was)}.` : sessionBars ? "" : upTo <= 0 ? `The sessions of this date are not counted yet: the count ends at ${countedSay}.` : "No session was recorded on this date.", was.length ? waited : "", driverSay,
          upTo > 0 && upTo < 1440 ? `The sessions are counted up to ${wall(upTo)}: after that, only GitHub's pull requests and checks are in.` : "",
          idle.gap >= 60 ? `Nothing ran from ${wall(idle.from)} to ${wall(idle.to)}.` : "", longest.length ? `The longest ${longest.length === 1 ? "wait" : "waits"} for a merge: ${andList(longest.map(m => `#${m.p.number} (${span(m.wait)})`))}.` : "",
          `Times are on the clock of the machine that recorded the sessions (${zoneText}).`].filter(Boolean) };
      const fig = F && { lanes: F.lanes, waits: F.waits, ran: F.ran, merged: F.merged, median: F.median };
      return { date, label: shortDate(date), days: [...days].sort((a, b) => a - b), lanes, read, table: { head: none.head, rows }, fig };
    });
    const at = out.length - 1;
    return { dates: out, at, zone: zoneText, runs: RUNS.map(([k, text]) => [k, text]), hours: [6, 9, 12, 15, 18, 21, 0, 3].map(hh => ({ t: hm(hh * 60), x: ((hh * 60 - 300 + 1440) % 1440) / 14.4 })), read: out[at].read, table: out[at].table, driver: DSTEPS !== null };
  }

  // The plan graph: one stripe per commitment of plan.md (specs/plan/promises.json), one row per Day, a mark where a
  // criterion of that Day names the commitment in its Plan: line (Days 1 to 10: the backfill). Nothing here is a reader's.
  function planGraph() {
    const PL = DATA.plan;
    if (!PL || !(PL.commitments || []).length) return { empty: "this project keeps no `specs/plan/promises.json`, so no criterion can name what the plan commits to.",
      read: { t: "Not measured yet", b: [] }, table: { head: [], rows: [] } };
    // Only criteria in force count: one a later criterion replaced no longer names anything (tooling/gates/plan-links.py reads the same).
    const gone = new Set(PL.replaced || []), links = PL.links || {};
    const crit = (DATA.criteria_index || []).filter(c => c && c.id in links && !gone.has(c.id));
    const closedTo = Math.max(0, ...days.filter(finished).map(d => d.day));
    const kindOf = c => { const l = links[c.id]; return l.some(p => p[0] === "P") ? "first" : l.length ? "added" : c.tag === "hold" ? "guard" : "unplanned"; };
    const KIND = { first: "names a commitment of the plan as approved", added: "names only commitments added later", unplanned: "new work, Plan: none", guard: "safety check, Plan: none" };
    const by = {}; crit.forEach(c => links[c.id].forEach(p => (by[p] = by[p] || []).push(c)));
    const shade = n => n >= 7 ? 4 : n >= 4 ? 3 : n >= 2 ? 2 : n ? 1 : 0;
    const said = c => `${c.id} ${plain(c.plain || c.claim || "")}`;
    const byDay = list => [...new Set(list.map(c => c.day))].sort((a, b) => a - b).map(d => `Day ${d}: ${list.filter(c => c.day === d).map(c => c.id).join(", ")}`);
    const cols = PL.commitments.map(p => {
      const served = by[p.id] || [], n = served.length, due = !p.rule && p.owner_day != null && p.owner_day <= closedTo && !n;
      const state = p.rule ? "a rule about people, which no test can check" : due ? `due by Day ${p.owner_day}, and no criterion names it`
        : n ? plural(n, "criterion names it", "criteria name it") : p.owner_day != null ? `owned by Day ${p.owner_day}, not reached yet` : "no criterion names it";
      return { arm: p.id[0] === "P" ? "p" : "n", key: p.id, section: p.section, shade: shade(n), n, rule: p.rule, due, change: p.change,
        days: [...new Set(served.map(c => c.day))],
        is: { due, none: !n && !p.rule, single: n === 1, changed: !!p.change },
        t: `${p.id} · ${p.short}`, b: [`${p.section} · ${p.change ? `the plan ${p.change === "reworded" ? "reworded" : "later changed"} it` : p.id[0] === "P" ? "as approved" : "added by a later plan change"} · ${state}.`,
          p.text, ...byDay(served), ...served.map(said)] };
    });
    const off = crit.filter(c => !links[c.id].length).sort((a, b) => a.day - b.day || a.id.localeCompare(b.id, "en", { numeric: true }))
      .map(c => ({ arm: "o", key: c.id, kind: kindOf(c), days: [c.day], is: {}, t: `${c.id} · ${KIND[kindOf(c)]}`,
        b: [`Day ${c.day}, tagged ${c.tag}. Its Plan: line names no commitment${kindOf(c) === "guard" ? ": it checks that earlier work still holds" : ": work the plan does not ask for"}.`, plain(c.plain || c.claim || "")] }));
    const all = [...cols, ...off], at = new Map(all.map((c, i) => [c.key, i]));
    const groups = arm => all.reduce((g, c, i) => { if (c.arm !== arm) return g; const last = g[g.length - 1];
      if (last && last.label === c.section) last.to = i; else g.push({ label: c.section, from: i, to: i }); return g; }, []);
    const after = new Set((PL.rewrites || []).map(r => r.after_day));
    const dayList = [...new Set(crit.map(c => c.day))].sort((a, b) => a - b);
    const rows = dayList.map(d => {
      const mine = crit.filter(c => c.day === d), k = s => mine.filter(c => kindOf(c) === s).length;
      const marks = [];
      mine.forEach(c => { const l = links[c.id];
        if (!l.length) marks.push({ i: at.get(c.id), cls: kindOf(c) });
        l.forEach(p => at.has(p) && marks.push({ i: at.get(p), cls: p[0] === "P" ? "first" : "added" })); });
      const counts = { first: k("first"), added: k("added"), unplanned: k("unplanned"), guard: k("guard") };
      return { day: d, n: mine.length, counts, marks, rewrite: after.has(d),
        read: { t: `Day ${d} · ${plural(mine.length, "criterion", "criteria")}`, b: [`${counts.first} name a commitment of the plan as approved, ${counts.added} only commitments added later, ${counts.unplanned} are new work the plan does not ask for, ${counts.guard} are safety checks.`,
          after.has(d) ? "The plan was rewritten after this Day's spec merged: the Days below wrote against the new plan." : ""].filter(Boolean) } };
    });
    const P0 = cols.filter(c => c.arm === "p"), N0 = cols.filter(c => c.arm === "n");
    const filters = [["due", "Should be covered by now, is not"], ["none", "No criterion yet"], ["single", "Held by a single criterion"], ["changed", "Rewritten by the plan later"]]
      .map(([key, label]) => ({ key, label, n: cols.filter(c => c.is[key]).length }));
    const served = list => list.filter(c => c.n).length, quotes = PL.quotes || 0;
    const read = { t: `${served(P0)} of ${P0.length} commitments of the approved plan and ${served(N0)} of ${N0.length} added later are named by a criterion`,
      b: [`${plural(crit.length, "criterion in force", "criteria in force")} over ${plural(dayList.length, "Day", "Days")}; ${plural(off.length, "names", "name")} no commitment${gone.size ? `; ${plural(gone.size, "criterion a later one replaced is", "criteria later ones replaced are")} not counted` : ""}. ${filters[0].n ? `${plural(filters[0].n, "commitment is", "commitments are")} due by a closed Day and named by no criterion in force.` : "Every commitment due by a closed Day is named."}`,
        `${comma(quotes)} quotes, each found word for word in its commitment by \`tooling/gates/plan-links.py\` on every pull request.`,
        (PL.unlined || []).length ? `${plural(PL.unlined.length, "criterion has", "criteria have")} no Plan: line yet and ${PL.unlined.length === 1 ? "is" : "are"} not drawn: ${PL.unlined.join(", ")}.` : ""].filter(Boolean) };
    const ladder = { days: dayList, rows: cols.map(c => ({ key: c.key, name: c.t, cells: dayList.map(d => (by[c.key] || []).filter(x => x.day === d).length), c })) };
    // What the two drawings read, in the by-script mockup's own shapes: the commitments by arm, every criterion with
    // its links and their quotes, the rows a rewrite sits above, and why each unnamed commitment is unnamed.
    const quoteOf = PL.said || {}, cut = s => s.length > 220 ? `${s.slice(0, 219)}…` : s;
    const toP = p => ({ id: p.id, short: p.short, sec: p.section, promise: p.text, status: p.change || "kept", note: p.note || "" });
    const un = {};
    PL.commitments.forEach(p => { if ((by[p.id] || []).length) return;
      const owner = p.owner_day;
      un[p.id] = p.rule ? { kind: "standing", when: "" } : owner != null && owner <= closedTo ? { kind: "due", when: `Day ${owner}` }
        : owner != null ? { kind: "later", when: `Day ${owner}` } : null;
      if (!un[p.id]) delete un[p.id]; });
    const chart = { days: dayList, quotes,
      ref: PL.commitments.filter(p => p.id[0] === "P").map(toP), added: PL.commitments.filter(p => p.id[0] !== "P").map(toP),
      C: crit.map(c => ({ id: c.id, day: c.day, tag: c.tag, what: cut(plain(c.plain || c.claim || "")),
        kind: { first: "ref", added: "later" }[kindOf(c)] || kindOf(c), links: links[c.id].map((p, k) => ({ p, quote: (quoteOf[c.id] || [])[k] || "" })) })),
      rw: [...after].map(a => dayList.findIndex(d => d > a)).filter(i => i > 0).sort((a, b) => a - b), un };
    return { chart, say:`One stripe per commitment of \`plan.md\`, in the plan's order, those added later chapter by chapter, and one row per Day: a mark means a criterion of that Day names the commitment under it in its Plan: line.`,
      all, arms: [["p", `The plan as approved · ${P0.length}`], ["n", `Added later · ${N0.length}`], ["o", `Criteria no commitment asks for · ${off.length}`]].filter(([a]) => all.some(c => c.arm === a)),
      sections: groups("p"), added_sections: groups("n"), rows, filters, quotes, read, ladder,
      table: { head: ["Commitment", "Section", "Owner Day", "Criteria", "Days", "State"],
        rows: cols.map(c => [c.t, c.section, c.rule ? "rule about people" : PL.commitments[at.get(c.key)].owner_day ?? "", c.n, c.days.sort((a, b) => a - b).join(", "), c.b[0].split(" · ").pop().replace(/\.$/, "")]) } };
  }

  /* The merge graph: counted in dashboard/build/pipeline/counts/spec_drift_views.py (merge_graph), drawn by mergeDraw as it stands. */
  /* "Where we are" as a ring, and graph 1 as the plan being read: counted in dashboard/build/pipeline/counts/spec_drift_views.py (where_ring, reading);
     the reading carries what dashboard-reconcile.py holds it to, the look-ahead's own ledger and last column. */
  function whrGraph() {
    const W = DATA.where_ring, mean = (DATA.score || {}).days_mean;
    return W && (W.slots || []).length ? Object.assign({}, W, { days_mean: typeof mean === "number" ? mean : null }) : { empty: (W && W.empty) || "plan.md lists no phase with its Days, so there is no plan to draw as a ring." };
  }
  function rdgGraph() {
    const R = DATA.reading, L = DATA.look_ahead || {}, C = L.columns || [], last = C[C.length - 1] || {};
    if (!R || !(R.m || []).length) return { empty: (R && R.empty) || "nothing is merged yet, so there is no strand to read." };
    // its row of old problems back, from Python's counts (learning): per Day the repeats before any fix, and past a fix
    // caught at a gate or not; null, and the error if there is one, when nothing is counted
    const B = DATA.learning, ok = B && !B.error && (B.days || []).length;
    const back = ok ? B.days.map(d => ({ day: d.day, n: d.n, defects: d.defects || 0, before: (d.before || []).length, gated: (d.gated || []).length,
      leaked: (d.leaked || []).length, fixes: d.fixes || [] })) : null;
    const back_total = ok ? { repeats: Array.isArray(B.repeats) ? B.repeats.length : B.repeats || 0, past_fix: B.past_fix || 0, gated: B.past_gated || 0,
      leaked: B.past_leaked || 0, defects: sum(B.days, d => d.defects || 0) } : null;
    return Object.assign({}, R, { ledger: { n: (L.hand_offs || []).length, open: last.open || 0, numbered: last.open_numbered || 0 },
      back, back_total, back_error: B && B.error ? String(B.error) : null });
  }
  /* Graph 2 as a gel, and graphs 3 to 5 as proteins: counted in dashboard/build/pipeline/counts/spec_drift_views.py (gel, protein). */
  function gelGraph() {
    const G = DATA.gel;
    return G && (G.panels || []).length ? G : { empty: (G && G.empty) || "no yardstick is counted yet, so there is no gel to run." };
  }
  function prtGraph() {
    const P = DATA.protein, Q = (safe(quality) || {}).abilities || {};
    if (!P || !(P.chains || []).length) return { empty: (P && P.empty) || "no criterion is on record yet, so there is no chain to fold." };
    return Object.assign({}, P, { chains: P.chains.map(c => Object.assign({}, c, { parts: c.key in Q ? Q[c.key].parts : null })) });
  }
  /* Graph 7 as proofreading: counted in dashboard/build/pipeline/counts/spec_drift_views.py (proofreading); `empty` with the data branch or its
     gates.json missing, where the stream is not drawn. */
  function prfGraph() {
    const P = DATA.proofreading;
    return P && (P.gates || []).length ? P : { empty: "no defect is counted yet, so there is no stream to draw." };
  }
  /* Graph 7's other view, one Day opened: counted in dashboard/build/pipeline/counts/spec_drift_views.py (one_day); here the words each mark is
     read out with. A defect no step can take stands in an arc of its own, and so does one caught after the Day. */
  function oneGraph() {
    const O = DATA.one_day;
    if (!O || !(O.days || []).length) return { empty: "no Day has a spec yet, so there is no Day to open." };
    const n = (k, one, many) => `${comma(k)} ${k === 1 ? one : many || one + "s"}`, list = a => a.filter(Boolean);
    const rewrites = Object.fromEntries((Array.isArray(DATA.criteria_index) ? DATA.criteria_index : []).map(c => [c.id, c.replaces || []]));
    const WHAT = { audit: "The auditors read the Day's spec against the code, before any work.",
      none: `These lines name who found the defect, not the step it was caught at. A Defect line names its step from Day ${O.from_day}.`,
      after: "Caught after the Day closed, by the dashboard or by a later Day's review." };
    const days = O.days.map(day => {
      const T = day.totals || {};
      const steps = (day.steps || []).map(s => Object.assign({}, s, { prs: s.prs || [], title: plain(s.title),
        subs: (s.subs || []).map(k => ({ key: k, label: (ONE_SUB[k] || [k])[0], long: (ONE_SUB[k] || [k, k])[1], short: (ONE_SUB[k] || [])[2] || null })) }));
      const real = new Set(steps.map(s => s.key));
      const defects = (day.defects || []).map(f => Object.assign({}, f, { step: f.step === "after" ? "after" : real.has(f.step) ? f.step : "none" }));
      const criteria = (day.criteria || []).map(c => Object.assign({}, c, { step: real.has(c.step) ? c.step : "none" }));
      const extra = (key, name) => steps.push({ key, name, kind: key, prs: [], date: null, title: "", subs: [] });
      if (defects.some(f => f.step === "none") || criteria.some(c => c.step === "none")) extra("none", "Step not recorded");
      if (defects.some(f => f.step === "after")) extra("after", "After the Day");
      const specs = steps.filter(s => s.kind === "spec").length, by = Object.fromEntries(steps.map(s => [s.key, s]));
      steps.forEach(s => {
        const mine = defects.filter(f => f.step === s.key), crit = criteria.filter(c => c.step === s.key), again = mine.filter(f => f.same).length;
        const split = s.subs.map(u => [mine.filter(f => f.sub === u.key).length, u.long]).filter(([k]) => k).map(([k, l]) => `${k} at ${l}`);
        const pending = ["spec", "code", "close"].includes(s.kind) && !s.prs.length;
        s.the = s.kind === "audit" ? "the audit" : s.kind === "close" ? "the close" : s.kind === "spec" ? (specs > 1 ? s.name.toLowerCase() : "the spec change") : s.name;
        s.short = s.kind === "code" ? s.key : s.kind === "spec" ? `Spec${s.key.slice(4) ? ` ${s.key.slice(4)}` : ""}` : s.kind === "none" ? "No step" : s.kind === "after" ? "After" : s.name;
        s.caught = mine.length;
        s.note = mine.length ? `${mine.length} caught` : pending ? (finished(day) ? "no pull request" : "not started") : s.kind === "none" ? "" : "none caught";
        s.head = list([s.name, s.prs.map(p => `#${p}`).join(", "), s.date && shortDate(s.date)]).join(" · ");
        s.lines = list([(s.kind === "none" && !mine.length ? "No track and no pull request names these promises." : WHAT[s.kind]) || s.title
            || (pending ? (finished(day) ? "No pull request: the Day closed without one." : "Not started: no pull request yet.") : ""),
          s.kind === "none" ? (mine.length ? `${n(mine.length, "defect")} of this Day with no step to stand at.` : "")
            : mine.length ? `${n(mine.length, "defect")} caught ${s.kind === "after" ? "after the Day" : "here"}${split.length ? `: ${split.join(", ")}` : ""}.`
              : pending ? "" : "No defect was caught at this step.",
          again ? `${again} of them ${again === 1 ? "repeats" : "repeat"} an earlier defect.` : "",
          crit.length ? `${n(crit.length, "promise")} of the spec ${s.kind === "none" ? "that no track or pull request names" : pending ? "to build here" : "built here"}, ${crit.filter(c => c.state === "proven").length} proved: ${crit.map(c => c.id).join(", ")}.` : ""]);
      });
      defects.forEach(f => {
        const s = by[f.step], u = s.subs.find(q => q.key === f.sub), placed = s.kind !== "none" && s.kind !== "after";
        f.sub = u ? u.key : null;
        f.mark = CAUSES.includes(f.cause) ? f.cause : "other";
        f.head = `${f.id} · ${s.kind === "none" ? "step not recorded" : s.kind === "after" ? "caught after the Day" : `caught at ${u && u.key !== s.kind ? `${u.long} of ${s.the}` : s.the}`} · found by ${f.found}`;
        f.lines = list([`Cause: ${f.cause}${f.same ? ` · it repeats ${f.same}` : ""}`, placed && f.by === "found" ? "Placed by who found it: its line names no step." : "", plain(f.text)]);
      });
      criteria.forEach(c => {
        c.rewrites = rewrites[c.id] || [];
        c.head = `${c.id} · ${c.tag} · ${PRT_SAYS[c.state] || c.state}`;
        c.lines = list([c.rewrites.length ? `It rewrites ${c.rewrites.join(", ")}.` : "", c.back ? "It stopped holding once, and holds again." : "", plain(c.quote)]);
      });
      const agents = (day.agents || []).map(a => Object.assign({}, a, { covers: a.covers || [],
        head: `${a.name} · ${n(a.replies, "reply", "replies")} · ${money(a.cost)} over the whole Day`,
        lines: [`${String(a.does).charAt(0).toUpperCase()}${String(a.does).slice(1)}.`, (a.covers || []).length
          ? "The band marks the steps this agent works on by its role. Its replies and dollars are not split by step."
          : "It has no band: its role belongs to no one step of a Day."] }));
      const dates = [...new Set(steps.map(s => s.date).filter(Boolean))].sort();
      const when = !dates.length ? "not started" : dates.length === 1 ? shortDate(dates[0]) : `${shortDate(dates[0])} to ${shortDate(dates[dates.length - 1])}`;
      const proved = criteria.filter(c => c.state === "proven").length, count = k => defects.filter(f => f.step === k).length;
      const merged = k => steps.filter(s => s.kind === k && s.prs.length), todo = k => steps.filter(s => s.kind === k && !s.prs.length).length;
      const specPrs = merged("spec").reduce((a, s) => a + s.prs.length, 0), coming = list([todo("code") && n(todo("code"), "track"), todo("close") && "the close"]).join(" and ");
      const figs = [
        [String(T.prs || 0), T.prs === 1 ? "pull request merged" : "pull requests merged",
          list([list([specPrs && n(specPrs, "spec change"), merged("code").length && n(merged("code").length, "track"), merged("close").length && "the close"]).join(", "), coming && `${coming} ${finished(day) ? "with no pull request" : "still to come"}`]).join("; ")],
        [String(defects.length), defects.length === 1 ? "defect caught" : "defects caught",
          list([`${count("audit")} by the audit, before any code`, merged("close").length && `${count("close")} at the close`, count("none") && `${count("none")} at no recorded step`, count("after") && `${count("after")} after the Day`]).join("; ")],
        [String(proved), proved === 1 ? "promise proved" : "promises proved", `of ${criteria.length} in the spec: ${T.new || 0} new, ${T.hold || 0} that already held`],
        [money(T.cost || 0), `across ${n(agents.length, "kind")} of session`, "API list prices, not a bill"]].map(([num, what, sub]) => ({ num, what, sub }));
      return { day: day.day, title: plain(day.title), open: !finished(day), when, steps, defects, criteria, agents, figs,
        centre: [`Day ${day.day}`, when, `${defects.length} caught · ${proved} proved`],
        start: { head: list([`Day ${day.day}`, dates.length && when, !finished(day) && (dates.length ? "still open" : "not started")]).join(" · "),
          lines: [`${n(T.prs || 0, "pull request")}, ${n(defects.length, "defect")} caught, ${n(proved, "promise")} proved, ${money(T.cost || 0)} at list price.`, "Point at a step, a dot, a band or a square."] } };
    });
    return { head: O.head, last_pr: O.last_pr, generated: O.generated, from_day: O.from_day, pick: days.some(d => d.day === current) ? current : days[days.length - 1].day, days };
  }
  /* Graph 8 as an energy budget and graph 9 as growth rings: counted in dashboard/build/pipeline/counts/spec_drift_views.py (budget, rings).
     The budget is `empty` with the data branch or its token-usage.json missing, where no bead is drawn. */
  function atpGraph() {
    const B = DATA.budget;
    return B ? B : { empty: "no token counts yet, so there is no bead to draw." };
  }
  function rngGraph() {
    const R = DATA.rings;
    return R && R.drawn ? R : { empty: "no Day has merged work yet, so there is no ring to draw." };
  }
  // The actogram: every date on one clock, counted in Python (actogram); with the sessions missing it draws nothing.
  function actGraph() {
    const A = DATA.actogram;
    if (A && A.missing) return { empty: A.missing };
    return A && (A.dates || []).some(x => x.segs.length) ? A : { empty: "no session is recorded yet, so there is no date to draw." };
  }
  // Graph 11's steps, counted in Python (reflex); with the run log or the data branch missing it draws nothing.
  function rfxGraph() {
    const R = DATA.reflex;
    if (!R) return { empty: "the driver's run log is not counted for this project yet, so no step is drawn." };
    if (R.missing) return { empty: R.missing };
    return (R.rows || []).length ? R : { empty: "the driver has started no step yet, so there is no step to list." };
  }
  function mrgGraph() {
    const G = DATA.merge_graph;
    return G && (G.crit || []).length ? G : { empty: "no criterion is on record yet, so no merge can be drawn against one." };
  }
  /* Graph 6's other view, the promises rewritten: every line, node and count is spec_drift_views.rewrites'; this words
     them. A line is a promise in force and every wording it replaced; its main chain is the longest way back. A
     planned release (a list of frozen files written again) is the build's too: `released`, counted in `releases`. */
  function rewGraph() {
    const W = DATA.rewrites;
    if (!W || !(W.lines || []).length) return { empty: "no promise has been replaced yet, so there is no rewrite to draw." };
    const n = (k, one, many) => `${comma(k)} ${k === 1 ? one : many || one + "s"}`, S = W.stats || {};
    const LONG = { proven: "holds, and a break on purpose proved its test", unproven: "holds; its test was never seen to fail",
      building: "written, not built yet", skipped: "the replay cannot run this check", open: "left unticked" };
    const SHORT = { proven: "proved", unproven: "never seen to fail", building: "not built yet", skipped: "the replay cannot run", open: "left unticked" };
    const said = s => LONG[s] || s;
    const states = S.states || {}, order = ["proven", "unproven", "building", ...Object.keys(states).filter(s => !["proven", "unproven", "building"].includes(s))];
    const other = (S.lines || 0) - (S.multi || 0);
    const top = W.lines[0], L = W.releases || {};
    const figs = [
      [S.replaced, S.replaced === 1 ? "promise replaced" : "promises replaced", "each by a later Day's wording"],
      [S.lines, `${S.lines === 1 ? "promise" : "promises"} in force that replaced ${S.replaced === 1 ? "it" : "them"}`,
        order.filter(s => states[s]).map(s => `${comma(states[s])} ${SHORT[s] || s}`).join(", ")],
      [S.multi, "rewritten more than once", !other ? "every line more than once" : !S.multi ? (other === 1 ? "it changed once" : "every line changed once")
        : other === 1 ? "the other one changed once" : `the other ${comma(other)} changed once`],
      [S.longest, S.longest === 1 ? "rewrite on the longest line" : "rewrites on the longest line", `it ends at ${top.sink}`],
      ...(L.replaced ? [[L.replaced, L.replaced === 1 ? "planned release of a frozen file" : "planned releases of a frozen file",
        `counted apart: the list ending at ${L.sink} was written again ${n(L.longest, "time")}`]] : [])]
      .map(([num, what, sub]) => ({ num: String(num || 0), what, sub }));
    const lines = W.lines.map(ln => {
      const nodes = ln.nodes || [], by = Object.fromEntries(nodes.map(x => [x.id, x]));
      const label = id => (by[id] || { label: id }).label, off = nodes.filter(x => !x.main);
      // a wording is released when every line from it is a planned release
      const rel = ln.released || [], out = id => (ln.edges || []).filter(e => e[0] === id);
      const gone = id => out(id).length > 0 && out(id).every(e => rel.some(r => r[0] === e[0] && r[1] === e[1]));
      const who = x => (x.by || []).map(id => by[id] && !by[id].short ? `${label(id)} on Day ${by[id].day}` : label(id)).join(", ");
      return Object.assign({}, ln, {
        head: `${label(ln.sink)} · in force since Day ${ln.day} · ${[ln.rewrites || !ln.releases ? `rewritten ${n(ln.rewrites, "time")}` : "", ln.releases ? n(ln.releases, "planned release") : ""].filter(Boolean).join(", ")}`,
        say: [`Its line: ${(ln.main || []).map(id => by[id] && !by[id].short ? `${label(id)} (Day ${by[id].day})` : label(id)).join(" → ")}.`
          + (off.length ? ` Folded in on the way: ${off.map(x => x.label).join(", ")}.` : ""),
          ...(rel.length ? [`Planned releases on it: ${comma(rel.length)}. Each is a list of frozen files, written again by a later Day.`] : []),
          `Today: ${said(ln.state)}.`, plain(ln.text)],
        nodes: nodes.map(x => Object.assign({}, x, {
          release: gone(x.id),
          head: x.short ? `${x.label} · written between Days ${Math.floor(x.day)} and ${Math.ceil(x.day)}, in a short spec` : `${x.label} · written on Day ${x.day}`,
          say: [x.id === ln.sink ? `In force today: ${said(x.state)}.`
            : gone(x.id) ? `A planned release, by ${who(x)}: both wordings are a list of files frozen at a commit, and the later one is that list written again.`
            : `Replaced by ${who(x)}.`, plain(x.text)] })) });
    });
    // the whole Day holding the most wordings, the earliest on a tie; a short spec's wordings are no Day's
    const held = {};
    W.lines.forEach(ln => (ln.nodes || []).filter(x => !x.short).forEach(x => { held[x.day] = (held[x.day] || 0) + 1; }));
    const most = Object.keys(held).map(Number).sort((a, b) => held[b] - held[a] || a - b)[0];
    return { head: W.head, last_pr: W.last_pr, generated: W.generated, days: W.days || [], lines, stats: S, figs,
      start: { head: `${n(S.replaced || 0, "promise")} replaced, on ${n(S.lines || 0, "line")}`,
        say: [`The longest line ends at ${top.sink}: ${n(top.n, "wording")}, rewritten ${n(top.rewrites, "time")}.`,
          ...(L.replaced ? [`Counted apart and drawn dashed: ${n(L.replaced, "planned release")} of a frozen file.`] : []),
          "Point at a line for its history, or at a mark for that wording."] },
      note: most == null ? "A Day's arc is as long as the wordings it holds." : `A Day's arc is as long as the wordings it holds. Day ${most} holds the most: ${held[most]}.` };
  }

  /* The cell: graph 7's One Day ring's Days in the shape cellEngine reads, its steps and defects as one_day has them
     (what cellPlace takes), with what the cell draws beside them: each Day's heat and the guards' refusals, the
     promises spliced out and what replaced them, the hand-offs, each fix at its check and the agents' challenge tests
     (the `cell` key, spec_drift_view_cell), and the files at each station. Null with no Day to open. */
  function cellGraph() {
    const O = DATA.one_day;
    if (!O || !(O.days || []).length) return null;
    const round2 = x => Math.round((Number(x) || 0) * 100) / 100, phase = {};
    (((DATA.meta || {}).where || {}).rows || []).forEach(r => (r.days || []).forEach(d => { phase[d] = r.phase; }));
    const days = O.days.map(D => {
      const T = D.totals || {};
      return { d: D.day, title: D.title, status: D.status, phase: D.day in phase ? phase[D.day] : null,
        tot: Object.fromEntries(["prs", "new", "hold", "ticked", "cost", "replies", "defects", "after"].map(k => [k, T[k] || 0])),
        steps: D.steps || [], crit: (D.criteria || []).map(c => [c.id, c.tag, c.state, c.step, c.quote]), defects: D.defects || [],
        ag: (D.agents || []).map(a => [a.agent, a.name, a.does, a.replies, round2(a.cost)]) };
    });
    // a refusal carries a date, not a Day: it belongs to the Day that spent the most on its date, the first seen on a tie
    const heat = {}, spent = {}, dayOf = {};
    (DATA.tokens || []).forEach(r => {
      if (r.part_day == null) return;
      heat[r.part_day] = (heat[r.part_day] || 0) + (r.cost_past_150k || 0);
      const per = spent[r.date] = spent[r.date] || new Map();
      per.set(r.part_day, (per.get(r.part_day) || 0) + (r.cost || 0));
    });
    Object.entries(spent).forEach(([date, per]) => per.forEach((cost, day) => { if (!(date in dayOf) || cost > per.get(dayOf[date])) dayOf[date] = day; }));
    const guards = {}, guardTotal = {};
    let guardNone = 0;
    (DATA.refusals || []).forEach(r => {
      guardTotal[r.guard] = (guardTotal[r.guard] || 0) + r.refused;
      const day = dayOf[r.date];
      if (day == null) { guardNone += r.refused; return; }
      const g = guards[day] = guards[day] || {};
      g[r.guard] = (g[r.guard] || 0) + r.refused;
    });
    const succ = {}, pred = {}, has = (list, x) => list.some(y => y[0] === x[0] && y[1] === x[1]);
    ((DATA.rewrites || {}).lines || []).forEach(line => {
      const ds = Object.fromEntries((line.nodes || []).map(n => [n.id, n.day]));
      (line.nodes || []).forEach(n => (n.by || []).forEach(b => {
        const s = [b, b in ds ? ds[b] : null], p = [n.id, n.day];
        if (!has(succ[n.id] = succ[n.id] || [], s)) succ[n.id].push(s);
        if (!has(pred[b] = pred[b] || [], p)) pred[b].push(p);
      }));
    });
    const bio = { heat: Object.fromEntries(Object.entries(heat).map(([k, v]) => [k, round2(v)])), guards, guard_total: guardTotal, guard_none: guardNone,
      succ, pred, signals: (DATA.hand_offs || []).map(x => ({ to: x.to, picked: !!x.picked, source: x.source, text: x.text })) };
    // a fix stands at the check the cell's key gives it, or at none
    const L = DATA.learning || {}, K = DATA.cell || {}, at = K.fix_station || {}, past = {};
    const fixes = (L.fixes || []).map(f => ({ pr: f.pr, title: f.title, from_day: f.from_day, stn: at[f.pr] || null, stops: f.stops || [], before: f.before,
      after: f.after, after_ids: f.after_ids || [], gated: (f.gated || []).length, leaked: (f.leaked || []).length, rate_before: f.rate_before,
      rate_after: f.rate_after, verdict: f.verdict, days_since: f.days_since, days_before: f.days_before, merged: f.merged }));
    (L.days || []).forEach(D => { (D.gated || []).forEach(i => { past[i] = "gated"; }); (D.leaked || []).forEach(i => { past[i] = "leaked"; }); });
    const learn = { fixes, past, wait: L.wait || 0, cards: K.cards || {},
      totals: { repeats: L.repeats || 0, past_fix: L.past_fix || 0, gated: L.past_gated || 0, leaked: L.past_leaked || 0, defects: K.total || 0 } };
    // the files by the cell's station, longest first; a group at no station of the cell under `none`
    const F = DATA.file_map || {}, list = F.files || [], files = {}, ability = {};
    (F.groups || []).forEach((g, i) => {
      const st = CELL_STATION[g.at] || "none", names = list.filter(f => f[3] === i).sort((a, b) => b[1] - a[1]);
      (files[st] = files[st] || []).push({ label: g.label, what: g.what, n: g.files, lines: g.lines, files: names.map(f => [f[0], f[1]]) });
    });
    ((DATA.protein || {}).chains || []).forEach(c => (c.cells || []).forEach(x => (ability[x.id] = ability[x.id] || []).push([c.key ? c.name : null, x.state])));
    const cur = (DATA.now || {}).current_day;
    return { days, bio, learn, extra: { files, ability, file_head: F.head || null, file_total: [list.length, F.lines || 0] },
      start: days.some(d => d.d === cur) ? cur : days[days.length - 1].d };
  }

  /* The gene: the plan read down to proved code. Every figure is counted in dashboard/build/pipeline/counts/spec_drift_views.py (gene);
     this only words it and hands the drawing its columns, its labels and what the pointer says. */
  function geneGraph() {
    const G = DATA.gene;
    if (!G || !(G.commitments || []).length) return { empty: "this project keeps no `specs/plan/promises.json`, so nothing reads the plan down to the code.",
      read: { t: "Not measured yet", b: [] }, table: { head: [], rows: [] } };
    const C = G.counts || {}, U = G.untranscribed || {}, Q = G.quoting || {}, total = G.commitments.length, ring = G.ring || G.off || [];
    const K = new Map((DATA.criteria_index || []).map(c => [c.id, c])), part = (C.proved || 0) - G.proved_full;
    const CLASS = {
      proved: ["reach proved code", `a criterion in force names them, and a break on purpose proved its test. For ${G.proved_full} of them that is every criterion that names them; for ${part}, only some`],
      unproved: [C.unproved === 1 ? "reaches code never seen to fail" : "reach code never seen to fail", "the criterion holds, but no break was recorded for it"],
      unreplayable: [C.unreplayable === 1 ? "reaches a check nobody can replay" : "reach a check nobody can replay", "every criterion that names it needs a live run or another computer, which the replay cannot give"],
      repair: [C.repair === 1 ? "reaches a test that needs repair" : "reach a test that needs repair", "its recorded break no longer applies, or its test stopped catching it"],
      fails: [C.fails === 1 ? "reaches code that is broken" : "reach code that is broken", "the last replay found a criterion that names it failing"],
      unbuilt: [C.unbuilt === 1 ? "is named, not built yet" : "are named, not built yet", "its criteria are written in a Day still open, or left unticked"],
      spliced: [C.spliced === 1 ? "is spliced out" : "are spliced out", "only replaced criteria name them, so they stop at the spec"],
      // never transcribed, in three: a rule for people (regulatory), a gene whose Day is still ahead (switched off), and overdue
      regulatory: [U.rule === 1 ? "is regulatory" : "are regulatory", "rules for how people work: they steer the work and never become code, so no criterion is expected"],
      switched: [U.later === 1 ? "is switched off for now" : "are switched off for now", "real genes, not due yet: each turns on when its Day writes the checks"],
      overdue: ["should be on by now", U.due ? overdueSub() : `none: every commitment due by Day ${G.closed_to} was transcribed at least once`]};
    function overdueSub() {
      const by = [...new Set(G.commitments.filter(c => c.sub === "due").map(c => c.settled_by))];
      return by.length === 1 && by[0] != null ? `overdue, all recorded as due by Day ${by[0]}` : "overdue: due by a Day that has closed, and no criterion ever named them";
    }
    const N = { ...C, regulatory: U.rule, switched: U.later, overdue: U.due };
    const ALWAYS = ["proved", "unproved", "unreplayable", "spliced", "regulatory", "switched", "overdue"];
    const figs = Object.keys(CLASS).filter(k => ALWAYS.includes(k) || N[k]).map(k => ({ cls: k, n: N[k] || 0, what: CLASS[k][0], sub: CLASS[k][1] }));
    const WORD = { proven: "holds, and a break on purpose proved its test", unproven: "holds; its test was never seen to fail", skipped: "the replay cannot run this check",
      repair: "its test needs repair (the recorded break no longer applies, or the test stopped catching it)", broken: "not holding at the newest replay",
      building: "written, not built yet", open: "left unticked", unchecked: "not re-checked yet", replaced: "replaced" };
    const REST = { unproven: "never seen to fail", skipped: "the replay cannot run", repair: "needing repair", broken: "broken", building: "not built yet", open: "left unticked", unchecked: "not re-checked yet" };
    const says = { unproved: "Reaches code that holds, but no test for it was ever seen to fail.", unreplayable: "Reaches a check the replay cannot run.",
      repair: "Reaches a test that needs repair.", fails: "Reaches code that is not holding at the newest replay.", unbuilt: "Named, and not built yet." };
    const owed = c => c.settled_by != null ? ` Recorded in specs/plan/overdue.json, to be settled by Day ${c.settled_by}.` : "";
    const reach = c => c.cls === "untranscribed" ? { rule: "Regulatory: a rule for how people work. It steers the work and never becomes code, so no criterion is expected.",
        later: c.owner_day != null ? `Switched off until Day ${c.owner_day}: a real gene with no criterion yet. It turns on when that Day writes its checks.`
          : "Switched off: no Day owns it yet, and no criterion names it.",
        due: `Overdue: due by Day ${c.owner_day}, and no criterion names it.${owed(c)}` }[c.sub]
      : c.cls === "spliced" ? `Spliced out: every criterion that named it was replaced, and the replacement does not name it.${owed(c)}`
      : c.cls !== "proved" ? says[c.cls]
      : c.sub === "full" ? "Reaches code that holds, and a break on purpose proved a test for it."
      : `Reaches code that holds. A break on purpose proved ${(c.tally || {}).proven || 0} of the ${c.cells.length} criteria in force that name it; the rest: ${Object.entries(c.tally || {}).filter(([k]) => k !== "proven").map(([k, n]) => `${n} ${REST[k] || k}`).join(", ")}.`;
    const cols = G.commitments.map(c => ({ ...c, reach: reach(c),
      tip: [["t", `${c.id} · ${c.short}`], c.text && ["", c.text],
        ["q", `Section: ${c.section}${c.rule ? " · regulatory" :c.owner_day != null ? ` · due by Day ${c.owner_day}` : ""}`], ["st", reach(c)],
        c.written.length && ["q", `Named in ${plural(c.written.length, "quote", "quotes")} by ${plural(c.criteria, "criterion", "criteria")}, replaced ones included`],
        c.change && ["q", `${c.change === "changed" ? "The plan later rewrote it." : "Reworded only."} ${c.note || ""}`.trim()]].filter(Boolean) }));
    // what the pointer says of one criterion: the same lines wherever the criterion is drawn, and the quote of the commitment under it
    const crit = Object.fromEntries([...cols.flatMap(c => c.written), ...ring].map(q => {
      const c = K.get(q.id) || {}, S = c.seen || {}, prs = c.prs || [];
      return [q.id, { head: `${q.id} · Day ${q.day}${c.track ? ` · track ${c.track}` : ""} · ${q.tag === "hold" ? "safety check" : "new work"}`, text: c.plain || c.claim || "",
        code: q.gone ? `Code: replaced by ${andList(c.replaced_by || [])}; the replay no longer runs it` : `Code: ${WORD[q.state] || q.state}${S.last ? ` (last replayed at #${S.last})` : ""}`,
        more: [!q.gone && `Names ${plural((c.tests || []).length, "test", "tests")}${prs.length ? `. Evidence in ${prs.map(n => `#${n}`).join(", ")}` : ""}. The replay ran it at ${plural(S.merges || 0, "merge", "merges")}.`,
          ...(S.stops || []).map(s => `At #${s.pr} the replay first reported “${s.state}”, ${s.held ? `and it held again by #${s.held}.` : "and it was not seen holding again."}`)].filter(Boolean) }];
    }));
    // the names down the left of the picture, each with its counts
    const code = [[G.proved_full, "proved in full"], [part, "proved in part"], [C.unproved, "never seen to fail"], [C.unreplayable, "cannot be replayed"],
      [C.repair, "needing repair"], [C.fails, "broken"], [C.unbuilt, "not built yet"]].filter(([n]) => n).map(([n, w]) => `${n} ${w}`);
    const rows = { plan: ["The plan", "the gene", [plural(total, "commitment", "commitments")]],
      written: ["Criteria, as written", "the first transcript", [`${plural(G.quotes, "quote", "quotes")} of the plan`, `in ${plural(Q.criteria || 0, "criterion", "criteria")}`]],
      splice: ["Replacement", "splicing", [`${G.named} named at least once,`, `${C.spliced || 0} ${C.spliced === 1 ? "loses" : "lose"} every criterion`]],
      live: ["Criteria in force", "the mature transcript", [plural(G.live, "commitment", "commitments")]],
      tests: ["Tests and replay", "translation", [`${plural(G.live_quotes, "quote", "quotes")} in force,`, `${plural(Q.not_proved || 0, "criterion", "criteria")} not proved,`, `${Q.came_back || 0} stopped once`]],
      code: ["The code", "the protein", code] };
    // under the picture: where the plan stops short of proved code, a line for each kind, with the commitments it lights
    const them = n => n === 1 ? "it" : "them", by = f => [...cols.reduce((g, c) => { const k = f(c); if (k != null) g.set(k, [...(g.get(k) || []), c]); return g; }, new Map())];
    const cls = k => cols.filter(c => c.cls === k), ids = list => andList(list.map(c => c.id)), one = c => `${c.id}, ${c.short}.`;
    const spliced = cls("spliced"), settle = [...new Set(spliced.map(c => c.settled_by))];
    const weak = q => ["building", "open", "broken", "repair", "unchecked"].includes(q.state);
    const back = [...new Set([...cols.flatMap(c => c.cells), ...ring].filter(q => q.back && !q.gone).map(q => q.id))];
    const finds = [
      ...cols.filter(c => c.cls === "untranscribed" && c.sub === "due").map(c => ({ ids: [c.id], b: one(c),
        text: `Due by Day ${c.owner_day}, and no criterion names it. The gene has it; nothing was ever transcribed.${c.settled_by != null ? ` \`specs/plan/overdue.json\` records it, to be settled by Day ${c.settled_by}.` : ""}` })),
      spliced.length && { ids: spliced.map(c => c.id), b: `${ids(spliced)}.`,
        text: `Spliced out. Every criterion that named ${them(spliced.length)} was replaced by a later one, and the later one does not name ${them(spliced.length)}.`
          + (settle.length === 1 && settle[0] != null ? ` \`specs/plan/overdue.json\` records ${them(spliced.length)}, to be settled by Day ${settle[0]}.` : "") + ` Graph 12 lists ${them(spliced.length)} under "should be covered by now".` },
      ...cls("unreplayable").map(c => ({ ids: [c.id], b: one(c), text: `${c.cells.length === 1 ? "Its only criterion in force is" : "Its criteria in force are"} ${andList(c.cells.map(q => q.id))}, which the replay cannot run.` })),
      ...by(c => c.cls === "unproved" ? c.cells.map(q => q.id).join(" ") : null).map(([k, list]) => ({ ids: list.map(c => c.id), b: `${ids(list)}.`,
        text: k.includes(" ") ? `The criteria in force that name ${them(list.length)} (${andList(k.split(" "))}) hold, but none of their tests was ever seen to fail.`
          : `The only criterion in force that names ${them(list.length)}, ${k}, holds, but its test was never seen to fail.` })),
      ...["repair", "fails", "unbuilt"].flatMap(k => cls(k).map(c => ({ ids: [c.id], b: one(c), text: `${says[k]} Its criteria in force: ${andList(c.cells.map(q => q.id))}.` }))),
      ...[...new Set(cols.filter(c => c.cls === "proved").flatMap(c => c.cells.filter(weak).map(q => q.id)))].map(id => {
        const on = cols.filter(c => c.cls === "proved" && c.cells.some(q => q.id === id)), q = on[0].cells.find(z => z.id === id);
        return { ids: on.map(c => c.id), b: `${id}, on ${ids(on)}.`, text: `Day ${q.day}'s criterion: ${WORD[q.state] || q.state}. ${ids(on)} still ${on.length === 1 ? "reaches" : "reach"} proved code through other criteria.` }; }),
      ...ring.filter(q => !q.gone && weak(q)).map(q => ({ ids: [], b: `${q.id}, on the ring.`, text: `Day ${q.day}'s criterion: ${WORD[q.state] || q.state}. It names no commitment, so no band of the plan shows it.` })),
      part && { ids: cols.filter(c => c.sub === "part").map(c => c.id), b: `${plural(part, "commitment is", "commitments are")} proved in part.`,
        text: `${part === 1 ? "It is" : "Each is"} named by a proved criterion and by at least one that is not. ${part === 1 ? "It is the half bead" : "They are the half beads"}: ${cols.filter(c => c.sub === "part").map(c => c.id).join(", ")}.` },
      back.length && { ids: cols.filter(c => c.cells.some(q => q.back)).map(c => c.id), b: `${back.join(", ")}.`,
        text: `The replay once saw ${back.length === 1 ? "this criterion" : "each of these"} stop holding, or its recorded break stop applying, and ${back.length === 1 ? "it" : "each"} came back. ${back.length === 1 ? "It is" : "They are"} in force and ${back.length === 1 ? "holds" : "hold"} now; the edge is ${back.length === 1 ? "its" : "their"} history.` }].filter(Boolean);
    const rules = cols.filter(c => c.sub === "rule"), later = cols.filter(c => c.sub === "later"), gone = G.criteria - G.in_force;
    const expected = [rules.length && [plural(rules.length, "regulatory region", "regulatory regions"), `: ${ids(rules)}. Like promoters and switches in DNA, they never become protein: they are rules for how people work, which no test can check, and they steer the work without appearing in the product.`],
      later.length && [plural(later.length, "switched-off gene", "switched-off genes"), `, real genes that turn on later, when their Day writes the checks: ${later.map(c => c.owner_day != null ? `${c.id} (Day ${c.owner_day})` : `${c.id} (no Day yet)`).join(", ")}.`],
      gone && [`${gone} of the ${G.criteria} criteria ${gone === 1 ? "was" : "were"} replaced`, " by a later one. Their quotes are the hollow dashes. Most of what they named is still named by another criterion."]].filter(Boolean);
    const bends = [["Named is not done.", " A filled bead means a criterion that names the commitment holds and was proved. It does not mean the whole commitment is delivered."],
      spliced.length && [`The ${spliced.length === 1 ? "one" : spliced.length} spliced out ${spliced.length === 1 ? "is" : "are"} a reading of the \`Plan:\` lines.`, " Nobody has checked yet whether the replacing criteria still cover them in substance."],
      ["A criterion can quote several commitments.", ` ${plural(Q.criteria || 0, "criterion makes", "criteria make")} ${plural(G.quotes, "quote", "quotes")}, so one criterion is drawn once under each commitment it names.`],
      G.changed && ["A cell reads one way; this project does not.", ` When the code shows the plan is wrong, the plan is rewritten. Those are the triangles on the gene: ${plural(G.changed, "commitment", "commitments")} so far, over ${plural(G.rewrites, "plan change", "plan changes")}.`],
      ["No time.", " This is a cross-section at one commit. An edged cell says a criterion once stopped; the pointer says at which merge. When a criterion was written is on graph 12."],
      ["Tests and merges are in the pointer, not in the picture.", " A column is a few pixels wide, so a criterion's tests and the merges it cites show when you point at its cell."]].filter(Boolean);
    const read = { t: `${C.proved || 0} of ${total} commitments reach proved code`,
      b: [G.uncovered.length ? `${plural(G.uncovered.length, "commitment is", "commitments are")} due by Day ${G.closed_to} and named by no criterion in force: ${andList(G.uncovered)}. Graph 12's "should be covered by now" lists the same.`
        : `Every commitment due by Day ${G.closed_to} is named by a criterion in force.`,
        `${plural(G.criteria, "criterion", "criteria")} make ${plural(G.quotes, "quote", "quotes")} of the plan; ${G.in_force} of them are in force and make ${G.live_quotes}.`] };
    // the merges no criterion cites: the merge graph's own list (spec_drift_views.uncited_merges), so the two cannot differ
    const uncited = ((DATA.merge_graph || {}).uncited || []).map(u => ({ pr: u.pr, title: plain(u.title), prod: u.prod }));
    return { figs, cols, ring, off: (G.off || []).length, crit, rows, finds, expected, bends, total, stacks: G.stacks || { written: 0, cells: 0 }, read, uncovered: G.uncovered, uncited,
      table: { head: ["Commitment", "Section", "Reaches", "Criteria as written", "In force, and their state"],
        rows: cols.map(c => [`${c.id} · ${c.short}`, c.section, c.cls === "proved" ? `proved code (${c.sub === "full" ? "in full" : "in part"})` : c.cls === "untranscribed" ? `never transcribed (${{ rule: "regulatory", later: "switched off", due: "overdue" }[c.sub] || c.sub})` : c.cls === "spliced" ? "spliced out" : says[c.cls],
          c.written.map(q => q.id).join(", "), c.cells.map(q => `${q.id} ${q.state}${q.back ? ", came back" : ""}`).join("; ")]) } };
  }

  // The driver's steps are not measured until its run log is counted; a driver that has started no step is counted.
  function notMeasured(yard, clock, plan) {
    const I = DATA.infra || {}, steps = (DATA.driver_runs || {}).steps;
    return [!I.latest && !(I.runs || []).length && ["Infrastructure checks", "no run is recorded, so nothing is drawn."],
      !DATA.deployment && ["The live deployment", "no run is recorded, so nothing is drawn."],
      ...((yard.waiting || []).map(w => [w.name, `${w.why}.`])),
      !steps && ["Whether it runs without a person", "the driver's run log is not counted for this project yet. The maintainer's sessions count the run log beside run-steps.py into `driver-runs.json` on the dashboard-data branch (`dashboard/build/publish-counts.py`)."],
      plan.empty && ["Whether the specs follow the plan", plan.empty],
      clock.empty && ["Where a date's time goes, and who waits for whom", clock.empty]].filter(Boolean);
  }

  // The quality score: dashboard/build/pipeline/counts/spec_drift_score.py computes it from this same data; the page only draws it.
  function quality() {
    const S = DATA.score;
    if (!S || !S.all) return null;
    const view = (x, label) => x && { label, n: Math.round(x.score),
      parts: x.parts.map(p => ({ key: p.key, name: p.name, graph: p.graph, n: Math.round(p.pct), low: p.key === x.low })),
      rows: x.parts.flatMap(p => p.counts.map(c => [p.name, c.name, c.m ? `${c.n} of ${c.m}${c.note ? `, ${c.note}` : ""}` : c.note, Math.round(c.pct)])) };
    // the Days' own scores average apart from the whole, which is counted over all of them at once
    return { all: view(S.all, "the finished Days"), mean: typeof S.days_mean === "number" ? S.days_mean : null,
      days: Object.fromEntries(Object.entries(S.days || {}).map(([d, x]) => [d, view(x, `Day ${d}`)])),
      abilities: Object.fromEntries(Object.entries(S.abilities || {}).filter(([, x]) => x)
        .map(([k, x]) => [k, { n: Math.round(x.score), parts: x.parts.map(p => `${p.name.toLowerCase()} ${Math.round(p.pct)}`).join(" · ") }])) };
  }

  const P = safe(promises), g2 = safe(yardGraph), g10 = safe(clockGraph), g12 = safe(planGraph), gene = safe(geneGraph), mrg = safe(mrgGraph);
  return { head: head(), days: days.map(d => ({ day: d.day, title: plain(d.title), closed: finished(d), active: d.day === current })),
    attention: attention(), yardsticks: safe(() => yardsticks(DATA.gel)), quality: safe(quality), g6: safe(mergeGraph), g7: safe(sieveGraph), g1: safe(lookGraph), g2, g10, g12, gene, mrg, rew: safe(rewGraph), whr: safe(whrGraph), rdg: safe(rdgGraph), gel: safe(gelGraph), prt: safe(prtGraph), prf: safe(prfGraph), one: safe(oneGraph), atp: safe(atpGraph), rng: safe(rngGraph), act: safe(actGraph), rfx: safe(rfxGraph), cell: safe(cellGraph),
    promises: P.error ? { counts: [] } : { counts: COUNTED.map(s => [s, P.n(P.tiles, s)]).filter(c => c[1]), total: P.counted(P.tiles),
      states: Object.fromEntries(Object.keys(STATES).map(s => [s, P.n(P.tiles, s)])) },
    caveats: (DATA.meta || {}).caveats || [], notMeasured: notMeasured(g2, g10, g12) };
}

