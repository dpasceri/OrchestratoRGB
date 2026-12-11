#!/usr/bin/env python3
"""How each change was checked, written on the commit that carries it.

A check that runs (tools/verify/check.py, and regress, e2e, page and live beside
it) leaves a stamp: which check, whether it passed, one plain line of what it
found, and the exact content it saw, file by file, by git's own blob ids. When a
commit is made, git's prepare-commit-msg hook asks which stamps saw exactly what
the commit changes, and writes one line into the message:

    Verified: check passed 23:10 (1,623 Python + 304 node tests); live passed 23:14 (ledlab/: 95 fps)

A commit of content no check saw says `Verified: none`; one where some files were
changed after the check says `partial` (and `FAILED` when that check failed).
Nobody has to remember anything for it: the content decides. A check of the whole
working tree covers a commit of a few of its files (sessions here commit `git
commit -- <their files>`), and the line says when the check ran beside other
changes that this commit does not carry, and when a file the commit stands on is
not as the check saw it, because a commit landed between the HEAD the check ran on
and this one: `[on an older HEAD]` (`[on another HEAD]` when the check's HEAD is not
under this one). A session's own commit of part of what one check saw, before the
rest, is no such commit. Two checks see only part of the tree, and the line names
it: the live services load ledlab/ (`live passed (ledlab/: ...)`), and the 3D page
its own files (`page passed (the page's files: ...)`). Such a stamp is matched on
the commit's files inside its part alone; the files outside every such part are
the whole-tree checks' to judge (check.py's above all), and a file the commit
carries that no check saw is named at the end of the line (`not seen: tests/x.py`;
else a page file and the viewer's Python in one commit read "page passed", and the
gate stops nothing). A live or page stamp written
before stamps had parts vouches for ledlab/ (live) or for nothing (page). Whoever
commits may write their own `Verified:` line (`Verified: none (notes only)`); the
hook then leaves the message alone.

A line that comes with another commit's message (`git commit --amend`, -c, -C) is
made again for this commit unless it carries that commit's content on that
commit's parent. git tells the hook that HEAD's message is used, never whether the
commit is an amend: `--amend` and a new commit made with `-C HEAD` are told alike,
so either is judged on every file that differs from HEAD or from HEAD's parent (and
an empty new commit, `-C HEAD --allow-empty`, keeps HEAD's line, as an amend that
changes nothing does). An amend given its message with -m or -F is told as a new
message: it is judged on what it changes from HEAD, and what it keeps of the commit
it replaces is not judged again. A cherry-pick, and each commit a rebase replays,
keeps the line its message brings: the picked commit's, which speaks of that
commit's check on the HEAD it ran on.

The gate (the commit-msg hook) reads its mode from HEAD's tools/verify/gate.txt:
`off`, `observe` (writes what it would have stopped to .git/verify/gate.log and
stops nothing) or `enforce` (stops the commit and says why). It would stop a
commit that nothing checked and that gives no reason, one that carries a file no
check saw, one whose check failed, and one that changes the checks themselves
together with the app's code. The
same content stopped twice goes through the third time, saying so, so a session
can never be stuck. `git commit --no-verify` skips the gate, never the line.

Both hooks run this file as HEAD has it (the launchers in .git/hooks read it
with `git show HEAD:tools/verify/stamp.py`), so a change to the checks is judged
by the checks it changes only once it is committed. Stamps and the gate's log
live in the repository's own git folder (.git/verify/), and what the first hook
leaves the gate in the working tree's (.git/verify-commit.json), never in the tree.

    python3 tools/verify/stamp.py install      put the two launchers in .git/hooks
    python3 tools/verify/stamp.py show         what a commit of the index would say now
    python3 tools/verify/stamp.py log [-n 40] [--none]   recent commits and their line
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

KEEP = 300                  # stamps kept; older ones are removed as new ones come
LOOK = 60                   # newest stamps a commit is matched against
EMPTY_TREE = '4b825dc642cb6eb9a060e54bf8d69288fbee4904'
JUDGE = ('tools/verify/', 'REVIEW.md', 'docs/REVIEW.md', 'docs/REVIEW_EVAL.md', '.claude/skills/verify/')     # the checks' own files
APP = ('ledlab/', 'orchestratorgb/', 'deploy/')                                         # what the checks judge
STAGES = ('check', 'regress', 'e2e', 'page', 'live')
MARK = '# rgb-hardware verify launcher'
TRAILER = 'Verified'


def git(root, *args, input=None):
    done = subprocess.run(['git', '-C', str(root), *args], input=input, capture_output=True, check=True)
    return done.stdout


def _lines0(data):
    return [part.decode('utf-8', 'surrogateescape') for part in data.split(b'\0') if part]


def _folder(root):
    common = Path(git(root, 'rev-parse', '--git-common-dir').decode().strip())
    if not common.is_absolute():
        common = Path(root) / common
    return common / 'verify'


def _head(root):
    return _commit(root, 'HEAD')


def _commit(root, name):
    """The commit `name` names, or None."""
    if not name:
        return None
    try:
        return git(root, 'rev-parse', '--verify', '-q', f'{name}^{{commit}}').decode().strip() or None
    except subprocess.CalledProcessError:
        return None


def _parent_of(root, commit):
    """A commit's first parent; '' for a first commit."""
    found = git(root, 'rev-list', '--parents', '-n', '1', commit).decode().split()
    return found[1] if len(found) > 1 else ''


def _is_under(root, base, commit):
    """Whether `base` is one of `commit`'s ancestors."""
    if not base or not commit:
        return False
    return subprocess.run(['git', '-C', str(root), 'merge-base', '--is-ancestor', base, commit],
                          capture_output=True).returncode == 0


def judged(path):
    return path.startswith(JUDGE)


def inside(path, scope):
    """Whether `path` is in a check's part of the tree: one of `scope`'s paths, or under one
    of its folders (a path that ends in /). No scope (None) is the whole tree."""
    return scope is None or any(path == part or (part.endswith('/') and path.startswith(part)) for part in scope)


# The part a live or page stamp written before stamps had parts vouches for:
# a live one for what the services load, as live.py's say; a page one for none,
# since the files the page loaded were not written down (else such a live stamp
# would vouch for a commit of a doc and a test).
UNMARKED = {'live': ('ledlab/', ['ledlab/']), 'page': ("the page's files", [])}


def _scope(stamp):
    """(the name, the paths) of the part of the tree a stamp vouches for, or (None, None)
    for the whole tree."""
    scope = stamp.get('scope')
    if isinstance(scope, dict) and isinstance(scope.get('paths'), list):
        return scope.get('name') or ', '.join(scope['paths']), scope['paths']
    return UNMARKED.get(stamp.get('stage'), (None, None))


# -- what a check saw -----------------------------------------------------------

def begin(root):
    """The content a check is about to see: HEAD, and every path that differs from
    it in the working tree (changed, new and not ignored, or gone), with its blob id
    (None for a path that is gone). Take it before the check starts."""
    root = Path(root)
    entries = _lines0(git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--no-renames'))
    paths = sorted({entry[3:] for entry in entries})
    present = [p for p in paths if (root / p).is_file() and not (root / p).is_symlink()]
    blobs = {}
    if present:
        ids = git(root, 'hash-object', '--no-filters', '--stdin-paths',
                  input='\n'.join(present).encode('utf-8', 'surrogateescape') + b'\n').decode().split()
        blobs = dict(zip(present, ids))
    return {'base': _head(root), 'changed': {p: blobs.get(p) for p in paths}}


def record(root, stage, ok, summary, view=None, judge='tree', scope=None):
    """Write a stamp: `stage` (one of STAGES) passed or not, with `summary`, one plain
    line. `view` is what begin() returned when the check started: a path whose content
    changed while the check ran is left out, so no stamp claims what it did not see.
    `judge` is 'HEAD' when the checks that ran were HEAD's own copy, else 'tree'.
    `scope` is (a name, [paths]) for a check that sees only part of the tree: paths, and
    folders that end in /, as ('ledlab/', ['ledlab/']) for what the services load. The
    stamp vouches for that part alone: every changed path outside it is marked unseen,
    so a reader that knows no scopes never takes it as seen, and line() matches the
    stamp on the commit's paths inside the part and names it."""
    root = Path(root)
    now = begin(root)
    seen = view or now
    part = sorted(scope[1]) if scope else None
    # a path whose content is not the same at the end as at the start (or that is
    # known on one side only, as when another session committed while it ran) is
    # marked unseen, and no commit is covered by it
    changed = {}
    for path in set(seen['changed']) | set(now['changed']):
        before = seen['changed'].get(path, _MISSING)
        after = now['changed'].get(path, _MISSING)
        if before is _MISSING or after is _MISSING or before != after or not inside(path, part):
            changed[path] = 'unseen'            # changed during the run, one side unknown, or not this check's part
        else:
            changed[path] = before
    stamp = {'stage': stage, 'ok': bool(ok), 'summary': ' '.join(str(summary).split()),
             'when': time.time(), 'base': seen['base'], 'changed': changed,
             'judge': judge, 'judge_changed': sorted(p for p in changed if judged(p)),
             'host': os.uname().nodename if hasattr(os, 'uname') else os.environ.get('COMPUTERNAME', '')}
    if scope:
        stamp['scope'] = {'name': scope[0], 'paths': part}
    folder = _folder(root) / 'stamps'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'{time.time_ns()}-{stage}.json'
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(stamp, sort_keys=True))
    os.replace(temporary, path)
    for old in sorted(folder.glob('*.json'))[:-KEEP]:
        old.unlink(missing_ok=True)
    return path


_MISSING = object()


def stamps(root):
    folder = _folder(root) / 'stamps'
    out = []
    for path in sorted(folder.glob('*.json'), reverse=True)[:LOOK]:
        try:
            out.append(json.loads(path.read_text()))
        except (OSError, ValueError):
            continue
    return out


# -- what a commit carries -------------------------------------------------------

def _diff(root, old, new):
    """{path: (blob id or None at `old`, the same at `new`)} for every path that differs
    from `old` to `new` (commits or trees; '' or None for none)."""
    raw = git(root, 'diff-tree', '-r', '-z', '--no-renames', '--raw', old or EMPTY_TREE, new or EMPTY_TREE)
    parts = raw.split(b'\0')
    out = {}
    k = 0
    while k + 1 < len(parts):
        meta, path = parts[k].decode(), parts[k + 1].decode('utf-8', 'surrogateescape')
        k += 2
        fields = meta.lstrip(':').split()
        if len(fields) < 5:
            continue
        out[path] = tuple(None if set(blob) == {'0'} else blob for blob in fields[2:4])
    return out


def carried(root, tree, parent):
    """{path: new blob id or None} for every path the commit changes."""
    return {path: new for path, (_, new) in _diff(root, parent, tree).items()}


def _blobs_at(root, commit, paths, cache):
    """{path: blob id or None} at `commit`, for the paths asked."""
    if not commit:
        return {p: None for p in paths}
    known = cache.setdefault(commit, {})
    wanted = [p for p in paths if p not in known]
    if wanted:
        for p in wanted:
            known[p] = None
        listing = git(root, 'ls-tree', '-r', '-z', '--full-tree', commit, '--', *wanted)
        for entry in _lines0(listing):
            meta, path = entry.split('\t', 1)
            known[path] = meta.split()[2]
    return {p: known[p] for p in paths}


def cover(root, tree, parent, replaces=None):
    """For each stamp, newest first: how much of the commit it saw. Returns the
    commit's {path: blob} and [(stamp, covered paths, missing paths, beside)],
    beside being how many other changes stood in the tree the check saw that this
    commit does not carry. A stamp with a scope is matched on the commit's paths
    inside it alone (both lists empty when the commit has none there). With
    `replaces` (standing()), the commit's paths are those that differ from either
    commit: the hook cannot tell which of the two it stands on."""
    want = carried(root, tree, parent)
    if replaces:
        want.update(carried(root, tree, replaces))
    cache = {}
    out = []
    for stamp in stamps(root):
        _, scope = _scope(stamp)
        mine = [p for p in want if inside(p, scope)]
        changed = stamp.get('changed', {})
        base = _blobs_at(root, stamp.get('base'), [p for p in mine if p not in changed], cache)
        covered, missing = [], []
        for path in mine:
            seen = changed[path] if path in changed else base.get(path)
            (covered if seen == want[path] and seen != 'unseen' else missing).append(path)
        others = [p for p in changed if p not in want and inside(p, scope)]
        in_tree = _blobs_at(root, tree, others, cache) if others else {}
        beside = sum(1 for p in others if changed[p] != in_tree.get(p))
        out.append((stamp, covered, missing, beside))
    return want, out


def _clock(when):
    return time.strftime('%H:%M', time.localtime(when))


def _on_head(root, stamp, parent, want):
    """What the line says of the HEAD a check ran on: '' when the commit stands on what the
    check saw. When a file the commit does not carry (inside the check's part of the tree)
    is not as the check saw it, because a commit between the HEAD the check ran on and the
    one this commit stands on changed it, '[on an older HEAD]', or '[on another HEAD]'
    when the check's HEAD is not under this one: else a commit made after another
    session's commit landed says plain "passed". A session's own
    commit of part of what one check saw, made before this one (as when tools/verify goes
    in a commit of its own), brings nothing the check did not see: no word."""
    base = stamp.get('base') or ''
    if base == parent:
        return ''
    _, scope = _scope(stamp)
    changed = stamp.get('changed', {})
    try:
        between = _diff(root, base, parent)
    except subprocess.CalledProcessError:
        between = None                              # the HEAD it ran on is gone: it cannot be told
    if between is not None and all(path in want or not inside(path, scope) or changed.get(path, old) == new
                                   for path, (old, new) in between.items()):
        return ''
    return 'on an older HEAD' if _is_under(root, base, parent) else 'on another HEAD'


def line(root, tree=None, parent=None, replaces=None):
    """The value of the commit's Verified line, and what the gate needs to know. `parent`
    is what the commit stands on (HEAD when not given; '' for none), `replaces` the commit
    an amend puts a new one in place of (standing()). A stamp of part of the tree is said
    with that part's name: `live passed 15:38 (ledlab/: ...)`, and the commit's files that
    no stamp said here saw are named last (`not seen: ...`; facts['unseen'])."""
    root = Path(root)
    tree = tree or git(root, 'write-tree').decode().strip()
    parent = parent if parent is not None else (_head(root) or '')
    want, matches = cover(root, tree, parent, replaces)
    facts = {'tree': tree, 'paths': sorted(want), 'stages': {}, 'partial': [], 'failed': [], 'unseen': [],
             'judge_and_app': bool(any(judged(p) for p in want) and any(p.startswith(APP) for p in want))}
    if not want:
        return 'none (nothing changed)', facts
    said, seen = [], set()
    for stage in STAGES:
        whole = [m for m in matches if m[0].get('stage') == stage and m[1] and not m[2]]
        if whole:
            stamp, covered, _, beside = whole[0]      # the newest that saw all of it (all of its part)
            seen.update(covered)
            verdict = 'passed' if stamp.get('ok') else 'FAILED'
            name, _ = _scope(stamp)
            words = f"{stage} {verdict} {_clock(stamp['when'])} ({f'{name}: ' if name else ''}{stamp.get('summary', '')})"
            extras = []
            if stamp.get('judge') != 'HEAD' and stamp.get('judge_changed'):
                extras.append('by checks changed in the tree: ' + ', '.join(stamp['judge_changed'][:3]))
            if beside:
                extras.append(f'beside {beside} uncommitted change{"s" if beside != 1 else ""}')
            head = _on_head(root, stamp, parent, want)
            if head:
                extras.append(head)
            if extras:
                words += ' [' + '; '.join(extras) + ']'
            said.append(words)
            facts['stages'][stage] = stamp.get('ok')
            if not stamp.get('ok'):
                facts['failed'].append(stage)
            continue
        some = [m for m in matches if m[0].get('stage') == stage and m[1]]
        if some:
            stamp, covered, missing, _ = max(some, key=lambda m: (len(m[1]), m[0]['when']))
            if stage == 'check':
                seen.update(covered)
                shown = ', '.join(missing[:3]) + (' ...' if len(missing) > 3 else '')
                # a check that failed says so here too (else "1 of 2 files as checked"
                # reads as a pass), with what it found
                failed = '' if stamp.get('ok') else f", and it FAILED ({stamp.get('summary', '')}; not: {shown})"
                words = (f"check partial {_clock(stamp['when'])}: {len(covered)} of {len(want)} files as checked"
                         + (failed or f' (not: {shown})'))
                head = _on_head(root, stamp, parent, want)
                said.append(words + (f' [{head}]' if head else ''))
                facts['partial'] = missing
                if not stamp.get('ok'):
                    facts['failed'].append('check')
    # what no stamp said here saw (a check's partial line names its own): a part's stamp
    # vouches for nothing outside it
    facts['unseen'] = [p for p in sorted(want) if p not in seen and p not in facts['partial']]
    if said and facts['unseen']:
        said.append('not seen: ' + ', '.join(facts['unseen'][:3]) + (' ...' if len(facts['unseen']) > 3 else ''))
    return ('; '.join(said) if said else 'none'), facts


# -- the hooks ---------------------------------------------------------------------

def _has_trailer(message):
    done = subprocess.run(['git', 'interpret-trailers', '--parse'], input=message.encode(), capture_output=True)
    return any(row.lower().startswith(TRAILER.lower() + ':') for row in done.stdout.decode().splitlines())


def _add_trailer(path, value):
    subprocess.run(['git', 'interpret-trailers', '--in-place', '--if-exists', 'addIfDifferent',
                    '--trailer', f'{TRAILER}: {value}', str(path)], check=True, capture_output=True)


def _set_trailer(path, value):
    subprocess.run(['git', 'interpret-trailers', '--in-place', '--if-exists', 'replace',
                    '--trailer', f'{TRAILER}: {value}', str(path)], check=True, capture_output=True)


def standing(root, source='', reused=''):
    """(what the commit being made stands on, the commit it replaces): HEAD and None, or
    for `git commit --amend` HEAD's own parent ('' for none) and HEAD. git tells the hook
    only that another commit's message is used, and which ('commit', and HEAD for an
    amend), so a new commit made with `-C HEAD` (or -c HEAD) is told just as an amend is:
    line() then takes every path that differs from either commit as the commit's own,
    and the line holds whichever it is (judged as an amend alone, a file it put back as
    HEAD's parent had it is not counted, and the line says "passed"). An amend given its
    message with -m or -F is told as any new
    message: it is judged on what it changes from HEAD, and what it keeps of the commit
    it replaces is not judged again."""
    head = _head(root)
    if source == 'commit' and head and _commit(root, reused) == head:
        return _parent_of(root, head), head
    return head or '', None


def _note(root):
    """Where prepare-commit-msg leaves the gate what the commit stands on (only the first
    hook is told of an amend): this working tree's own git folder."""
    return Path(git(root, 'rev-parse', '--absolute-git-dir').decode().strip()) / 'verify-commit.json'


def _noted(root, tree):
    """(parent, replaces) prepare-commit-msg left for this tree; (None, None) for HEAD."""
    try:
        note = json.loads(_note(root).read_text())
        if note.get('tree') == tree:
            return note.get('parent'), note.get('replaces')
    except (OSError, ValueError, AttributeError):
        pass
    return None, None


def prepare(root, message_file, source='', reused=''):
    tree = git(root, 'write-tree').decode().strip()
    parent, replaces = standing(root, source, reused)
    try:
        _note(root).write_text(json.dumps({'tree': tree, 'parent': parent, 'replaces': replaces}))
    except OSError:
        pass                                    # the gate then judges against HEAD
    message = Path(message_file).read_text(errors='surrogateescape')
    if _has_trailer(message):
        if source == 'commit':
            # The message is another commit's (--amend, -c, -C), and so is its line: it
            # holds for the same content on the same parent only: else an amend after an
            # edit keeps "check passed" on content no check saw.
            was = _commit(root, reused)
            if not (was and git(root, 'rev-parse', was + '^{tree}').decode().strip() == tree
                    and _parent_of(root, was) == parent):
                _set_trailer(message_file, line(root, tree, parent, replaces)[0])
        return                                  # the committer said it themself
    rows = message.splitlines(keepends=True)
    own = [k for k, row in enumerate(rows) if row.lower().startswith(TRAILER.lower() + ':')]
    if own:
        # the committer's own line, written in a paragraph of its own: git reads
        # trailers only from the last paragraph, so it is moved there
        value = rows[own[0]].split(':', 1)[1].strip()
        del rows[own[0]]
        Path(message_file).write_text(''.join(rows), errors='surrogateescape')
        _add_trailer(message_file, value)
        return
    value, _ = line(root, tree, parent, replaces)
    _add_trailer(message_file, value)


def _mode(root):
    try:
        text = git(root, 'show', 'HEAD:tools/verify/gate.txt').decode()
    except subprocess.CalledProcessError:
        return 'off'
    for row in text.splitlines():
        row = row.split('#', 1)[0].strip()
        if row:
            return row if row in ('off', 'observe', 'enforce') else 'observe'
    return 'off'


def _verified_value(message):
    done = subprocess.run(['git', 'interpret-trailers', '--parse'], input=message.encode(), capture_output=True)
    for row in done.stdout.decode().splitlines():
        if row.lower().startswith(TRAILER.lower() + ':'):
            return row.split(':', 1)[1].strip()
    return ''


def reasons_to_stop(value, facts):
    why = []
    if value == 'none':
        why.append('no check saw this content: run python3 tools/verify/check.py first, '
                   'or say why not in the message as "Verified: none (<reason>)"')
    if facts.get('failed'):
        why.append('the ' + ' and '.join(facts['failed']) + ' that saw this content failed')
    if facts.get('partial') and 'check' not in facts.get('stages', {}):
        why.append('changed after the check: ' + ', '.join(facts['partial'][:5]))
    if facts.get('unseen') and value and not value.lower().startswith('none'):
        why.append('no check saw ' + ', '.join(facts['unseen'][:5]) + ' (the checks named saw only their own part): '
                   'run python3 tools/verify/check.py, or say why not in the message as "Verified: none (<reason>)"')
    if facts.get('judge_and_app'):
        why.append("a change to the checks (tools/verify, docs/REVIEW.md, the verify skill) lands in a commit "
                   "of its own, never with the app's code it would judge")
    return why


def gate(root, message_file):
    """0 lets the commit go on, 3 stops it (the launcher turns 3 into git's 1)."""
    mode = _mode(root)
    if mode == 'off':
        return 0
    if subprocess.run(['git', '-C', str(root), 'rev-parse', '-q', '--verify', 'MERGE_HEAD'],
                      capture_output=True).returncode == 0:
        return 0                                # a merge: its commits carry their own lines
    message = Path(message_file).read_text(errors='surrogateescape')
    value = _verified_value(message)
    tree = git(root, 'write-tree').decode().strip()
    _, facts = line(root, tree, *_noted(root, tree))
    why = reasons_to_stop(value, facts)
    log = _folder(root) / 'gate.log'
    before = 0
    if why and log.exists():
        for row in log.read_text().splitlines():
            try:
                old = json.loads(row)
            except ValueError:
                continue
            if old.get('tree') == facts['tree'] and old.get('outcome') == 'stopped':
                before += 1
    outcome = 'passed'
    if why:
        if mode == 'observe':
            outcome = 'would stop'
        elif before >= 2:
            outcome = 'let through'
            _set_trailer(message_file, (value or 'none') + ' (let through after two stops)')
        else:
            outcome = 'stopped'
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('a') as stream:
        stream.write(json.dumps({'when': time.time(), 'mode': mode, 'tree': facts['tree'], 'verified': value,
                                 'why': why, 'outcome': outcome, 'paths': facts['paths'][:40]}) + '\n')
    if outcome == 'stopped':
        sys.stderr.write('The commit was stopped by the check gate (tools/verify/gate.txt is "enforce"):\n')
        for reason in why:
            sys.stderr.write(f'  - {reason}\n')
        sys.stderr.write('The same content goes through on its third try.\n')
        return 3
    return 0


LAUNCHER = """#!/bin/sh
{mark}
# Runs tools/verify/stamp.py as HEAD has it; a commit is never held up by this
# launcher itself failing (only by the gate saying so, in its enforce mode).
code=$(git show HEAD:tools/verify/stamp.py 2>/dev/null) || exit 0
python=
for name in python3 python; do      # python3 on Linux; python on Windows' git shell
    if command -v "$name" >/dev/null 2>&1; then python=$name; break; fi
done
[ -n "$python" ] || exit 0
printf '%s\\n' "$code" | "$python" - hook {name} "$@"
status=$?
{tail}
"""


def install(root):
    hooks = Path(git(root, 'rev-parse', '--git-path', 'hooks').decode().strip())
    if not hooks.is_absolute():
        hooks = Path(root) / hooks
    hooks.mkdir(parents=True, exist_ok=True)
    done = []
    tails = {'prepare-commit-msg': 'exit 0',
             'commit-msg': '[ "$status" = 3 ] && exit 1\nexit 0'}
    for name, tail in tails.items():
        path = hooks / name
        if path.exists() and MARK not in path.read_text(errors='replace'):
            raise SystemExit(f'{path} is somebody else\'s hook: not replaced')
        path.write_text(LAUNCHER.format(mark=MARK, name=name, tail=tail))
        path.chmod(0o755)
        done.append(path)
    return done


def history(root, count=40, only_none=False):
    rows = git(root, 'log', f'-n{count}', '--format=%h%x09%s%x09%(trailers:key=Verified,valueonly,separator=%x3B )')
    for row in rows.decode(errors='replace').splitlines():
        sha, subject, value = (row.split('\t') + ['', ''])[:3]
        value = value.strip() or '(no line: before stamps)'
        if only_none and not (value.startswith('none') or value.startswith('(no line')):
            continue
        print(f'{sha}  {value[:110]}\n         {subject[:100]}')


def _top():
    return Path(git(Path.cwd(), 'rev-parse', '--show-toplevel').decode().strip())


def main(argv):
    if argv[:1] == ['hook']:
        try:
            root = _top()
            if argv[1] == 'prepare-commit-msg':
                prepare(root, argv[2], *argv[3:5])
                return 0
            if argv[1] == 'commit-msg':
                return gate(root, argv[2])
        except Exception as error:       # never hold up a commit for the stamp's own fault
            sys.stderr.write(f'verify stamp: {error}\n')
            return 0
        return 0
    import argparse
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = parser.add_subparsers(dest='what', required=True)
    sub.add_parser('install', help='put the launchers in .git/hooks')
    sub.add_parser('show', help="what a commit of the index would say now, and the gate's view")
    log = sub.add_parser('log', help='recent commits and how each was verified')
    log.add_argument('-n', type=int, default=40)
    log.add_argument('--none', action='store_true', help='only those that were not')
    args = parser.parse_args(argv)
    root = _top()
    if args.what == 'install':
        for path in install(root):
            print(f'installed {path}')
    elif args.what == 'show':
        value, facts = line(root)
        print(f'{TRAILER}: {value}')
        why = reasons_to_stop(value, facts)
        print(f'gate ({_mode(root)}):', 'nothing to stop' if not why else '\n  - ' + '\n  - '.join(why))
    elif args.what == 'log':
        history(root, args.n, args.none)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
