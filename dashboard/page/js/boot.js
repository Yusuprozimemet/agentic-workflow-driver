function boot(DATA) {
  draw(model(DATA), DATA);
}

function start() {
  themeToggle();
  if (window.SPEC_DRIFT) return boot(window.SPEC_DRIFT);
  document.getElementById("now").textContent = "The data did not load. Build the page with python dashboard/build/spec-drift.py --build dashboard.html; if this is the built page, it was published without its data line.";
}
