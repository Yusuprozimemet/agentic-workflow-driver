// The dashboard in ten graphs. Each answers one question, folds what used to be several panels into
// its marks, and says the detail in the readout under it. model() reads the data and touches no
// document, so a test can run it; draw() puts what it returns on the page.

const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const shortDate = s => `${+s.slice(8, 10)} ${MONTHS[+s.slice(5, 7) - 1]}`;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const money = n => "$" + Number(n).toFixed(2);
const SIEVE_CAP = 24;  // the most dots a By Day cell of graph 7 draws; it counts the rest
const comma = n => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
const sum = (list, f) => list.reduce((a, x) => a + (Number(f ? f(x) : x) || 0), 0);
const andList = a => a.length < 3 ? a.join(" and ") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`;
const finished = d => d.status === "done" || d.status === "closed" || d.status === "cut";
const openFor = m => m >= 60 ? `${(m / 60).toFixed(1)} h` : plural(Math.max(1, Math.round(m)), "minute", "minutes");
const plain = s => String(s == null ? "" : s).replace(/`/g, "");
const lower = s => s.charAt(0).toLowerCase() + s.slice(1);
// Minutes covered by a list of [from, to] intervals, a minute two of them share counted once.
const covered = list => [...list].sort((a, b) => a[0] - b[0]).reduce((acc, [a, b]) => ({ n: acc.n + Math.max(0, b - Math.max(a, acc.end)), end: Math.max(acc.end, b) }), { n: 0, end: -Infinity }).n;
// "Days 1 to 6" for a run of days, "Days 1, 2 and 4" for one with a hole in it.
const daySpan = ds => !ds.length ? "" : ds.length === 1 ? `Day ${ds[0]}`
  : ds[ds.length - 1] - ds[0] === ds.length - 1 ? `Days ${ds[0]} to ${ds[ds.length - 1]}` : `Days ${andList(ds.map(String))}`;

// Every state a promise can be in. The first five are what a re-check can find, and the only ones counted as
// "re-checked". The page says a state by its `word`; `means` is its definition, kept here for the reader of this file.
const STATES = {
  proven: { word: "Proven", means: "its test still passes, and still fails when the bug is put back" },
  unproven: { word: "Passes, not yet proven", means: "its test passes, and has not been seen to fail in the re-check" },
  repair: { word: "Needs repair", means: "its test cannot be trusted to catch a failure" },
  broken: { word: "Broken", means: "the promise no longer holds" },
  skipped: { word: "Not checked here", means: "it needs a real live run or a different computer" },
  replaced: { word: "Replaced", means: "a later promise took its place" },
  building: { word: "Not yet in force", means: "its Day is still being built" },
  open: { word: "Left unticked", means: "its Day closed without ticking it" },
  unchecked: { word: "Not re-checked yet", means: "no re-check has run on it" },
};
const COUNTED = ["proven", "unproven", "repair", "broken", "skipped"];

// Graph 7's pipeline: every gate a Day's work passes, top to bottom, its stages keyed by name. A gate with `pile` holds
// the defects the Notes credit to it (a gate's key in the data's proofreading.gates); `guard` and `ci` name what counts how often it stopped something (a
// hook's refusals, a CI workflow's failed pull requests); `nc` marks a gate nothing counts yet; `inPr` a check counted
// under PR checks. The track loop wraps the writing alone (`loop`); the spec change, each track and the close all pass
// CI and the merge. The hooks run in every stage: HOOKS is drawn beside the pipe. PHASE_END comes after the Day's pipe.
const PIPE = [
  { name: "Before any code", gates: [
    { names: ["plan-auditor", "spec-auditor"], subs: ["first Day of a phase", "every Day"], pile: "auditor",
      does: "On the first Day of a phase, the plan-auditor asks whether the phase's specs still deliver what plan.md wants, on today's code. Every Day, before any code, the spec-auditor runs every check in the spec on the code as it is and tries to break every hold criterion. This tray holds every auditor's catches, those at a phase's end too: the Notes do not say which auditor." },
    { names: ["Spec-change PR"], subs: ["day-NN/spec-slug"], pile: "spec-change PR", does: "The pull request that fixes what the auditors found in the Day's spec, before any track starts; a defect found while writing it is caught here. Like every pull request, it then passes CI and your merge." },
    { names: ["plan-links.py"], nc: true, does: "Every criterion's Plan: line must quote the plan's own words." }] },
  { name: "Writing a track, on this machine", loop: true, gates: [
    { names: ["brief-check.py"], nc: true, does: "Fails when a backticked name in the implementer's brief sits in another file than the line names." },
    { names: ["track-reviewer"], subs: ["the brief, then the diff"], pile: "track-reviewer", does: "An agent with a fresh context reads each track twice: the brief before the implementer starts (the callers of what it changes, each fake's states, each expected count), and the diff before the pull request (the review checklist, and every claim the pull request makes). Counted from Day 13." },
    { names: ["seen-red.py"], pile: "seen red", does: "Runs the branch's new tests on main's code: they must fail, for the reason the spec gives." },
    { names: ["break.py"], pile: "break on purpose", does: "Breaks the code on purpose and runs the check twice with the break in, then puts the bytes back. A test that still passes would not catch a real failure. With --record it writes the break into the Day's record, specs/breaks/day-NN.json." },
    { names: ["break-lines.py"], nc: true, does: "Prints the pull request's manifest: and broken: lines from the Day's break record, so they are copied, never retyped." },
    { names: ["ruff"], nc: true, does: "ruff check and ruff format --check: fails on unformatted code, never rewrites it." },
    { names: ["test-parallel.py"], nc: true, does: "The whole of tests/, one file per process, the failures printed whole." },
    { names: ["pr-names.py"], nc: true, does: "The branch, title and commit names agree with the Day and track." },
    { names: ["check-links.py"], nc: true, does: "Every link in a Markdown file touched resolves." },
    { names: ["Diff review"], subs: ["the main session"], pile: "review", does: "The main session reads the implementer's diff before it runs the checks, breaks the code and commits: a defect it finds there is caught here." },
    { names: ["Noticed in the work"], pile: "work", leak: true, subs: ["no gate: a leak"],
      does: "No gate: a defect someone noticed while working, in a track or the session. A catch by a gate the Notes do not name (the 400-line check, a hook) is counted here too, for now." }] },
  { name: "The close", gates: [
    { names: ["Tick each criterion"], pile: "close", does: "The closing pull request ticks every criterion with its evidence and writes the Day's Notes; a defect found doing it is caught here. Then, like every pull request, it passes CI, where its rehearsal runs, and your merge." },
    { names: ["relabel.py + defect-rater"], relabel: true, does: "A reader who did not write the Day tags its defects blind; each disagreement is decided in the closing pull request." },
    { names: ["break-lines.py --spec"], nc: true, does: "Checks the spec's broken: lines against the Day's break record: every line has its entry, and no two breaks share a name." }] },
  { name: "CI on every pull request", gates: [
    { names: ["A required check failed"], pile: "CI", subs: ["counted from Day 16"], does: "A defect a failed required check showed on the open pull request, from Day 16 (found: CI)." },
    { names: ["The driver's reviewer"], pile: "driver reviewer", subs: ["on driver runs, from Day 16"], does: "A defect the driver's reviewer named on the pull request it read, from Day 16 (found: driver reviewer)." },
    { names: ["Description uses the template"], inPr: true, does: "The pull request's description has the template's sections." },
    { names: ["Diff stays reviewable"], subs: ["400 lines"], inPr: true, does: "No pull request over 400 changed lines; an Oversized: line turns the failure into a warning." },
    { names: ["Frozen files stay unedited"], inPr: true, does: "Files a Day froze are not edited, and the Verify lists of the holds in force do not change." },
    { names: ["Criteria keep their wording"], inPr: true, does: "A merged criterion's words do not change under it." },
    { names: ["Replaces: lines are real"], inPr: true, does: "A Replaces: line names an earlier criterion that exists." },
    { names: ["Plan links quote the plan"], inPr: true, does: "plan-links.py again, in CI." },
    { names: ["Branch, title, commits and Jira keys agree"], inPr: true, does: "pr-names.py again, in CI, with the Jira keys." },
    { names: ["Track tests seen red"], inPr: true, does: "Re-runs each new criterion's test on main's code, when TRACK_RED_RUNNER is set." },
    { names: ["Style check"], inPr: true, does: "ruff again, in CI." },
    { names: ["Compose and Prometheus"], kit: true, subs: ["applies when the project has services"], does: "Every service is wired into compose and Prometheus. It came with the kit and applies when the project has services; this one has none, so there is nothing for it to check here." },
    { names: ["Tests"], ci: "Tests", does: "tests.yml: the whole suite, serially, on Linux." },
    { names: ["Track breaks"], ci: "Track breaks", does: "track-breaks.yml: replays the pull request's broken: lines, and the Day's earlier tracks', on Linux on the merge commit; on every pull request, each closed Day's in-force break must still apply, and runs when the change touches it." },
    { names: ["Dashboard tests"], ci: "Dashboard metric tests", does: "spec-drift-tests.yml: drift and gap move when they should, token counts hold on Windows, the starter names no project." },
    { names: ["close-evidence --rehearse"], ci: "Evidence replay", pile: "rehearsal", subs: ["the closing PR, counted from Day 12"], does: "On the closing pull request only: replays the closing branch as its merge into main would, before the merge, locally and in CI (\"A closed day's evidence replays\"). Until Day 12 the Notes named its catches evidence replay: they sit with the replay after the merge." }] },
  { name: "You", gates: [
    { names: ["Your merge"], merged: true, does: "main is protected: nothing lands without the checks passing and the maintainer's merge, the spec change, each track and the close alike." }] },
  { name: "After the merge", gates: [
    { names: ["Evidence replay"], pile: "evidence replay", subs: ["before Day 12, the rehearsal too"], does: "evidence.yml on the closing merge commit, checked with gh run view --exit-status before the next step." },
    { names: ["Dashboard"], pile: "dashboard", does: "A defect seen on the published page, after the Day closed." },
    { names: ["Day NN review"], pile: "Day review", subs: ["a later Day reads it"], does: "A defect a later Day found in a closed Day's work." },
    { names: ["Re-check history"], nc: true, does: "recheck.yml: after every merge, re-checks the merges with no Linux row." }] },
];
const HOOKS = { name: "Hooks, in every stage", gates: [
  { names: ["step-guard"], guard: "step-guard", does: "After a short \"merged\", refuses subagents, edits, branches, commits, pushes and pull requests until a new session." },
  { names: ["read-guard"], guard: "read-guard", does: "Refuses a whole-file Read of a file over 8,000 bytes, and names its size." },
  { names: ["auditor-guard"], guard: "auditor-guard", does: "Keeps the six auditors with Bash read-only: blocks git writes and gh commands that are not reads, and checks the repository at their stop." },
  { names: ["cap-output"], subs: ["trims, never refuses"], nc: true, does: "Cuts Bash output over 8,000 characters to its head and tail. It trims; it does not refuse." }] };
const PHASE_END = { name: "End of a phase", gates: [
  { names: ["plan-auditor"], subs: ["after a phase's last close"], nc: true, does: "On fresh main after a phase's last closing pull request merged: what did the phase change that the next one must know? Its catches sit in the auditors' tray at the top: the Notes do not say which auditor." },
  { names: ["security-ops-auditor", "agentic-engineering-auditor", "architecture-auditor"], subs: ["after Phase 3's close", "", ""], nc: true,
    does: "Once, after the closing pull request of the last phase plan.md names: can the workflow take more autonomy safely, what does it show about agents, do its gates hold? Each from a fresh context." }] };
const CAUSES = ["spec", "process", "implementation", "environment", "other"];
const KINDS = { origin: "the first commit", spec: "spec", code: "code", close: "a Day's close", other: "other" };
// "Needs attention": the graphs a line can name, by the title each carries on the page; the mark of each group and
// what a mark says under a Day; and how many ids a line prints before it folds the rest.
const NEEDS_TITLES = { rdg: "How far to the next stop?", gel: "Is it meeting what the plan judges it on?",
  prt: "What can the driver do, and can I rely on it?", gene: "Does the plan reach proved code?",
  g12: "Do the specs follow the plan?", mrg: "Does the code still pass the spec?" };
const NEEDS_GROUP_MARK = { broken: "bad", repair: "rep", waiting: "hnd", never: "unp", expected: "exp" };
const NEEDS_MARKS = { bad: "broken", rep: "to repair", due: "due, and no criterion names it", hnd: "waiting for you", unp: "holds, never proved",
  stl: "replaced, and its old check stopped holding", exp: "expected, not counted" };
const NEEDS_FEW = 6;
const YARD_HINT = { escapes: "fewer is better", refusals: "many of one kind mean a rule is in the way", reread: "re-reading is most of the cost",
  gates: "a gate run in the main session is also inside the pull requests' cost above" };

