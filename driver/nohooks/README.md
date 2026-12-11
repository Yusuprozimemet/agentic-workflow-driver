# No git hook lives here

`driver/hostgit.py` points the driver's own git at this folder as `core.hooksPath`, so a hook a
session plants in the project's `.git/hooks` never runs as the host's user (Day 20, C20.1). It is
the driver's folder, which the session's container does not mount. Put nothing else here.
