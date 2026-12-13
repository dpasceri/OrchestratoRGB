---
name: verify
description: How to check a change to this project before committing it, the way the owner would meet it - the cheap checks (every test in a sandbox, the owner's rules, the docs, the diff's checklist), old against new, the whole app on fake devices, the 3D page drawn and compared, the live services after a restart, and what only the owner's eye can settle. Use before every commit here, and whenever asked to check, verify or test a change.
---

# Verifying a change here

A change is checked by running it, cheapest first, until what it touches has
been seen working. Each tool below leaves a stamp of the exact content it saw,
and git writes the result into the commit as its `Verified:` line, so nobody has
to remember to. A commit nothing checked says `Verified: none`; when that is
right, say why yourself in the trailers: `Verified: none (notes only)`, or what
you ran by hand. A file the commit carries that no check saw is named at the
line's end (`not seen: ...`).

## 1. Always: the cheap checks

    python3 tools/verify/check.py

A few minutes: it runs every test.
- Every changed file compiles.
- The owner's machine-checkable rules hold (`tools/verify/rules.py`: no real
  address in code, no key in git).
- Every path, command and name a changed doc names is there
  (`tools/verify/docclaims.py`).
- The diff's checklist is asked: the items of `tools/verify/checklist.toml`
  this change fires, each from a real incident or one of the owner's rules.
- The rules, the docs' claims and the checklist judge what a release holds: a
  changed file git keeps out of an archive of the tree (marked
  `export-ignore`, `tools/verify/released.py`) is passed over, but for a key,
  and the summary's notes say how many were.
- The whole test suite runs, every file in its own process, in a sandbox
  (`tools/verify/sandbox/`). It fails any test that opens a real device,
  starts a program on the desktop, or talks to the live services or the beat
  line, and any test file in which no test runs; in a PC of its own the
  owner's home and the checkout are read-only to everything a test runs, a
  disk mounted inside them too, and the owner's private folders are seen
  empty (where the machine allows less, only Python's open() is kept from
  them). The PC's own tests (`tests` in the PC's own folder,
  `~/.local/state/rgb/tests`) run with them, counted apart: what is true of
  one PC is tested there and never in the repository (AGENTS.md, "What goes in
  the repository").

It runs the checks as HEAD has them, so a change cannot grade itself (`--here`
runs the tree's own, to try a change to the checks). Answer every checklist
question it prints, a line each, in the commit message. One file again, in the
same sandbox, judged the same way: `python3 tools/verify/sandbox/run.py tests/<file>`
(one of the PC's own: its path, `~/.local/state/rgb/tests/test_x_here.py`).

## 2. By what the change touches

| The change touches | Also run |
|---|---|
| a look, a theme, the engine, the deck's pictures, anything a device is sent, the fans' commands, a sensor's polling | `python3 tools/verify/regress.py`: old against new on every surface it has (`--list` says what each holds; not the RAM's or the IT8297's own writes, nor the monitor's DDC), identical unless the change means to change one (`--expect <surfaces>`). The surfaces that hold the fans' hub, the mouse pad or the mouse compare only trees whose app drives them itself: from `b0ee5fc` on for the fans' hub (`fans-and-sensors`, `fans-hub`), `2a0eaf5` for the pad (`pad-bytes`), `e21b7ea` for the mouse (`mouse-bytes`) and for `stream` and `engine`, which hold all three. An older tree handed them to a second program, which the checks no longer stand up: it has no such surface, and the run says so in words (`--list` names the commit for each) |
| anything the owner drives: deck keys, dials, Time Warp, the number pad, the screen saver key, the API | `python3 tools/verify/e2e.py`: the whole app on fake devices, each feature of `tools/verify/features.toml` driven and checked by what the owner would see, then the stop's hand-back of every device and every keyboard frame a colour frame of its whole 440 bytes; a guard's stop or anything left running fails it too (about three minutes). It runs a tree whose app drives the fans' hub, the mouse pad and the mouse itself (from `e21b7ea` on); an older one is refused by the fakes, in words. On a tree whose shelf has the part `icue-link-hub`, three more made-up PCs are stood up after the first, each in a sandbox of its own (a PC whose own hub the app drives, that one with a keyboard, and that one with a hub of fans alone and no cooler): about a minute and a half more. On a tree whose shelf has `it8297-fans`, one more after those, the PC `plug`: no hub, and three fans chained on the second plug of the board's light chip, lit as devices of its own map (about three quarters of a minute more) |
| the 3D page (`orchestratorgb/page/*.js`, `*.html`, `fan_map.py`) | `python3 tools/verify/page.py compare --old-tree <a git archive of HEAD> --new-tree . --out <a folder outside both>`: every tab drawn from both, at desktop and phone size, the pictures diffed; `--held` stands up the slave's held colours; then look at the marked pictures. A passing run is stamped only when it is whole and against a git archive of HEAD, a run of some tabs, one shape or `--scale` only when it fails; with `--paint`, a looser `--tolerance` or another old tree only a new page that does not draw is stamped, and a run given `--world` never |
| the door between the PCs, keys, typing | the property tests run in step 1; the change is the lead model's own work, and its review reads every line |
| orchestratorgb code that runs live | step 3 |
| only notes | step 1 is enough |

## 3. Live: the services as the owner has them

    python3 tools/verify/live.py --restart

Looks first and refuses with the reason when it should not go ahead (the screen
saver showing; a dictation going from the deck, which a restart stops in the
middle of what is being said; Time Warp on, which a restart turns off; an
uncommitted orchestratorgb file that does not load, which another session may be
in the middle of). Then it
restarts rgb-app and rgb-viewer, waits, and checks the new start: frame rate,
stalls, the hub, every device of the last good run, the journal, the page and
its stream. Restarting to put your own tested work live needs no asking; say
afterwards what restarted and how it came up. Its stamp vouches for orchestratorgb/
alone, and the commit's line says so.

## 4. The review

For any change beyond a few lines, one reviewer (an agent of its own, with
nothing of yours but the diff) reviews by `docs/REVIEW.md` as HEAD has it
(`git show HEAD:docs/REVIEW.md`), with the checklist's questions. A second round is
handed the first round's findings and what was done about each. A finding is
fixed, or answered in one line; a finding marked pre-existing is not yours.
Before acting on a finding, reproduce it: a reviewer's claim is a claim.

## 5. The owner's eye

Software can see the frames, never the light. What the real fans, strips and
deck show is the owner's to say: ask for one thing at a time, show the picture
you expect first, leave the test frame up until they answer, ask for a photo
when it is a where or which-way question, and write "confirmed" only for what
they checked themselves, in their words. Send pictures that prove a visual
change (SendUserFile) instead of describing them.

## Rules for the loop

- **Three rounds, then a person.** A check still failing after three rounds of
  fixing: stop, and tell the owner in plain words what fails, what was tried,
  and what you think it needs. Do not try a fourth way unasked.
- **No skip, no sleep, no retry until green.** A flaky test is fixed at its
  cause, or taken out with the reason in the commit. A wall-clock bound in a
  test is a flaky test waiting for a busy machine: count the work, or measure
  the thread's own processor time.
- **Changes cannot grade themselves.** A change to `tools/verify/`, `docs/REVIEW.md`
  or this skill lands in a commit of its own, with no app code; it is judged by
  the checks HEAD has, and takes effect from the next commit.
- **The monitor's card is the owner's first.** Drawing goes on the display card
  only, never beside the screen saver: the project's tools look about once a
  second while they draw (`orchestratorgb/screensaver/tools.py`, `Lookout`;
  `tools/verify/page_shot.mjs`, `LOOK_MS`); a script
  of your own must look too (`systemctl --user is-active --quiet
  rgb-screensaver`).
- **Shared folder.** Other sessions work in this checkout and restart the
  services from it. Commit only your own files (`git commit -- <files>`), keep
  every file whole between edits, and read `git status` before a restart.
- **Feed misses back.** When a check missed a real bug, add the rule that would
  have caught it: a checklist item (with its trigger, its check and the
  incident), a rule in `docs/REVIEW.md` ("Rules from misses"), or a test. Prune an
  item that has stopped earning its place.

## Where things are

- `python3 tools/verify/stamp.py log --none` lists recent commits nothing
  checked; `stamp.py show` says what a commit of the index would say now. The
  gate's mode is `tools/verify/gate.txt` (observe: it stops nothing, and
  writes what it would have stopped to gate.log in the repository's own git
  folder, under verify).
- `tools/verify/review_eval/` holds past bugs as cases for trying a reviewer,
  and `runs.toml` there how reviewers did.
- On Windows, docs/WINDOWS.md says which of these run there.
