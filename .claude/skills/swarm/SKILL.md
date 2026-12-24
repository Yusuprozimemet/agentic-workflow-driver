---
name: swarm
description: Runs the audit swarm on this repository. Only the maintainer starts it, by typing /swarm past; a session never starts it on its own initiative.
disable-model-invocation: true
argument-hint: past [--max N]
---

The maintainer typed `/swarm $ARGUMENTS`. The swarm is several read-only finders, one per slice
of the criteria in force, each asking whether what was called done is still true on the code
checked out here: the finders read this working tree, whatever its branch.
`tooling/agents/swarm.py` cuts the slices, starts the finders and saves what they return: you
only run it and report its counts.

1. The first word of the arguments is the direction. Only `past` is built. For any other word,
   or none, say so in one line and stop.
2. Run `python tooling/agents/swarm.py past`, with `--max N` if the maintainer gave one. It
   starts nothing. It prints the slices as JSON, and what a cap left out.
3. Tell the maintainer how many finders would start, how many criteria each would read, what
   was left out, and the branch checked out (`git branch --show-current`), in a few lines. Ask "Start N finders?" and stop. With no slices, say there
   is nothing to read and stop.
4. Only after the maintainer answers yes: run the same command with `--run`, in the background
   (`run_in_background`), since the finders take a long time. When it ends, print its output,
   which is a few lines.
5. Reply with those lines: the counts and the folder the findings were saved in. Then stop.

Never start a finder yourself with the Agent tool, and never change the number of finders: the
script sets it. Do not read the saved findings into this session, and do not open an issue, a
branch or a pull request from them: they are advice, and what becomes a pull request is the
maintainer's call.
