"""Made-up times of the example project's pull requests, in the shape tooling/counts/pr-times.py writes: demo-data.py
puts them under graph 10. Nothing here was measured, and the same rows give the same times every time."""

KINDS = dict(spec="spec", close="close", code="code")


def demo_pr_times(rows):
    """One row for each merged pull request in the example's rows; every seventh has a slow test job."""
    out = []
    for r in rows:
        n = r.get("pr")
        if not n:
            continue
        kind = KINDS.get(r.get("kind"), "light")
        own = {"pre-push.py": 60 + n % 5 * 7, "CI, open to green": 180 + n % 6 * 9, "green to merged": 40 + n % 4 * 30}
        own.update({"spec-auditor": 600 + n % 3 * 90} if kind == "spec" else {"track-reviewer": 240 + n % 4 * 25})
        steps = dict(own, **{"session's own work": 420 + n % 7 * 20})
        out.append(dict(number=n, title=f"Example change {n}", kind=kind, lines=80 + n % 9 * 30, ci=own["CI, open to green"], rerun=0,
                        jobs={"Driver tests, shard 1": 250 if n % 7 == 0 else 150 + n % 5}, sessions=1, total=sum(steps.values()),
                        to_open=sum(steps.values()) - own["CI, open to green"] - own["green to merged"], steps=steps, own=own))
    return out
