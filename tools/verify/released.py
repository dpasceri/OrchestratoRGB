"""Which files of a tree a release holds, and which it does not.

git leaves a file or a folder that is marked `export-ignore` (in a .gitattributes file) out
of every archive it makes of a tree (`git archive`). Where a tree is handed on as an
archive, what is marked is no part of the release, and the checks judge what a release
holds: rules.py, sweep.py, docclaims.py and the checklist pass a marked file over. git
itself says which files those are (`git check-attr`), so no check keeps a folder's name.

    kept_out(root, paths)                  those of `paths`, each from the root, that no release holds
    kept_out(root, paths, source='HEAD')   the same, by the marks a commit has (git 2.40 or newer)

A file is out when it is marked, or when a folder it lies in is: git leaves a marked folder
out whole, whatever its files say for themselves.

A mark keeps a file out of an archive and out of nothing else. A push, a clone and a fork
carry it like any file, so a marked file belongs only in a repository that is itself
private, and what leaves that repository for the public leaves it as an archive.

Which marks are read. A release is an archive of a commit, and reads that commit's marks.
The commit to come is the index, so a file the index has is asked of the index, and a mark
counts for it once the mark is staged; a new file, which the index does not have yet, is
asked of the working tree. One case is seen a commit late: a mark deleted on the disk and
not staged still stands in the index, and a commit made with -a takes it away. git also
reads its own info/attributes and the user's attributes file, which no clone has: a mark
made there keeps a file out of this PC's archives alone.

What this is not. A marked file is passed over for what a release must not hold, never for
what git itself must not hold: a file named like a key's or the PIN's stops a change
wherever it lies (checklist.kept_out never asks here about one), and rules.py and sweep.py
still look in a marked file for a key block and a token. And a tree that has no git cannot
be asked: git raises, and what a caller does then is the caller's to say (docclaims.py,
where it walks a tree).
"""
import os
import subprocess

ATTRIBUTE = 'export-ignore'


def _folders(path):
    """The folders `path` lies in, the outermost first, each ending in / as git names a folder."""
    parts = path.split('/')[:-1]
    return ['/'.join(parts[:k]) + '/' for k in range(1, len(parts) + 1)]


def _git(root, *args, input=None):
    return subprocess.run(['git', '-C', str(root), *args], input=input, capture_output=True, check=True).stdout


def _out(root, paths, *how):
    """Those of `paths` that are marked, or lie in a marked folder, by the marks `how` names
    (git check-attr's own: --cached, --source=...; none for the working tree's)."""
    if not paths:
        return set()
    asked = list(dict.fromkeys([*paths, *(folder for path in paths for folder in _folders(path))]))
    # -z: names go in and come out byte for byte, each ended by a NUL; the answer is name, attribute, value
    said = _git(root, 'check-attr', *how, '-z', '--stdin', ATTRIBUTE,
                input=b''.join(os.fsencode(name) + b'\0' for name in asked)).split(b'\0')
    marked = {os.fsdecode(said[k]) for k in range(0, len(said) - 2, 3) if said[k + 2] == b'set'}
    return {path for path in paths if path in marked or any(folder in marked for folder in _folders(path))}


def kept_out(root, paths, source=None):
    """The set of those `paths` that git keeps out of a release of the tree at `root`: by the
    marks of the commit or tree `source` names, or, with none named, by the index's for a
    file the index has and the working tree's for a new one. subprocess.CalledProcessError
    where git cannot say (no repository there, or a git too old to be asked of a commit)."""
    paths = [path for path in dict.fromkeys(paths) if path]
    if not paths:
        return set()
    if source:
        return _out(root, paths, f'--source={source}')
    staged = {os.fsdecode(name) for name in _git(root, 'ls-files', '-z', '--cached').split(b'\0') if name}
    return (_out(root, [path for path in paths if path in staged], '--cached')
            | _out(root, [path for path in paths if path not in staged]))
