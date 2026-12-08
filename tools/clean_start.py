#!/usr/bin/env python3
"""A clean start for a public repository: the project's files as HEAD has them, in a
new repository of one commit, with none of the history.

    python3 tools/clean_start.py FOLDER --name "NAME" --address ADDRESS [--message TEXT]

Why: every commit of this repository carries the address of whoever made it, and its
history holds what was since taken out of the files (docs/MULTI_MACHINE.md, "The
repository, and going public"). So a public repository does not get this history. It
starts from one commit, and this repository stays the private record.

What it does, in order, and it stops at the first thing that is not so:

1. This checkout is clean: nothing changed, nothing new that git does not ignore. What
   goes into the new repository is HEAD, so what is in the folder must be HEAD.
2. FOLDER is not there yet and lies outside this checkout.
3. The files HEAD tracks are laid out in a folder beside FOLDER, and a new repository
   is begun there, on a branch called main, with nothing of this PC's git settings.
4. That tree is held to the project's rules, every line of it (tools/verify/rules.py),
   and to the sweep for the personal (tools/verify/sweep.py, with the names of the PC
   this runs on). One thing to fix and no repository is made; what is only asked is
   printed for a person to read.
5. One commit is made. Its author and committer are NAME and ADDRESS as given here,
   and nothing else: no default comes from this PC's git settings or from an old
   commit. Its time is written in UTC, so it does not say where it was made.
6. The commit is checked: it holds exactly the files HEAD holds (the same tree, by
   git's own hash), it is the only commit, and the repository knows no other.
7. The folder is given its name, FOLDER.

It adds no remote and pushes nothing: making a repository public is a person's own
act. At the end it says what that person does next. This checkout is only read."""
import argparse
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'verify'))
import rules  # noqa: E402
import sweep  # noqa: E402

MESSAGE = 'OrchestratoRGB: the first commit of the public repository'


class Refused(Exception):
    """Why no repository was made."""


def clean_env(name=None, address=None):
    """git's environment with nothing of this PC's settings in it: no user's or system's
    config, no variable that points git at another repository or names an author. With a
    name and an address, they are the author and the committer, and the time is UTC."""
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    env.update({'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_TERMINAL_PROMPT': '0'})
    if name is not None:
        env.update({'GIT_AUTHOR_NAME': name, 'GIT_AUTHOR_EMAIL': address, 'GIT_COMMITTER_NAME': name,
                    'GIT_COMMITTER_EMAIL': address, 'TZ': 'UTC'})
    return env


def git(folder, *args, env=None, check=True):
    done = subprocess.run(['git', '-C', str(folder), *args], capture_output=True, env=env or clean_env())
    if check and done.returncode:
        raise Refused(f"git {' '.join(args)}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout.decode(errors='replace').rstrip('\r\n')        # a row of git status begins with a space


def _inside(path, folder):
    path, folder = os.path.abspath(path), os.path.abspath(folder)
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def asked(root, dest, name, address):
    """What must hold before anything is made; Refused, saying which, when it does not."""
    for label, value in (('name', name), ('address', address)):
        if not value.strip() or any(sign in value for sign in '<>\n\r\0'):
            raise Refused(f'the {label} is empty, or holds a sign a commit cannot carry in it (<, > or a new line)')
    if git(root, 'rev-parse', '--is-inside-work-tree', check=False) != 'true':
        raise Refused(f'{root} is not a checkout of a repository')
    if os.path.realpath(git(root, 'rev-parse', '--show-toplevel')) != os.path.realpath(root):
        raise Refused(f'{root} is a folder inside a checkout, not the checkout itself')
    changed = git(root, 'status', '--porcelain', '--untracked-files=all')
    if changed:
        rows = changed.splitlines()
        raise Refused('this checkout is not clean: what would go into the new repository is HEAD, and the folder holds '
                      f"other than HEAD ({len(rows)} file(s): {', '.join(row[3:] for row in rows[:5])}"
                      + (' ...' if len(rows) > 5 else '') + '). Commit it or take it away first')
    if os.path.lexists(dest):
        raise Refused(f'{dest} is already there: name a folder that does not exist yet')
    if _inside(dest, root) or _inside(root, dest):
        raise Refused(f'{dest} lies inside this checkout (or around it): name a folder outside it')
    if not os.path.isdir(os.path.dirname(os.path.abspath(dest))):
        raise Refused(f'the folder {os.path.dirname(os.path.abspath(dest))}, in which it is to be made, is not there')


def carried(root, address):
    """True when an old commit of this repository carries the address, as its author's or
    its committer's. Only this one address is looked for: none is listed, none is printed."""
    held = git(root, 'log', '--all', '--format=%ae%n%ce', check=False).lower().split()
    return address.strip().lower() in held


def make(root, dest, name, address, message=MESSAGE, out=print, names=None):
    """The new repository at `dest` from the checkout `root`; Refused, with nothing left
    behind, when it cannot be made as the top of this file says. `names` are the PC's own
    names the sweep looks for (sweep.this_pc() unless given)."""
    root, dest = Path(root).resolve(), Path(os.path.abspath(dest))
    names = sweep.this_pc() if names is None else names
    asked(root, dest, name, address)
    making = dest.with_name(dest.name + f'.making-{os.getpid()}')
    if os.path.lexists(making):
        raise Refused(f'{making} is in the way')
    try:
        making.mkdir()
        files = subprocess.run(['git', '-C', str(root), 'archive', '--format=tar', 'HEAD'], capture_output=True,
                               env=clean_env())
        if files.returncode:
            raise Refused(f"git archive HEAD: {files.stderr.decode(errors='replace').strip()}")
        with tarfile.open(fileobj=io.BytesIO(files.stdout)) as archive:
            archive.extractall(making, filter='data')
        env = clean_env(name, address)
        git(making, 'init', '-q', '-b', 'main', '--template=', env=env)
        git(making, 'add', '-A', env=env)
        found = rules.whole(making)
        said = {(f['path'], f['line']) for f in found if f['rule'] == 'no-addresses'}
        found += [f for f in sweep.check(making, names)     # an address in a doc that both ask about is asked once
                  if not (f['rule'] == 'real-address' and f['level'] == 'ask' and (f['path'], f['line']) in said)]
        stops = sweep.tell(found, out=out)
        if stops:
            raise Refused(f'{stops} thing(s) in the tree to fix first (above): a public repository starts without them')
        git(making, 'commit', '-q', '-m', message, env=env)
        ours, theirs = git(making, 'rev-parse', 'HEAD^{tree}'), git(root, 'rev-parse', 'HEAD^{tree}')
        if ours != theirs:
            raise Refused('the new commit does not hold the files exactly as HEAD has them (its tree is '
                          f'{ours[:12]}, HEAD\'s is {theirs[:12]}): on a system that keeps no "may be run" mark '
                          'for a file this cannot be done')
        commits = git(making, 'log', '--all', '--format=%an%n%ae%n%cn%n%ce%n%ad%n%cd', '--date=format:%z').splitlines()
        if commits != [name, address, name, address, '+0000', '+0000']:
            raise Refused('the new repository does not hold the one commit asked for, by the name and the address '
                          'given and with its time in UTC')
        if git(making, 'remote') or git(making, 'status', '--porcelain', '--untracked-files=all'):
            raise Refused('the new repository names another, or its folder holds more than its commit')
        os.rename(making, dest)
    except BaseException:
        shutil.rmtree(making, ignore_errors=True)
        raise
    count = len(git(dest, 'ls-files').splitlines())
    out('')
    out(f'Made: {dest}')
    out(f'  one commit on main, {git(dest, "rev-parse", "--short", "HEAD")}: "{message}"')
    out(f'  by {name} <{address}>, as author and as committer; its time is in UTC')
    out(f'  {count} files, exactly the files of this checkout\'s HEAD ({git(root, "rev-parse", "--short", "HEAD")}); '
        'none of its history')
    out('  no remote, nothing pushed, and this checkout was only read')
    if carried(root, address):
        out('')
        out('Note: the address you gave is one the old commits of this repository carry. It will be public')
        out('on the new commit. If that is not what you want, delete the new folder and run this again with')
        out('another (GitHub can give you one that is not your mailbox: Settings, Emails).')
    out('')
    out('What you do next yourself (nothing here does it for you):')
    out('  1. Read what is asked above, if anything is: each is a line a person has to judge.')
    out(f'  2. Look at the new repository: git -C {dest} log --stat | head -40')
    out('  3. Make an empty repository on GitHub: no README, no licence and no .gitignore added there.')
    out(f'  4. Tell the new repository where it is: git -C {dest} remote add origin <its address>')
    out(f'  5. Send it: git -C {dest} push -u origin main')
    out('     The tests then run there by themselves (.github/workflows), on Linux and on Windows.')
    out('  6. Only then make it public, in its settings on GitHub.')
    out('From then on work goes into the new repository; this one, with its history, stays private.')
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                     epilog='It adds no remote and pushes nothing. See the top of this file.')
    parser.add_argument('folder', help='where the new repository is made: outside this checkout, and not there yet')
    parser.add_argument('--name', required=True, help="the first commit's author and committer: the name")
    parser.add_argument('--address', required=True, help='and the e-mail address; it will be public')
    parser.add_argument('--message', default=MESSAGE, help=f'the first commit\'s message (default: "{MESSAGE}")')
    args = parser.parse_args(argv)
    for key in [key for key in os.environ if key.startswith('GIT_')]:
        del os.environ[key]                 # run from a hook or a script of git's: nothing here follows where it points
    try:
        make(HERE.parent, args.folder, args.name, args.address, args.message)
    except Refused as why:
        print(f'Nothing was made: {why}.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
