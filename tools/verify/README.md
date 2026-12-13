# tools/verify/

The checks a change goes through before it is committed. `check.py` runs the cheap ones: the
rules in `rules.py`, what the docs name (`docclaims.py`), the questions `checklist.toml` asks
of the diff, and every test, each in the sandbox (`sandbox/`). Then, by what the change touches: `regress.py`
(old against new), `e2e.py` (the whole app on the fake devices of `fakes.py`, through
`features.toml`), `page.py` (the 3D page drawn and compared) and `live.py` (the live services
after a restart). `stamp.py` writes on each commit how it was checked, and `review_eval/`
tries a reviewer on past changes. `moves.toml` holds where each file of the app went when its
code was given folders, and `layout.py` reads it, so every check reads a tree from before or
after that alike. `released.py` says which files git keeps out of an archive of the tree
(marked `export-ignore`): the rules, the docs' claims, the checklist and `sweep.py` judge
what a release holds, and look in such a file for a key alone. A push or a clone still
carries such a file.

How a missed bug becomes an item in `checklist.toml`, a rule in `rules.py` or a test, and how
a change to this folder lands: [.claude/skills/verify/SKILL.md](../../.claude/skills/verify/SKILL.md). A new device's fake
goes into `fakes.py` ([docs/ADDING.md](../../docs/ADDING.md), "Where each kind of thing goes").

Read [.claude/skills/verify/SKILL.md](../../.claude/skills/verify/SKILL.md) for how a change is
checked, step by step, and [docs/REVIEW.md](../../docs/REVIEW.md) for how it is reviewed.
