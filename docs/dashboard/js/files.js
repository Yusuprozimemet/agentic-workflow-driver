/* The file map, "Where does each file belong?": every tracked file as one dot under the station of the workflow it
   serves. Placed and laid out in Python (spec_drift_files.file_map) from git's file list and
   docs/dashboard/file-stations.json on every build; this draws the cell, its seven stations and the checks between
   them, then the dots where the model put them. `get` finds an element by its id. Colours are in css/files.css, under #fil. */
// the pill's x (its column's x in spec_drift_files.COLUMNS, less 46), its zone, its name in one or two lines, and what
// it is in the cell in one or two lines
const FIL_STATIONS = [
  [30, "doc", ["The goal"], ["the gene"]], [196, "doc", ["A Day's spec"], ["transcription"]], [368, "doc", ["A promise"], ["the transcript"]],
  [494, "try", ["A test that", "fails first"], ["negative control"]], [662, "try", ["The code, then", "a planted bug"], ["the protein,", "then a knock-out"]],
  [970, "after", ["The Day", "closes"], ["delivered, labelled"]], [1136, "after", ["The re-check"], ["still working?"]]];
// the checks between the stations: each one's x is its column's, and its name and small word go on the second row of words
const FIL_ROW_A = 204, FIL_ROW_B = 234;
const FIL_REGION = { doc: "the nucleus", try: "the cytoplasm", after: "out of the cell, on main" };
function filDraw(F, get) {
  const $ = id => get("fil-" + id), fig = $("fig"), tip = $("tip");
  if (!F || F.empty) {
    $("scroll").replaceChildren(h("p", { class: "load-error" }, "Not measured yet: ", rich((F && F.empty) || "this build has no file list, so there is no file to draw.")));
    return;
  }
  const el = (n, a, txt, parent) => svgEl(fig, n, a, txt, parent), G = F.geo, kinds = F.kinds.map(k => k.key);
  const cnt = (n, one, many) => `${comma(n)} ${n === 1 ? one : many}`, cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  fig.replaceChildren();
  fig.setAttribute("viewBox", `0 ${G.top} 1236 ${G.height}`);
  fig.setAttribute("aria-label", `A cell with seven numbered stations, and every file of the repository hung under the station it serves: ${F.zones.map(z => `${cnt(z.files, "file", "files")} ${z.where}`).join(", ")}; one dot is one file and its area is its line count`);
  // the cell: its wall and membrane, the nucleus with two pores, and the gap the way leaves it by; each as deep as its tallest column
  el("rect", { class: "cellb", x: 6, y: 112, width: 918, height: G.cell_h, rx: 44 });
  el("rect", { class: "mem-c", x: 10.5, y: 116.5, width: 909, height: G.cell_h - 9, rx: 40 });
  el("rect", { class: "nuc", x: 22, y: 130, width: 456, height: G.nuc_h, rx: 40 });
  el("rect", { class: "wipe", x: 912, y: 141, width: 24, height: 82 });
  [157, 179].forEach(cy => el("circle", { class: "pore", cx: 478, cy, r: 3.6 }));
  [["doc", 46, G.nuc_label], ["try", 506, G.cyto_label], ["after", 946, G.after_label]].forEach(([k, x, y]) => {
    const g = el("g", { class: `k-${k}` }), zone = F.zones.find(z => z.key === k);
    el("circle", { class: "sw", cx: x, cy: y, r: 4 }, null, g);
    el("tspan", { class: "t-bio", dx: 8 }, FIL_REGION[k], el("text", { class: "t-reg", x: x + 10, y: y + 4 }, (zone ? zone.name : k).toUpperCase(), g));
  });
  // the improve loop is no station: a dashed line over the cell, from the column its files hang at back to each brief with known cases
  const L = F.loop, loopTo = L ? andList(L.to.flatMap(t => t.agents.map(a => `${a} at ${t.at.split(",")[0]}`))) : "";
  if (L) {
    const top = c => c === "implementer" ? 143 : c === "ci" ? 160 : /^s\d$/.test(c) ? 149 : 158; // where a column's mark begins
    const xs = [L.x, ...L.to.map(t => t.x)], g = el("g", { class: "loop", role: "img", "aria-label": `The improve loop, run only when the maintainer asks: a dashed line back to where each brief with known cases hangs, ${loopTo}` });
    el("path", { class: "loop-line", d: `M${Math.max(...xs)},${L.y} H${Math.min(...xs)}` + L.to.map(t => ` M${t.x},${L.y} V${top(t.col) - 9}`).join("") }, null, g);
    L.to.forEach(t => { const y = top(t.col) - 9; el("polygon", { class: "loop-head", points: `${t.x - 3.6},${y} ${t.x + 3.6},${y} ${t.x},${y + 6.5}` }, null, g); });
    el("circle", { class: "loop-start", cx: L.x, cy: L.y, r: 2.8 }, null, g);
    el("text", { class: "t-g", x: L.x + 9, y: L.y - 2 }, "the improve loop", g);
    el("text", { class: "t-bio", x: L.x + 9, y: L.y + 9.5 }, "feedback, on request", g);
  }
  // the way, left to right, and on it the checks by someone else: a diamond an AI reviewer, a square a script, the gate a person
  el("line", { class: "way", x1: 76, y1: 168, x2: 1182, y2: 168 });
  FIL_STATIONS.forEach(([x], i) => { if (i) el("polygon", { class: "head", points: `${x - 8},164 ${x - 1},168 ${x - 8},172` }); });
  const name = (x, t, bio, anchor) => { el("text", { class: "t-g", x, y: FIL_ROW_B, "text-anchor": anchor || "middle" }, t);
    if (bio) el("text", { class: "t-bio", x, y: FIL_ROW_B + 12, "text-anchor": anchor || "middle" }, bio); };
  const diamond = x => el("path", { class: "chk", d: `M${x},158 l10,10 l-10,10 l-10,-10 z` });
  const C = { plan: 159, spec: 328, writer: 624, track: 772, ci: 868, rater: 1099 };  // the checks' columns
  diamond(C.plan); name(C.plan, "plan-auditor");
  diamond(C.spec); name(C.spec, "spec-auditor", "reading the template");
  el("ellipse", { class: "ribo", cx: C.writer, cy: 157, rx: 27, ry: 14 }); el("ellipse", { class: "ribo", cx: C.writer, cy: 179, rx: 20, ry: 8.5 });
  el("line", { class: "way", x1: C.writer - 30, y1: 168, x2: C.writer + 30, y2: 168 }); name(C.writer, "implementer", "the ribosome");
  diamond(C.track); name(C.track, "track-reviewer", "folding check");
  el("rect", { class: "chk", x: C.ci - 8, y: 160, width: 16, height: 16, rx: 2 }); name(C.ci, "CI's checks", "quality control");
  // the gate is the cell's wall, not a column: its name starts just outside it, clear of the wall and of CI's words
  [144, 175].forEach(y => el("rect", { class: "chk", x: 917, y, width: 14, height: 17, rx: 4 })); name(934, "the maintainer", "membrane gate", "start");
  diamond(C.rater); name(C.rater, "defect-rater");
  FIL_STATIONS.forEach(([x, zone, words, bio], i) => {
    const g = el("g", { class: `k-${zone}` });
    el("rect", { class: "pill", x, y: 149, width: 92, height: 38, rx: 19 }, null, g);
    words.forEach((t, j) => el("text", { class: "t-nm", x: x + 49, y: words.length > 1 ? 166 + 12 * j : 172, "text-anchor": "middle" }, t, g));
    el("circle", { class: "no", cx: x + 5, cy: 150, r: 9.5 }, null, g);
    el("text", { class: "t-no", x: x + 5, y: 153.6, "text-anchor": "middle" }, i + 1, g);
    if (i === 6) el("rect", { class: "chk", x: x + 78, y: 143, width: 11, height: 11, rx: 1.5 }, null, g); // the re-check is itself a script's check
    bio.forEach((t, j) => el("text", { class: "t-bio", x: x + 46, y: FIL_ROW_A + 11 * j, "text-anchor": "middle" }, t, g));
  });
  // the files: a label and a count over each group, then its dots; the ring holds what hangs on no station
  if (G.plasmid) {
    el("circle", { class: "plasmid", cx: G.plasmid.x, cy: G.plasmid.cy, r: G.plasmid.r });
    el("text", { class: "t-bio", x: G.plasmid.x, y: G.plasmid.cy + G.plasmid.r + 14, "text-anchor": "middle" }, "on no station");
  }
  F.groups.forEach(g => {
    el("tspan", { class: "n" }, g.files, el("text", { class: "t-sub", x: g.x, y: g.y, "text-anchor": "middle" }, `${g.label} `));
    const box = el("g", { class: "grp", role: "img", "aria-label": `${g.label}: ${cnt(g.files, "file", "files")}, ${cnt(g.lines, "line", "lines")}, ${g.ring ? "" : "at "}${g.at}` });
    g.dots.forEach(([i, cx, cy, r]) => el("circle", { class: `b f ${kinds[F.files[i][2]]}`, "data-i": i, cx, cy, r }, null, box));
  });
  let on = null;
  pointerBox(fig, tip, (key, b) => {
    if (on) on.classList.remove("on");
    on = null;
    const d = key != null && F.files[+key];
    if (!d) return false;
    const g = F.groups[d[3]];
    on = b; b.classList.add("on");
    return tipFill(tip, { t: d[0], l: [`${cnt(d[1], "line", "lines")} · ${F.kinds[d[2]].name}`, d[4] ? F.unplaced_what : g.what, `Hung ${g.ring ? "" : "at "}${g.at}.`] });
  }, b => b.getAttribute("data-i"));

  // the figures, the key (the graph's own: no other graph explains its marks), the hint, the table and how it is drawn
  const fg = (num, what, sub, cls) => h("div", cls ? { class: cls } : null, h("div", { class: "num" }, comma(num)), h("div", { class: "what" }, what), h("p", { class: "sub" }, sub));
  $("figs").replaceChildren(fg(F.files.length, "files in the repository, each drawn once", `${comma(F.lines)} lines in all · one dot is one file, and its area is its line count`, "wide"),
    ...F.zones.map(z => fg(z.files, z.name, `${cnt(z.lines, "line", "lines")}, ${z.where}`)));
  const ico = (w, ht, parts) => { const s = document.createElementNS(SVG_NS, "svg"); for (const [k, v] of [["width", w], ["height", ht], ["viewBox", `0 0 ${w} ${ht}`], ["aria-hidden", "true"]]) s.setAttribute(k, v); parts.forEach(([n, a]) => svgEl(s, n, a)); return s; };
  const entry = (mark, text) => h("span", null, mark, text);
  $("key").replaceChildren(
    ...F.kinds.map(k => entry(ico(12, 12, [["circle", { class: `f ${k.key}`, cx: 6, cy: 6, r: 5 }]]), `${k.name} (${comma(k.n)})`)),
    entry(ico(34, 16, [[3, 1.8], [12, 3.6], [26, 7.2]].map(([cx, r]) => ["circle", { class: "f tool", cx, cy: 8, r }])), "25, 100 and 400 lines"),
    entry(ico(14, 14, [["path", { class: "chk", d: "M7,0.5 l6.5,6.5 l-6.5,6.5 l-6.5,-6.5 z" }]]), "check by an AI reviewer"),
    entry(ico(12, 12, [["rect", { class: "chk", width: 12, height: 12, rx: 2 }]]), "check by a script"),
    entry(ico(10, 20, [["rect", { class: "chk", width: 10, height: 8.5, rx: 3 }], ["rect", { class: "chk", y: 11.5, width: 10, height: 8.5, rx: 3 }]]), "check by a person"),
    entry(ico(26, 18, [["ellipse", { class: "ribo", cx: 13, cy: 6, rx: 12, ry: 5.4 }], ["ellipse", { class: "ribo", cx: 13, cy: 14, rx: 9, ry: 3.4 }]]), "the writer"),
    ...(L ? [entry(ico(30, 12, [["path", { class: "loop-line", d: "M1,6 H23" }], ["polygon", { class: "loop-head", points: "22,2.4 22,9.6 29,6" }]]), "the improve loop, only when the maintainer asks")] : []));
  const U = F.unplaced || [], them = U.length === 1 ? "it" : "them";
  $("hint").replaceChildren("Point at a dot for the file's name, its length and what it is for.",
    ...(U.length ? [` ${cnt(U.length, "file is", "files are")} in the ring because the table does not place ${them}: ${U.slice(0, 6).join(", ")}${U.length > 6 ? ` and ${U.length - 6} more` : ""}. Add ${them} to `, h("code", null, F.table), "."] : []));
  $("table").replaceChildren(h("thead", null, h("tr", null, ...["Zone", "Hung at", "What it is", "Files", "Lines", "Names, longest first"].map(t => h("th", null, t)))),
    h("tbody", null, ...F.groups.map(g => h("tr", null, h("td", null, cap((F.zones.find(z => z.key === g.zone) || {}).name || "")), h("td", null, g.ring ? "No station" : cap(g.at)),
      h("td", null, g.what + (g.ring && U.length ? ` Also ${cnt(U.length, "file", "files")} the table does not place.` : "")), h("td", { class: "r" }, comma(g.files)), h("td", { class: "r" }, comma(g.lines)),
      h("td", { class: "nm" }, g.dots.map(d => F.files[d[0]][0]).join(", "))))));
  $("stamp").replaceChildren(`Drawn from the file list at ${String(F.head || "this build").slice(0, 7)}: ${comma(F.files.length)} tracked files, ${comma(F.lines)} lines. `, "The table that places them is ", h("code", null, F.table), ".");
  const li = (b, ...rest) => h("li", null, h("b", null, b), " ", ...rest);
  const folders = F.groups.filter(g => g.folder && g.zone === "try" && /^station/.test(g.at)).slice(0, 2);
  $("how").replaceChildren(
    li("The path is one promise's way.", "Seven numbered stations, left to right, from the written goal to the re-check on later merged code. Between them a diamond is a check by an AI reviewer and a square is a check by a script; the doubled gate in the cell's wall is the maintainer's merge, and the two ovals are the implementer, who writes the code. The small square on station 7 says that station is itself a script's check."),
    li("A folder places itself.", "A file hangs where its folder belongs", ...folders.flatMap((g, i) => [i ? ", " : ": ", h("code", null, g.label), ` at ${g.at.split(",")[0]}`]), ". A new file there appears by itself."),
    li("A script is placed by a short table.", `The ${cnt(F.scripts, "script sits", "scripts sit")} in one folder, so a table says which station each one checks. A script's own test hangs beside it, hollow. A script the table does not name is drawn in the ring, on no station.`),
    ...(L ? [li("The dashed line is the improve loop.", `It is no station, because no Day runs it: it starts only when the maintainer asks. It drafts a better brief for an agent that has known cases, counts the draft on those cases, and leaves the change to the maintainer. An arrow lands where the brief of each such agent hangs: ${loopTo}.`)] : []),
    li("A dot's area is the file's line count.", "Within a group the longest file comes first."),
    li("Colour is the kind of file.", "They are the page's colours: blue for written text, orange for the app's code, magenta for its tests, grey for tooling and docs."));
}

