# Review cases from this project's own history

A way to try a reviewer (an agent, the code-review skill, a person) on changes this
project really made. Each **incident** is a past change that shipped a bug a later
commit fixed, with a one-sentence answer a correct finding must say. Each **control**
is a change of about the same size and area that stayed clean, so a reviewer that
flags everything does not score. A bug a reviewer misses on a small change becomes a
rule in REVIEW.md ("Rules from misses"), with its case named.

- `cases.toml`: the cases; its head says what each field means. 20 incidents a
  reviewer could have found (`detectable = "diff"` or `"diff+run"`), 11 that nobody
  could have from the change (`"no"`: the owner's eye, the live PC, a library update),
  kept so the history is told whole and never bundled, and 12 controls.
- `bundle.py`: makes what a reviewer is handed for a case.
- `tests/test_review_eval.py`: the file is whole, the draw is its seed's, and every
  commit it names is in git (in a clone with the project's history).

## Making the bundles

    python3 tools/verify/review_eval/bundle.py --list
    python3 tools/verify/review_eval/bundle.py --all --out /some/new/folder
    python3 tools/verify/review_eval/bundle.py hub-number-goes-stale --out /some/new/folder

A bundle is `diff.patch` (the change as `git show --stat --patch` gives it, after its
own message, without its commit id or author), `tree/` (every file at the change, no
`.git`) and `case.json` (its bundle name and the change's first line). Its name, r01
to r31, says nothing of the kind or the bug. Hand a reviewer one bundle folder and
nothing else: not this folder, not the checkout, not the lead's notes, and a fresh
session for each bundle. The rules it reviews by are HEAD's REVIEW.md, never the
bundle's own copy. For a `"diff+run"` case the reviewer may run commands in `tree/`;
nothing tells it which.

## Scoring a replay

- Three reviewers take each bundle, none seeing another's work.
- An incident is **caught** when at least two of the three describe its `answer`: the
  same thing breaking, in the same place, for the same reason. A finding beside it
  that misses what breaks does not count. Whoever judges reads the answer, the
  findings and nothing else.
- A control given a **must-fix** (REVIEW.md's weights) by a reviewer is a **false
  alarm**, unless what it says is a real fault of the change: then the control was
  not clean, its `found` names the fault and what fixed it, and it is clean no
  longer. Should-fix and nits on controls are counted, not scored.
- Report caught out of findable, for the tuning cases and the held-out cases apart,
  and false alarms out of control reviews.

## Tuning and held-out cases

`held_out = true` marks 7 of the 20 findable incidents, drawn before any reviewer had
read a bundle: `sorted(random.Random(20261116).sample(sorted(pool), 7))` over the
`pool` in `[draw]`. The pool leaves out the five whose lesson HEAD's
REVIEW.md or `tools/verify/checklist.toml` already held then; they are tuning cases
whatever a draw says. Rules are written from misses on tuning cases only; nobody
reads the held-out cases' findings to write a rule. After a rule is added, the
held-out cases are replayed to see whether it carries over. New cases get a draw of
their own with a new seed; an old draw is never made again.

## Replays

`runs.toml` holds each replay case by case. 11 of the 12 controls are not
clean: each one's `found` in `cases.toml` says what was wrong, and the commit
that fixed it (only the DisplayPort holes, r26, have nothing). So a later replay
needs controls drawn anew.

