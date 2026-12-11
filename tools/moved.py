#!/usr/bin/env python3
"""Brings a PC's own files along after the app's code was given folders and its package the
project's name: its own tests, written against the old names, and its notes, which pair with
pages by their paths.

    python3 tools/moved.py TESTS_FOLDER [--dry]     rewrite this PC's own tests in place
    python3 tools/moved.py --notes NOTES_FOLDER [--dry]
                                                    move the notes of the pages that moved

On 2026-12-11 every module of the app moved into a folder of its kind (ledlab/keeper.py is
orchestratorgb/engine/keeper.py, ledlab/rig_ember.py is orchestratorgb/themes/ember/look.py,
...) and the package took the project's name. The repository's own text followed in the same
commits; a PC's own tests live outside it (~/.local/state/rgb/tests, on Windows
%LOCALAPPDATA%\\rgb-hardware\\tests) and are brought along here, by the same table
(tools/verify/moves.toml) and the same rules that rewrote this repository's tests:

- an import of a module that moved names it where it is (`from ledlab import keeper` is
  `from orchestratorgb.engine import keeper`; a statement whose modules went to different
  folders is parted; a module renamed by its folder keeps its name where it is used:
  `from ledlab import rig_beads` is `from orchestratorgb.themes.beads import look as rig_beads`);
- a file's old path, its dotted name and the package's name, in strings, comments and pages;
- left alone: the names on the wire between PCs (`ledlab-beat-1`, `ledlab-pair-1`), a file at
  a commit (`103b1eb:ledlab/ram.py`), and a file already brought along (it can be run twice).

What it changed is said file by file, and each line it could not settle by words alone; --dry
changes nothing and says the same. It is run once, when a PC takes these commits: a page that a
folder's note now stands in place of (tools/walk/README.md was the walk's page, docs/WALK.md
now) is read as the old page. A note of the PC's pairs with a
page by its path (NOTES_FOLDER/<page>): --notes moves the notes of the pages that moved into
docs/ to their new paths, its first line naming the page where it is now.
"""
import ast
from pathlib import Path
import posixpath
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / 'tools' / 'verify' / 'moves.toml'
OLD, NEW = 'ledlab', 'orchestratorgb'
SUFFIXES = ('.py', '.mjs', '.js', '.md', '.json', '.txt')
THEMES = ('ember', 'beads', 'firefly')
# a theme's file renamed by its folder (step 8), as pages and comments name it without its folder
BY_ITS_NAME = {8: {
    **{f'rig_{t}.py': f'themes/{t}/look.py' for t in THEMES},
    **{f'rig_{t}_screen.py': f'themes/{t}/cooler_screen.py' for t in THEMES},
    **{f'{t}2.py': f'themes/{t}/kept.py' for t in THEMES},
    **{f'key_icons/{t}.py': f'themes/{t}/deck_key.py' for t in THEMES},
    **{f'key_icons/screen_{t}.py': f'themes/{t}/screensaver_key.py' for t in THEMES},
    **{f'pad_keys/{t}.py': f'themes/{t}/pad_keys.py' for t in THEMES},
    **{f'backdrops/{t}.py': f'themes/{t}/backdrop.py' for t in THEMES},
    **{f'cooler_screens/{t}/': f'themes/{t}/cooler_pictures/' for t in THEMES},
    **{f'cooler_screens/{t}.jpg': f'themes/{t}/cooler_still.jpg' for t in THEMES},
    **{f'cooler_screens/{t}': f'themes/{t}/cooler_pictures' for t in THEMES},
    **{f'scenes/{t}/': f'themes/{t}/screensaver/' for t in THEMES},
    **{f'scenes/{t}': f'themes/{t}/screensaver' for t in THEMES},
    **{f'screensaver/scenes/{t}/': f'themes/{t}/screensaver/' for t in THEMES},
    **{f'screensaver/scenes/{t}': f'themes/{t}/screensaver' for t in THEMES},
    'ledlab/rig_<theme>.py': 'ledlab/themes/<theme>/look.py',
    'ledlab/rig_<theme>_screen.py': 'ledlab/themes/<theme>/cooler_screen.py',
    'rig_<theme>.py': 'themes/<theme>/look.py',
    'rig_<theme>_screen.py': 'themes/<theme>/cooler_screen.py',
    'ledlab/cooler_screens/<theme>/': 'ledlab/themes/<theme>/cooler_pictures/',
}}
# what a rewrite of the words cannot settle: a path built from where a module or the test is
# (`Path(x.__file__).parent`, `parents[2]`, `ROOT / 'ledlab'`, a page's `new URL('../ledlab/')`):
# such a line is named for a person to look at
BY_HAND = re.compile(r"__file__|parents?\[|\.parent\.parent|/ '(?:ledlab|orchestratorgb)'|new URL\('\.\./(?:ledlab|orchestratorgb)/"
                     r"|import_module\(f|'cooler_screens'|'(?:ember|beads|firefly)\.jpg'"
                     r"|\bf['\"](?:ledlab|orchestratorgb)\.|ledlab(?!-)")      # a name built in an f-string; an old name left over
PACKAGE = re.compile(r'(?<![\w.\-])(?<![0-9a-f]{7}:)ledlab(?![\w\-])')


def dotted(path):
    """ledlab/a/b.py -> ledlab.a.b; ledlab/a/ -> ledlab.a; None for a file that is no module."""
    if path.endswith('/'):
        return path.rstrip('/').replace('/', '.')
    if not path.endswith('.py'):
        return None
    name = path[:-3].replace('/', '.')
    return name[:-len('.__init__')] if name.endswith('.__init__') else name


def steps():
    """{step: [(from, to)]} from the move table, in the order the steps were made."""
    out = {}
    for move in tomllib.loads(TABLE.read_text(encoding='utf-8'))['moved']:
        out.setdefault(move['step'], []).append((move['from'], move['to']))
    return dict(sorted(out.items()))


class Step:
    """One step of the table, as names in a text."""

    def __init__(self, number, moves):
        self.modmap, self.pathmap = {}, {}
        for old, new in moves:
            self.pathmap[old] = new
            if old.endswith('/'):
                self.pathmap[old.rstrip('/')] = new.rstrip('/')
            if old.startswith(OLD + '/') and (old.endswith('.py') or old.endswith('/')):
                self.modmap[dotted(old)] = dotted(new)
        # a folder every moved file of which went to one folder, under the same names, is named by it too
        folders = {}
        for old, new in moves:
            if not old.endswith('/') and old.count('/') >= 2:
                folders.setdefault(old.rsplit('/', 1)[0], []).append((old, new))
        for folder, pairs in folders.items():
            targets = {new.rsplit('/', 1)[0] for _, new in pairs}
            if len(pairs) > 1 and len(targets) == 1 and all(new.rsplit('/', 1)[1] == old.rsplit('/', 1)[1] for old, new in pairs):
                target = targets.pop()
                self.pathmap.setdefault(folder + '/', target + '/')
                self.pathmap.setdefault(folder, target)
        self.extra = BY_ITS_NAME.get(number, {})
        keys = sorted({**self.pathmap, **self.modmap, **{k.replace('.', '\\.'): v.replace('.', '\\.') for k, v in self.modmap.items()}},
                      key=len, reverse=True)
        self.replace = {**self.pathmap, **self.modmap, **{k.replace('.', '\\.'): v.replace('.', '\\.') for k, v in self.modmap.items()}}
        self.words = re.compile(r'(?<![\w\-])(?<!\w\.)(?<![0-9a-f]{7}:)(' + '|'.join(map(re.escape, keys)) + r')(?![\w\-])') if keys else None
        self.by_name = re.compile(r'(?<![\w\-/.])(' + '|'.join(map(re.escape, sorted(self.extra, key=len, reverse=True)))
                                  + r')(?![\w\-])') if self.extra else None

    # -- names
    def module(self, name):
        """A module's dotted name after this step: the longest moved part of it replaced."""
        parts = name.split('.')
        for n in range(len(parts), 1, -1):
            head = '.'.join(parts[:n])
            if head in self.modmap:
                return '.'.join([self.modmap[head]] + parts[n:])
        return name

    def moved_module(self, name):
        return name in self.modmap

    # -- words
    def words_of(self, line):
        def sub(match):
            word = match.group(1)
            rest = match.string[match.end():match.end() + 2]
            before = match.string[max(0, match.start(1) - 3):match.start(1)]
            if '/' not in word and before.endswith('/') and before != '../':
                return word         # docs/x.md is not the top's x.md: only ../ leads back to the top
            if (word.endswith('.py') or ('/' in word and not word.endswith('/'))) and rest[:1] == '.' and rest[1:2].isalnum():
                return word         # ledlab/deck.py.bak is another file
            return self.replace[word]
        if self.words:
            line = self.words.sub(sub, line)
        if self.by_name:
            line = self.by_name.sub(lambda m: self.extra[m.group(1)], line)
        return line

    # -- import statements
    def from_import(self, node):
        """The lines an ImportFrom becomes (a list), ('rename', written, where) when only its
        module's name changes, or None when it names nothing that moved."""
        if node.level or not node.module or not (node.module == OLD or node.module.startswith(OLD + '.')):
            return None
        groups = {}
        for alias in node.names:
            sub = f'{node.module}.{alias.name}'
            if alias.name != '*' and self.moved_module(sub):
                parent, last = self.module(sub).rsplit('.', 1)
                bound = alias.asname or (alias.name if last != alias.name else None)
                name = last + (f' as {bound}' if bound and bound != last else '')
            else:
                parent = self.module(node.module)
                name = alias.name + (f' as {alias.asname}' if alias.asname else '')
            groups.setdefault(parent, []).append(name)
        original = [a.name + (f' as {a.asname}' if a.asname else '') for a in node.names]
        if len(groups) == 1:
            parent, names = next(iter(groups.items()))
            if names == original:
                return None if parent == node.module else ('rename', node.module, parent)
        return [f'from {parent} import {", ".join(names)}' for parent, names in groups.items()]

    def import_(self, node):
        names, changed = [], False
        for alias in node.names:
            name = self.module(alias.name) if alias.name.startswith(OLD + '.') else alias.name
            changed |= name != alias.name
            names.append(name + (f' as {alias.asname}' if alias.asname else ''))
        return [f'import {", ".join(names)}'] if changed else None

    def statements(self, text):
        """[(first line, last line, new lines)] for each import statement that names what moved."""
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return []
        lines, edits = text.split('\n'), []
        for node in ast.walk(tree):
            new = self.from_import(node) if isinstance(node, ast.ImportFrom) else \
                self.import_(node) if isinstance(node, ast.Import) else None
            if new is None:
                continue
            first, last = node.lineno - 1, node.end_lineno - 1
            if isinstance(new, tuple):
                _, written, where = new
                line = lines[first]
                at = line.find('from ' + written + ' ', node.col_offset)
                if at < 0:
                    continue
                shift = len(where) - len(written)
                out = [line[:at] + 'from ' + where + ' ' + line[at + len('from ' + written + ' '):]]
                for more in lines[first + 1:last + 1]:
                    out.append(' ' * shift + more if shift >= 0 else (more[-shift:] if more[:-shift].strip() == '' else more))
                end = len(out[-1]) - len(lines[last][node.end_col_offset:])
                out[-1] = out[-1][:end] + self.words_of(out[-1][end:])     # a comment or a statement after it
                edits.append((first, last, out))
                continue
            head, tail = lines[first][:node.col_offset], lines[last][node.end_col_offset:]
            if head.strip():
                continue                # a statement sharing its line with another: left as it is
            out = [head + one for one in new]
            out[-1] += self.words_of(tail)
            edits.append((first, last, out))
        return edits

    def written_imports(self, text):
        """`from ledlab... import ...` written in a string or a page (a snippet a test runs)."""
        pattern = re.compile(r'(?<![\w.])from (ledlab(?:\.\w+)*) import (\w+(?: as \w+)?(?:, ?\w+(?: as \w+)?)*)')
        edits = []
        for n, line in enumerate(text.split('\n')):
            def sub(match):
                try:
                    node = ast.parse(match.group(0)).body[0]
                except SyntaxError:
                    return match.group(0)
                new = self.from_import(node)
                if new is None:
                    return match.group(0)
                if isinstance(new, tuple):
                    return match.group(0).replace('from ' + new[1] + ' ', 'from ' + new[2] + ' ', 1)
                return '; '.join(new)
            changed = pattern.sub(sub, line)
            if changed != line:
                edits.append((n, n, [changed]))
        return edits

    def text(self, text, python):
        edits = self.statements(text) if python else []
        taken = {n for first, last, _ in edits for n in range(first, last + 1)}
        edits += [edit for edit in self.written_imports(text) if edit[0] not in taken]
        taken = {n for first, last, _ in edits for n in range(first, last + 1)}
        lines = text.split('\n')
        words = [self.words_of(line) if n not in taken else line for n, line in enumerate(lines)]
        by_first = {first: (last, new) for first, last, new in edits}
        out, k = [], 0
        while k < len(words):
            if k in by_first:
                last, new = by_first[k]
                out.extend(new)
                k = last + 1
            else:
                out.append(words[k])
                k += 1
        return '\n'.join(out)


def brought_along(text, python, table=None):
    """`text` with every old name as it is now: each step of the table in turn, then the
    package's name."""
    for number, moves in (table or steps()).items():
        text = Step(number, moves).text(text, python)
    return PACKAGE.sub(NEW, text)


def tests(folder, dry=False, say=print):
    table, new_text, unread = steps(), {}, []
    for path in sorted(Path(folder).rglob('*')):
        if not path.is_file() or path.suffix not in SUFFIXES or '__pycache__' in path.parts:
            continue
        try:
            text = path.read_text(encoding='utf-8')
        except (UnicodeDecodeError, OSError):
            unread.append(path)
            continue
        new = brought_along(text, path.suffix == '.py', table)
        if new != text:
            new_text[path] = new
    if not dry:
        for path, new in new_text.items():
            path.write_text(new, encoding='utf-8')
    changed = list(new_text)
    for path in unread:
        say(f'not read (not UTF-8 text): {path}')
    for path, new in new_text.items():
        say(f"{'would rewrite' if dry else 'rewritten'}: {path}")
        for n, line in enumerate(new.split('\n'), 1):
            if BY_HAND.search(line):
                say(f'  look at it by hand, line {n}: {line.strip()[:120]}')
    say(f'{len(changed)} files {"would change" if dry else "changed"} in {folder}; then run them '
        '(python3 tools/verify/check.py) and mend what a path built from a module\'s place still finds wrong')
    return changed


def notes(folder, dry=False, say=print):
    """Each note that pairs with a page that moved, moved to the page's new path."""
    folder, moved = Path(folder), []
    pages = [(old, new) for moves in steps().values() for old, new in moves if old.endswith('.md')]
    for old, new in pages:
        source, target = folder / old, folder / new
        if not source.is_file():
            continue
        if target.exists():
            say(f'left: {source} (its page is {new} now, and {target} is there already: put them together by hand)')
            continue
        text = source.read_text(encoding='utf-8')
        head, _, rest = text.partition('\n')
        if head.startswith(f'# Notes for {old}'):
            head = f'# Notes for {new} ({old} until 2026-12-11)' + head[len(f'# Notes for {old}'):]
        moved.append((source, target))
        if not dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(head + '\n' + rest, encoding='utf-8')
            source.unlink()
            here = source.parent
            while here != folder and not any(here.iterdir()):
                here.rmdir()
                here = here.parent
        say(f"{'would move' if dry else 'moved'}: {source} -> {target}")
    return moved


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    dry = '--dry' in args
    if dry:
        args.remove('--dry')
    if args[:1] == ['--notes'] and len(args) == 2:
        notes(args[1], dry)
        return 0
    if len(args) != 1 or args[0].startswith('-'):
        print(__doc__.split('\n\n')[1])
        return 2
    tests(args[0], dry)
    return 0


if __name__ == '__main__':
    sys.exit(main())
