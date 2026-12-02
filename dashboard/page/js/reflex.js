/* Graph 11: the figures, the trial for level 2, the table of steps and the folded lists. Every figure, sentence and
   cell is made in Python (spec_drift_views.reflex). The Days are the driven project's, so the page's Day buttons are
   not wired here. */
function rfxDraw(R, get) {
  const $ = id => get("rfx-" + id), L2 = R.level_2, T = (R.tips || {}).l2, bar = $("l2");
  $("figs").replaceChildren(...R.figs.map(f => h("div", null, h("span", { class: "num" }, f.num, f.small ? h("small", null, f.small) : null),
    h("span", { class: "txt" }, h("b", { class: "what" }, f.what), h("span", { class: "sub" }, f.sub)))));
  // the trial for level 2: a box for each pull request the plan asks for in a row, filled up to the run (more fill all)
  if (L2 && L2.of && T) {
    const run = Math.min(L2.run || 0, L2.of);
    bar.replaceChildren(h("span", { class: "boxes", "aria-hidden": "true" }, Array.from({ length: L2.of }, (_, k) => h("i", { class: k < run ? "box run" : "box" }))),
      h("span", { class: "t" }, T.t));
    bar.setAttribute("title", [T.t].concat(T.l || []).join(" "));
    bar.setAttribute("aria-label", T.a);
    bar.hidden = false;
  } else bar.hidden = true;
  // the fold's key names how many the trial asks for, and with no trial no key item
  const ask = L2 && L2.of ? L2.of : null;
  $("l2-of").textContent = ask == null ? "" : String(ask);
  $("l2-k").hidden = ask == null;
  // the table: a row a step, a heavier line where the project's Day changes, a dash for nothing, and a row of totals
  const TB = R.table, num = [0, 3, 4], cell = v => v == null ? h("span", { class: "nil" }, "—") : typeof v === "number" ? comma(v) : v;
  $("steps-n").textContent = TB.summary;
  $("table").setAttribute("aria-label", R.aria);
  $("table").replaceChildren(
    h("thead", null, h("tr", { class: "rfx-head" }, TB.head.map((x, k) => h("th", { scope: "col", class: num.includes(k) ? "r" : null }, x)))),
    h("tbody", null, TB.rows.map(r => h("tr", { class: r.first ? "rfx-row first" : "rfx-row" }, r.cells.map((v, k) =>
      h("td", { class: num.includes(k) ? "r" : null }, k === 7 ? h("span", { class: "end " + r.fin }, v) : cell(v)))))),
    h("tfoot", null, h("tr", { class: "rfx-foot" }, TB.foot.map((v, k) =>
      h("td", { class: k === 2 || k === 3 ? "r" : null, colspan: k === 1 ? 2 : null }, v == null ? null : typeof v === "number" ? comma(v) : v)))));
  $("steps").hidden = false; $("none").hidden = true;
  $("hint").textContent = R.hint;
  $("stamp").textContent = R.stamp.charAt(0).toUpperCase() + R.stamp.slice(1);
  $("finds").replaceChildren(...R.finds.map(([c, b, t]) => h("li", { class: c || null }, h("b", null, b), " ", t)));
  $("bends").replaceChildren(...R.bends.map(([b, t]) => h("li", null, h("b", null, b), " ", t)));
  return bar;
}

/* Graph 11, drawn or not: with no step to list, or a model that failed, the table's fold is hidden and #rfx-none says
   why, and a failure is logged. It returns true when it drew. */
function rfxShow(R, get) {
  const none = text => { get("rfx-steps").hidden = true; get("rfx-none").textContent = text; get("rfx-none").hidden = false; return false; };
  if (R.error) { console.error(`rfx: ${R.error}`); return none(`This graph could not be drawn: ${R.error}`); }
  if (R.empty) return none(`Not measured yet: ${R.empty}`);
  try { rfxDraw(R, get); return true; } catch (e) {
    const why = (e && e.message) || e;
    console.error(`rfx: ${why}`);
    return none(`This graph could not be drawn: ${why}`);
  }
}

