---
name: verify
description: How to check a change to this project before committing it, the way the owner would meet it - the cheap checks (every test in a sandbox, the owner's rules, the docs, the diff's checklist), old against new, the whole app on fake devices, the 3D page drawn and compared, the live services after a restart, and what only the owner's eye can settle. Use before every commit here, and whenever asked to check, verify or test a change.
---

# Verifying a change here

A change is checked by running it, cheapest first, until what it touches has
been seen working. Each tool below leaves a stamp of the exact content it saw,
and git writes the result into the commit as its `Verified:` line, so nobody has
to remember to ("Every commit says how it was checked", below).

## 1. Always: the cheap checks

    python3 tools/verify/check.py --jobs 6

A few minutes: it runs every test (test files are tests/test_*.py and
tests/test_*.mjs; a node file with no test() in it is a script, one test; never
keep a hand list of test files: the tools find them). Run it under the memory
cap (AGENTS.md, "Checking").
- Every changed file compiles.
- The owner's machine-checkable rules hold (`tools/verify/rules.py`: no real
  address in code, no key in git).
- Every path, command and name a changed doc names is there
  (`tools/verify/docclaims.py`).
- The diff's checklist is asked: the items of `tools/verify/checklist.toml`
  this change fires, each from a real incident or one of the owner's rules.
- The rules, the docs' claims, the checklist and the sweep judge what a release
  holds: a changed file git keeps out of an archive of the tree (a file or a
  folder marked `export-ignore`; git is asked which, `tools/verify/released.py`)
  is passed over, but for a key,
  and the summary's notes say how many were. What must never be in git at all
  is looked for in it all the same: a file named like a key's or the PIN's, a
  private key block, a token. The mark keeps a file out of an archive and
  nothing else: a push, a clone and a fork carry it, so a marked file belongs
  only in a repository that is itself private.
- The whole test suite runs, every file in its own process, in a sandbox
  (`tools/verify/sandbox/`). It fails any test that opens a real device,
  starts a program on the desktop, or talks to the live services or the beat
  line, and any test file in which no test runs; in a PC of its own the
  owner's home, the checkout and the sandbox are read-only to everything a test runs, a
  disk mounted inside them too, and the owner's private folders (/run,
  ~/.local/state, ~/.config, ~/.ssh, ~/.gnupg, ~/.cache/rgb) are seen empty;
  /tmp and /var/tmp stay writable (the display card's turn lock lives in
  /tmp). Where the machine allows less, only Python's open() is kept from the
  home and the checkout.
- **A PC's own tests run with the repository's.** check.py also runs the test
  files in `tests` in the PC's own folder (`~/.local/state/rgb/tests`), in the
  same sandbox, and counts them apart: a failing one fails the check like any
  other. `--pc-tests DIR` names another folder and `--no-pc-tests` leaves them
  out; a PC without that folder (a stranger's, GitHub's) runs the repository's
  alone. They run in a copy of the checkout the check makes for them, read-only
  as the checkout is: they import `orchestratorgb`, the repository's test helpers
  (`tests/sample.py`, `tests/props.py`, the made-up hubs of
  `tests/test_linkhub.py`) and `../orchestratorgb/` by the names a test in the checkout
  uses, and a name the repository's `tests/` has is refused for one of them.
  What is true of one PC is tested there and never in the repository
  (AGENTS.md, "What goes in the repository").

It runs the checks as HEAD has them, so a change cannot grade itself (`--here`
runs the tree's own, to try a change to the checks). Answer every checklist
question it prints, a line each, in the commit message. One file again, in the
same sandbox, judged the same way: `python3 tools/verify/sandbox/run.py tests/<file>`
(one of the PC's own: its path, `~/.local/state/rgb/tests/test_x_here.py`).
Ctrl-C, `timeout` or a closed terminal stop the file and all it started.

## 2. By what the change touches

| The change touches | Also run |
|---|---|
| a look, a theme, the engine, the deck's pictures, anything a device is sent, the fans' commands, a sensor's polling | `python3 tools/verify/regress.py`: old against new on every surface it has (`--list` says what each holds; not the RAM's or the IT8297's own writes, nor the monitor's DDC), identical unless the change means to change one (`--expect <surfaces>`). The surfaces that hold the fans' hub, the mouse pad or the mouse compare only trees whose app drives them itself: from `b0ee5fc` on for the fans' hub (`fans-and-sensors`, `fans-hub`), `2a0eaf5` for the pad (`pad-bytes`), `e21b7ea` for the mouse (`mouse-bytes`) and for `stream` and `engine`, which hold all three. An older tree handed them to a second program, which the checks no longer stand up: it has no such surface, and the run says so in words (`--list` names the commit for each) |
| anything the owner drives: deck keys, dials, Time Warp, the number pad, the screen saver key, the API | `python3 tools/verify/e2e.py`: the whole app on fake devices, each feature of `tools/verify/features.toml` driven and checked by what the owner would see, then the stop's hand-back of every device and every keyboard frame a colour frame of its whole 440 bytes; a guard's stop or anything left running fails it too (about three minutes). It runs a tree whose app drives the fans' hub, the mouse pad and the mouse itself (from `e21b7ea` on); an older one is refused by the fakes, in words. On a tree whose shelf has the part `icue-link-hub`, three more made-up PCs are stood up after the first, each in a sandbox of its own (a PC whose own hub the app drives, that one with a keyboard, and that one with a hub of fans alone and no cooler): about a minute and a half more. On a tree whose shelf has `it8297-fans`, one more after those, the PC `plug`: no hub, and three fans chained on the second plug of the board's light chip, lit as devices of its own map (about three quarters of a minute more) |
| the 3D page (`orchestratorgb/page/*.js`, `*.html`, `fan_map.py`) | `python3 tools/verify/page.py compare --old-tree <a git archive of HEAD> --new-tree . --out <a folder outside both>`: every tab drawn from both, at desktop and phone size, the pictures diffed; `--held` stands up the slave's held colours; then look at the marked pictures. A passing run is stamped only when it is whole and against a git archive of HEAD, a run of some tabs, one shape or `--scale` only when it fails; with `--paint`, a looser `--tolerance` or another old tree only a new page that does not draw is stamped, and a run given `--world` never |
| the door between the PCs, keys, typing | the property tests run in step 1; the change is the lead model's own work, and its review reads every line |
| orchestratorgb code that runs live | step 3 |
| only notes | step 1 is enough |

What the table leaves out:

- `regress.py` holds every look and picture, the bytes the deck's, keyboard's,
  headset stand's, mousepad's and mouse's drivers send and the engine's frame
  loop (the fans' hub as the colour of each of its 328 lights), the bytes a
  slave's keeper sends (`second-pc-bytes`), what the twelve fans are set to
  (by the app's own keeper on a made-up hub), what the cards' helper is told
  and when the kernel's sensors are read, and every question the keeper asks
  the fans' hub, and when (`fans-hub`). A change to what nothing holds is
  checked by reading it. Against an older tree, name it with `--old`.
- `e2e.py` also fails on a stop that overstays SIGTERM and on a failed start or
  calibration, whatever the features did. A keyboard's colour frame is 00 00
  12 00 after its length. A tree from before 3bbe6e5 is
  refused: before it the parts had other names. One run at a time on a PC: its
  ports are fixed (27650 to 27659), and a second run says "another e2e run
  holds" them and ends; wait for the first, never move the ports.
- `page.py`'s top says how it is run, and which runs are stamped.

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
alone, what the services load, and the commit's line says so.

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

## Every commit says how it was checked

git's hooks (installed with `python3 tools/verify/stamp.py install`) write a
`Verified:` line from the stamps the checks leave, matched to the exact content
each check saw; `Verified: none` when nothing saw it. Two checks vouch for part
of the tree and the line names it: live for orchestratorgb/ (`live passed
(orchestratorgb/: ...)`), the 3D page for its own files (`page passed (the
page's files: ...)`); a file the commit carries that no check saw is named at
the line's end (`not seen: ...`), and the gate would stop that commit. The line
says `[on an older HEAD]` when a commit that landed after the check left a file
at content the check never saw, and FAILED in a partial line when that check
failed. An amend that changes content gets a line of its own (write yours again
if you had one); a cherry-pick keeps the line of the commit it was picked from.
Write your own line in the trailers when that is right: `Verified: none (notes
only)`, or what was run by hand. `python3 tools/verify/stamp.py log --none`
lists the unchecked ones. The gate (`tools/verify/gate.txt`) is in observe: it
stops nothing and writes what it would have stopped to gate.log under verify in
the repository's own git folder; read that log for false stops before it
becomes enforce. `python3 tools/verify/stamp.py show` says what a commit of the
index would say now.

## Before the tree goes public

The whole of it is read by machine as well as by a person: `python3
tools/verify/rules.py --whole` (every line as if it were added), `python3
tools/verify/sweep.py --this-pc` (addresses, home folders, e-mail, tokens, what
a picture carries beside the picture, and the names this PC goes by), and
`python3 tools/clean_start.py` for the first public commit (docs/ANYONES_PC.md,
"The repository, and going public"). `python tools/verify/windows_tests.py`
runs the Python tests known to hold on Windows as a Windows PC runs them
(`tools/verify/windows.toml` names what is left out and why); a new test file
runs there from its first day unless it is put on that list with a reason.
`.github/workflows/tests.yml` runs check.py on GitHub at every change, and the
Windows tests only when that job is started by hand: they do not pass on
GitHub's Windows machine yet (the file's top says what fails there).

## The 3D page, by hand

- The Claude app's built-in browser has no WebGL (the page says "This device
  could not start the 3D view"). `tools/verify/page.py` draws the page in
  headless Chromium through playwright-core, both from the project's own
  folder for them (`python3 -m orchestratorgb.pc.pictures` says whether they are there),
  on the display card, and stops while the screen saver shows. By hand, a
  page that starts WebGL the moment that browser opens loses its context
  (seen in two loads of three): first open `about:blank` there, make a WebGL
  context on it and wait a second, then load the page. Still read the page's
  `failed` class before believing a picture.
- `/case` is live wherever it is shown as soon as a file is saved: try changes to
  the look on a copy first (`python3 -m orchestratorgb.page.fan_map --port <spare>` from a
  copy of the checkout reads the same engine and changes nothing but
  `displays.json` in the state directory, the monitor's remembered socket,
  which it writes with what the live service would write), or with
  `tools/verify/page.py compare`, which stands both trees up with nothing
  behind them.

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
  have caught it, in the same change as its fix: a checklist item (with its
  trigger, its check and the incident), a rule in `docs/REVIEW.md` ("Rules from
  misses"), or a test. Prune an item that has stopped earning its place, saying
  so.

## Where things are

- `tools/verify/review_eval/` holds past bugs as cases for trying a reviewer,
  and `runs.toml` there how reviewers did: in one trial three reviewers a
  change caught 7 of the 13 tuning cases and 4 of the 7 held out, and 11 of
  the 12 changes taken as clean turned out not to be.
- On Windows, docs/WINDOWS.md says which of these run there.
