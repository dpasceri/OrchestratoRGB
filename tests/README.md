# tests/

The repository's tests: rules that hold for anyone who has the project, and a short test for
each driver, drawing, theme and tool. A test file is `test_*.py` (Python's unittest) or
`test_*.mjs` (node); the rest is what they share: `sample.py` (a made-up PC's own things),
`props.py` and `props.mjs` (one rule tried on many made-up inputs), `case_page.mjs` (the 3D
page's script run with no browser), `build_work.mjs` and `warp_check.py`.

A test for one more module is one file named for it: `test_mm700.py` for a driver (its
`MadeUpPC` stands up a made-up device), `test_case_stand.mjs` for a drawing,
`test_rig_beads.py` for a theme's look. A test about how one PC is put together is that PC's,
kept on it and not here
([AGENTS.md](../AGENTS.md), "What goes in the repository, and what stays on the PC").

How they are run, and what the sandbox lets a test do: [AGENTS.md](../AGENTS.md),
"Checking", and [.claude/skills/verify/SKILL.md](../.claude/skills/verify/SKILL.md).
