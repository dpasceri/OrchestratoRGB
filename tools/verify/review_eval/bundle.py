#!/usr/bin/env python3
"""Past changes of this project as review cases: the bundle a reviewer is handed.

cases.toml beside this file lists the cases: changes that shipped a bug a later commit
fixed (incidents, each with a one-sentence answer) and changes that stayed clean
(controls). docs/REVIEW_EVAL.md says how a replay is run and scored. This file makes, for one
case, what a reviewer at the time of the change could have seen, and nothing more:

    DIR/diff.patch   the change as `git show --stat --patch` gives it, after its own
                     message, which was written before anything was known of the bug;
                     a line of the message that names a commit made after the change,
                     or matches one of the case's `redact` patterns, is left out
    DIR/tree/        every file as it stood at the change (git archive): no .git, so
                     nothing of the history after it
    DIR/case.json    {"id": the case's bundle name, "message": the change's first line}

The bundle name (r01, r02, ...) says nothing of the case: not its kind and not what
was wrong. Two cases on the same change share one bundle. The patch leaves out the
change's commit id and author, so nothing in it leads to the later history.

    python3 tools/verify/review_eval/bundle.py --list              the cases, one a line
    python3 tools/verify/review_eval/bundle.py CASE --out DIR      one case, by its id or bundle name
    python3 tools/verify/review_eval/bundle.py --all --out DIR     DIR/<bundle name>/ for every
                                                                   control and every incident
                                                                   a reviewer could have found

It reads the project's git history and writes nothing but the folders it is told to
make, each of which must not exist yet (or be empty). --repo names the clone to read
the history from; the default is the one this file is in.
"""
import argparse
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tomllib

HERE = Path(__file__).resolve().parent
CASES = HERE / 'cases.toml'
FINDABLE = ('diff', 'diff+run')         # what a reviewer could find from the change
COMMIT = re.compile(r'\b[0-9a-f]{7,40}\b')


def load(path=CASES):
    """The whole file: its 'draw' (the held-out third) and its list of 'case'."""
    with open(path, 'rb') as f:
        return tomllib.load(f)


def bundled(cases):
    """The cases a bundle is made for: every control, and every incident a reviewer
    could have found from the change."""
    return [c for c in cases if c['kind'] == 'control' or c.get('detectable') in FINDABLE]


def find(cases, name):
    """A case by its id or by its bundle name."""
    for case in cases:
        if name in (case['id'], case.get('blind')):
            return case
    raise LookupError(f'no case is called {name!r} (--list shows them)')


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True).stdout


def top(folder=HERE):
    """The clone this file is in."""
    return Path(git(folder, 'rev-parse', '--show-toplevel').decode().strip())


def later_in(repo, target):
    """A test for a commit id met in the target's message: true when the id names a
    commit that is neither the target nor one of its ancestors and was made after it,
    that is, a piece of the history a reviewer at the time could not have known."""
    made = int(git(repo, 'log', '-1', '--format=%ct', target))

    def later(token):
        try:
            commit = git(repo, 'rev-parse', '--verify', '--quiet', token + '^{commit}').decode().strip()
        except subprocess.CalledProcessError:
            return False                # not a commit here: a number, a colour, a word
        if subprocess.run(['git', '-C', str(repo), 'merge-base', '--is-ancestor', commit, target],
                          capture_output=True).returncode == 0:
            return False
        return int(git(repo, 'log', '-1', '--format=%ct', commit)) > made
    return later


def clean(message, later, redact=()):
    """The message without its lines that name later history (`later` says of a commit
    id whether it does) or match one of the `redact` patterns."""
    kept = [line for line in message.splitlines()
            if not any(re.search(pattern, line) for pattern in redact)
            and not any(later(token) for token in COMMIT.findall(line))]
    return '\n'.join(kept).strip('\n')


def patch(repo, case):
    """diff.patch: the change's date and own message, then its stat and patch."""
    target = case['target']
    date = git(repo, 'log', '-1', '--format=%ad', '--date=rfc', target).decode().strip()
    message = clean(git(repo, 'log', '-1', '--format=%B', target).decode('utf-8', 'replace'),
                    later_in(repo, target), case.get('redact', ()))
    body = git(repo, 'show', '--stat', '--patch', '--format=', '--no-color', '--no-notes', '--no-ext-diff',
               '--no-textconv', target).decode('utf-8', 'replace').lstrip('\n')
    told = ''.join(f'    {line}\n' if line else '\n' for line in message.splitlines())
    return f'Date:   {date}\n\n{told}\n{body}'


def make(repo, case, out):
    """Write one case's bundle into the folder `out`, which must be new or empty."""
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise SystemExit(f'{out} is there already and is not an empty folder: give a new one')
    target = case['target']
    text = patch(repo, case)                    # everything read before anything is written
    archive = git(repo, 'archive', '--format=tar', target)
    subject = git(repo, 'log', '-1', '--format=%s', target).decode('utf-8', 'replace').strip()
    (out / 'tree').mkdir(parents=True, exist_ok=True)
    (out / 'diff.patch').write_text(text, encoding='utf-8')
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(out / 'tree', filter='data')
    told = {'id': case.get('blind', 'r00'), 'message': subject}
    (out / 'case.json').write_text(json.dumps(told, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def listing(cases):
    rows = [(c['id'], c['kind'], c.get('detectable', '-'), c.get('blind', '-'),
             'held out' if c.get('held_out') else '', c['target']) for c in cases]
    width = max(len(r[0]) for r in rows)
    return '\n'.join(f'{r[0]:<{width}}  {r[1]:<8}  {r[2]:<8}  {r[3]:<3}  {r[5]}  {r[4]}'.rstrip() for r in rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Make the bundle a reviewer is handed for a past change.')
    parser.add_argument('case', nargs='?', help="a case's id or its bundle name")
    parser.add_argument('--all', action='store_true', help='every control and every incident a reviewer could have found')
    parser.add_argument('--out', help='the folder to write into (for --all, the bundles go in folders inside it)')
    parser.add_argument('--list', action='store_true', help='print the cases and stop')
    parser.add_argument('--repo', help='a clone of the project with its history (default: the one this file is in)')
    args = parser.parse_args(argv)
    cases = load()['case']
    if args.list:
        print(listing(cases))
        return 0
    if not args.out or args.all == bool(args.case):
        parser.error('give one CASE or --all, and --out')
    repo = Path(args.repo).resolve() if args.repo else top()
    try:
        if args.all:
            groups = {}
            for case in bundled(cases):
                groups.setdefault(case['blind'], []).append(case)
            out = Path(args.out)
            taken = [name for name in groups if (out / name).exists()]
            if taken:
                raise SystemExit(f'{out} already holds {", ".join(sorted(taken))}: give a new folder')
            for name, group in sorted(groups.items()):
                make(repo, group[0], out / name)
                print(f'{name}  {", ".join(c["id"] for c in group)}')
        else:
            case = find(cases, args.case)
            if case not in bundled(cases):
                print(f'{case["id"]}: no reviewer could have found this one from the change '
                      f'(detectable "{case.get("detectable")}"); made anyway, named r00', file=sys.stderr)
            make(repo, case, args.out)
    except subprocess.CalledProcessError as error:
        raise SystemExit(f'git could not read {repo}: {error.stderr.decode(errors="replace").strip()} '
                         '(run it from a clone with the project\'s history, or give --repo)')
    except LookupError as error:
        raise SystemExit(str(error))
    return 0


if __name__ == '__main__':
    sys.exit(main())
