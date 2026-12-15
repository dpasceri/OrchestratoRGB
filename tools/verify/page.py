#!/usr/bin/env python3
"""The 3D page as a person looks at it: every tab drawn and read, and two pages compared.

    python3 tools/verify/page.py shoot --url URL --out DIR [--views pc,desk] [--phone] [--motion] [--freeze] [--root TREE]
    python3 tools/verify/page.py tree --tree PATH [--port P | --ports A-B] [--paint PAINT.json] [--world WORLD.json] [--held]
    python3 tools/verify/page.py diff --old DIR --new DIR --out DIR
    python3 tools/verify/page.py compare --old-tree A --new-tree B --out DIR [--views pc,desk] [--shapes desktop,phone] [--expect desk]

Each prints one JSON report on stdout; plain notes go to stderr. The exit code is 0 when
the report's `ok` is true, 1 when it is not (a verdict on the page), 2 when the command
could not run at all (Chromium did not start, the page did not answer, the screen saver
came, a port or a folder was not free): that is no verdict, and leaves no stamp.

`shoot` loads the page at URL in headless Chromium (tools/verify/page_shot.mjs), presses
each of its tabs as a person does (a click, or a tap on a phone, at the button's middle;
the page's own buttons: pc, front, back, second, second-front, desk, screen, keyboard and
mouse today) and reports for each: whether it drew (the page's `failed` class, a lost
WebGL context, uncaught errors, anything its console says but the two warnings every
load gives, HARMLESS), whether a tap reaches the button, the share of the picture that is
lit, and the picture's path. The page is only read: a request that is not a GET is
stopped and listed. The live page is http://127.0.0.1:27602/case. By default the page is
told the viewer prefers reduced motion and its CSS animations are stopped; --motion
lets it move; --freeze also holds its clock and draws only the frames asked for
(page_shot.mjs, FROZEN), which compare always does.

`tree` stands the viewer up from a folder of this project (a `git archive` of HEAD, the
working tree, a copy) with nothing behind it: no app, no hub, no slave. What the app
would say is made up: the lights from a painting (PAINT.json, as tools/twin.py reads
one; every light lit in its own colours, light by light, when not given), every fan
turning at a speed of its own with its temperature, the deck's twelve key pictures and
its screen, and the slave's colours and its cooler's screen; the monitor shows its
plain glow (read_world says why not the screen saver's copy). What the viewer reads
from this PC itself (the USB sockets, the sticks, the cards, the processor, the
monitor's socket and glass, the saved fans, the slave's map) comes from a world file
read once (WORLD.json; read now when not given). It serves the page from that folder
until its input ends (or Ctrl-C), after printing one JSON line with its address. With
--held the slave's colours and its cooler screen's frame go out once, the moment a
page connects and before its map, as the live viewer sends them while they stand still
(a Time Warp colour hold; a screen whose picture is one still).

A world may name a made-up PC, `desk`: {"parts": [names of ledlab/parts.py], "drawn": [names
of the drawings a build may name], "second": true or false (whether it leads a slave
whose map it holds)}. The viewer is then told that PC as its config and its build would
tell it, and what the app would say holds only that PC's lights and parts; the slave's map
goes out only with "second". `world --parts galleon-100-sd,nightsword-rgb --drawn monitor`
prints such a world (`--parts ''` names none). A tree whose viewer cannot be told what a PC has is refused. A world
without `desk` stands the PC up that has every part and every drawing.

A page that has no tab at all (a PC whose config names nothing the page has a drawing
for) gets one picture as it stands, `page`. It is right when the page says in words that
nothing is drawn (its `nothing-drawn` line): then the picture need not be lit.

`diff` compares two folders of `shoot` pictures, tab by tab: the share of the picture's
pixels that changed by more than a small tolerance, the largest change, and a picture of
the new one with the changes marked.

`compare` is the page's differential test: it reads the world once, stands both folders
up with the same world and painting, shoots both with the page's clock held, at two page
shapes (a desktop window with the page moving: the cameras fly and the fans turn; a
phone with reduced motion), and diffs them shape by shape. A tree against itself gives
the same pictures pixel for pixel; a change shows in the tabs it should and nowhere
else. Every tab that changed must be named in --expect (or --expect all), and every tab
named must have changed, or the report is not ok.

What compare cannot see: the readers of this PC (the world is read once and given to
both trees), how the live viewer relays the engine's frames and works out the
slave's colours (the canvas makes them up), and the Python of the viewer beyond serving
the page. Its stamp vouches only for the page's own files that the page loaded (its
HTML, its modules, three.js); shoot's the same, and only for a tree named with --root
(a running viewer's Python is whatever it last started with). The commit's line names
that part (`page passed 15:40 (the page's files: ...)`, tools/verify/stamp.py), and the
commit's other files are the other checks' to judge.

`shoot` and `compare` leave a stamp (tools/verify/stamp.py) on a git working tree's top:
--root for shoot, the new tree for compare. compare's summary names the old tree it was
held against. A run that passed is stamped only when it drew the whole page: every tab,
at both shapes (compare) and at their own pixels. A run of part of the page (--views,
--shapes, --scale) is stamped only when it failed: a failure in one tab is the page's,
and its summary says what was drawn (else a tree held against itself, one tab at one
shape, or a shoot of one tab, is stamped as passed, and a failure is dropped with its
run). What compare finds is stamped only
when its two sides were held to each other as a stamp says: with the painting of every
light, no looser tolerance, and HEAD itself as the old tree, an old tree whose ledlab/
is the commit the new tree stood on when the run began (a `git archive` of it). Held
otherwise, only a failure of the new page itself to draw (its viewer did not stand up,
or a tab of it was not right) is stamped, since that is the page's whatever it was held
to (else such a failure leaves nothing). A run given a world
(--world) is never stamped, passed or failed: a world not read from this PC then can
leave a light dark on both sides and a change to it unseen (a world from before the
keyboard was listed, and one with no slave in it, each let a changed light pass as
"0 of 9 tabs changed").

The pictures are drawn by headless Chromium, driven by playwright-core under node, both
taken from the project's own folder for them, as orchestratorgb/pc/pictures.py of the checkout these
checks are in says (`python3 -m orchestratorgb.pc.pictures`; `python3 -m orchestratorgb.pc.pictures install` puts
them there); the tool hands their two paths to page_shot.mjs in PAGE_PLAYWRIGHT and
PAGE_CHROMIUM (programs). Where one is missing, nothing is drawn and the command says so in
that module's words. They are drawn on the display card (.claude/skills/verify/SKILL.md), found
each time the tool draws as the PC stands then (display_card: the card a monitor is plugged
in to, or the one that showed the PC's picture at boot); where no such card can be told,
nothing is drawn and the command says why. While the screen saver shows, nothing is drawn:
the commands wait for it to end before each shoot, and the shooter looks about once a
second while Chromium is up and stops drawing the moment it starts (page_shot.mjs,
LOOK_MS).
"""
import argparse
import base64
import importlib.util
import inspect
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]                          # the folder this copy of the checks is in
# Where a file of the app is in a tree laid out either way (layout.py beside this file).
_SPEC = importlib.util.spec_from_file_location('verify_layout', HERE / 'layout.py')
app_files = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(app_files)
SHOOTER = HERE / 'page_shot.mjs'
LOOP = '127.0.0.1'
DRM = '/sys/class/drm'                          # where Linux lists the graphics cards (display_card)
PCI_ADDRESS = re.compile(r'[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]')     # how DRI_PRIME names a card: by this
PORTS = range(27660, 27670)                     # where compare stands its viewers
VIEWS = ('pc', 'front', 'back', 'second', 'second-front', 'desk', 'screen', 'keyboard', 'mouse')     # case-views.js, for --help; the page's own buttons decide
# A pixel is lit when its brightest channel is above this. The page's backdrop is
# #08090b, and the stage behind a canvas that never drew is a gradient up to #0d1618:
# both stay at or under it, so a page whose 3D view drew nothing is lit only where its
# buttons and words are: 0.8 % of a desktop picture, 3.3 % of a phone's (measured
# with the canvas hidden).
LIT_LEVEL = 24
# A tab lit less than this drew nothing. The darkest live tabs seen on one PC, at night with
# the lights at the deck's lowest brightness and its slave off, were lit 8.6 % (desktop, PC)
# and 8.9 % (phone, Desk).
LIT_LEAST = {'desktop': .03, 'phone': .06}
# Two shoots of one page, or compare of a tree against itself, gave the same picture
# pixel for pixel in every tab. A move of one level is let pass: float
# rounding moved by a change that draws the same thing; it is still counted (`moved`)
# and said in the summary. Two levels or more anywhere is a change.
TOLERANCE = 1
# A picture of the page is never pure black over a whole block: the page adds a little
# noise to every pixel it draws (case-view.js, the composite's dither) and its backdrop
# is not black. A block of HOLE × HOLE pixels at (0, 0, 0) is a hole in the drawing:
# seen once in one load of many, a black rectangle over half a phone's Desk tab
# with nothing else wrong (no lost context, no message), the graphics card's own trouble.
HOLE = 16
SAVER_WAIT = 900                                # seconds the commands wait for the screen saver to end
WAITED = 20                                     # seconds between looks at it
# The stream's events a canvas page has before its first picture (page_shot.mjs).
EVENTS = ('lighting-layout', 'lighting', 'usb', 'memory', 'screen', 'display', 'machines', 'layout', 'motion', 'deck', 'deck-screen')
# What the console says on every load of the page in this headless Chromium, and
# nothing else (every load of the live page and of compare's):
# three.js, that the browser compiles shaders one at a time, and the graphics driver,
# that reading pixels back waits for the card (ANGLE's own reads: the page reads none).
# Anything else it says counts: the parts' builders report a part that could not be
# drawn with console.warn and go on without it.
HARMLESS = (re.compile(r'warning: THREE\.WebGLRenderer: KHR_parallel_shader_compile extension not supported\.'),
            re.compile(r'warning: \[\.WebGL-[0-9a-fA-Fx]+\]GL Driver Message \(OpenGL, Performance, GL_CLOSE_PATH_NV, High\): '
                       r'GPU stall due to ReadPixels'))
# The page shapes compare draws: a desktop window with the page moving (cameras fly,
# fans turn, the air streams flow), and a phone told the viewer prefers reduced motion.
SHAPES = {'desktop': {'phone': False, 'motion': True}, 'phone': {'phone': True, 'motion': False}}
MARK = '.page-pictures'                         # a folder of this tool's pictures; nothing else is ever deleted
JUDGE_FILES = ('tools/verify/page.py', 'tools/verify/page_shot.mjs')
SCOPE = "the page's files"                      # what a page stamp vouches for, as the commit's line names it
# what a stamp of a viewer that did not stand up vouches for: the viewer is the tree's
# ledlab/ (fan_map.py and all it loads), and any of it can be what failed
VIEWER = ("the viewer's files", [f'{name}/' for name in app_files.PACKAGES])


def note(text):
    print(text, file=sys.stderr, flush=True)


class Trouble(Exception):
    """A command that cannot run; str() says why, in plain words. No verdict."""


class CouldNotRun(Trouble):
    """The pictures could not be taken at all (page_shot.mjs's `could_not_run`)."""


class Broken(Trouble):
    """The tree checked is what failed (its viewer did not stand up): a verdict on it."""


# The pictures --------------------------------------------------------------------------

def brightest(image):
    """A picture's brightest channel at every pixel ('L')."""
    red, green, blue = image.convert('RGB').split()
    return ImageChops.lighter(ImageChops.lighter(red, green), blue)


def lit_share(picture, level=LIT_LEVEL):
    """The share of a picture's pixels (a path or an image) whose brightest channel is
    above `level`."""
    image = Image.open(picture) if isinstance(picture, (str, Path)) else picture
    counts = brightest(image).histogram()
    return sum(counts[level + 1:]) / max(1, sum(counts))


def holes(picture, size=HOLE):
    """How many `size` × `size` blocks of a picture (a path or an image), on a grid from
    its top left, are pure black."""
    image = Image.open(picture) if isinstance(picture, (str, Path)) else picture
    black = brightest(image).point([255] + [0] * 255)
    width, height = black.size
    if width < size or height < size:
        return 0
    return black.crop((0, 0, width - width % size, height - height % size)).reduce(size).histogram()[255]


def difference(old, new, tolerance=TOLERANCE):
    """Two pictures (images) compared pixel by pixel. Returns ({'size', 'changed' (the
    share of pixels where some channel moved by more than `tolerance`), 'pixels' (how
    many), 'moved' (how many moved at all), 'largest' (the largest move of any channel,
    0 to 255), 'box' (left, top, right, bottom round the changes, or None)}, a mask of the
    changed pixels ('L', 255 where changed)). Pictures of different sizes are wholly
    changed."""
    old, new = old.convert('RGB'), new.convert('RGB')
    if old.size != new.size:
        mask = Image.new('L', new.size, 255)
        return {'size': list(new.size), 'old_size': list(old.size), 'changed': 1.0, 'pixels': new.size[0] * new.size[1],
                'moved': new.size[0] * new.size[1], 'largest': 255, 'box': [0, 0, *new.size]}, mask
    moved = brightest(ImageChops.difference(old, new))
    counts = moved.histogram()
    mask = moved.point([255 if value > tolerance else 0 for value in range(256)])
    pixels = sum(counts[tolerance + 1:])
    largest = max((value for value, count in enumerate(counts) if count), default=0)
    box = mask.getbbox()
    return {'size': list(new.size), 'changed': pixels / max(1, new.size[0] * new.size[1]), 'pixels': pixels,
            'moved': sum(counts[1:]), 'largest': largest, 'box': list(box) if box else None}, mask


def marked(new, mask):
    """The new picture, dimmed, with its changed pixels in magenta, each grown a little
    so that one changed pixel can be seen, and a frame round all of them."""
    base = Image.eval(new.convert('RGB'), lambda value: value * 2 // 5)
    if mask.size != base.size:
        mask = mask.resize(base.size)
    grown = mask.filter(ImageFilter.MaxFilter(5)) if mask.getbbox() else mask
    out = Image.composite(Image.new('RGB', base.size, (255, 0, 200)), base, grown)
    box = mask.getbbox()
    if box:
        left, top, right, bottom = box
        ImageDraw.Draw(out).rectangle([max(0, left - 6), max(0, top - 6), min(base.size[0] - 1, right + 5), min(base.size[1] - 1, bottom + 5)],
                                      outline=(255, 230, 0), width=2)
    return out


def in_order(names):
    """Tab names in the page's order (VIEWS), any other after them by name."""
    return sorted(names, key=lambda name: (VIEWS.index(name) if name in VIEWS else len(VIEWS), name))


def pictures_in(folder):
    """{tab: picture} of a shoot's folder (its <tab>.png files)."""
    return {path.stem: path for path in Path(folder).glob('*.png')}


def own_folder(folder, clear=True):
    """`folder` ready for this tool's pictures: made when missing and marked as this
    tool's (MARK), its earlier pictures removed. A folder that holds files and is not
    marked is refused: this tool deletes only the .png files of a folder it made (else a
    compare whose --out holds the trees deletes them)."""
    folder = Path(folder)
    if folder.exists() and not folder.is_dir():
        raise Trouble(f'{folder} is a file, not a folder for pictures')
    if folder.exists() and not (folder / MARK).exists() and any(folder.iterdir()):
        raise Trouble(f'{folder} holds files this tool did not make: give the pictures a folder of their own')
    folder.mkdir(parents=True, exist_ok=True)
    (folder / MARK).write_text('Pictures made by tools/verify/page.py, which deletes only the .png files in this folder.\n')
    if clear:
        for picture in folder.glob('*.png'):
            picture.unlink()
    return folder


def diff_folders(old, new, out, tolerance=TOLERANCE):
    """The `diff` report of two folders of pictures; marked pictures go into `out`."""
    out = Path(out)
    if out.resolve() in (Path(old).resolve(), Path(new).resolve()):
        raise Trouble('the marked pictures need a folder of their own, not one of the two compared')
    own_folder(out)
    before, after = pictures_in(old), pictures_in(new)
    views, changed, same, missing = [], [], [], []
    for view in in_order(set(before) | set(after)):
        if view not in before or view not in after:
            views.append({'view': view, 'only_in': 'new' if view in after else 'old'})
            missing.append(view)
            continue
        with Image.open(before[view]) as one, Image.open(after[view]) as other:
            facts, mask = difference(one, other, tolerance)
            picture = None
            if facts['pixels']:
                picture = out / f'{view}.png'
                marked(other, mask).save(picture)
        views.append({'view': view, **facts, 'changed': round(facts['changed'], 6), 'marked': str(picture) if picture else None})
        (changed if facts['pixels'] else same).append(view)
    slight = [one['view'] for one in views if one.get('moved') and not one.get('pixels')]
    return {'command': 'diff', 'ok': not missing, 'old': str(old), 'new': str(new), 'out': str(out), 'tolerance': tolerance,
            'changed': changed, 'same': same, 'missing': missing, 'slight': slight, 'views': views,
            'summary': diff_words(changed, same, missing, slight, tolerance)}


def diff_words(changed, same, missing, slight=(), tolerance=TOLERANCE):
    words = f'{len(changed)} of {len(changed) + len(same)} tabs changed' + (f' ({", ".join(changed)})' if changed else '')
    if slight:
        words += f'; within the tolerance of {tolerance}: {", ".join(slight)}'
    if missing:
        words += f'; {len(missing)} drawn on one side only ({", ".join(missing)})'
    return words


# A shoot's report ------------------------------------------------------------------------

def harmless(line):
    return any(pattern.match(line) for pattern in HARMLESS)


def troubling(lines):
    """What the console said that is not HARMLESS: every error, every other warning."""
    return [line for line in lines if not harmless(line)]


def shape_of(shot):
    """A shoot's page shape in words: 'desktop 1600×900, moving'."""
    width, height = shot.get('size') or (0, 0)
    return f"{'phone' if shot.get('phone') else 'desktop'} {width}×{height}, {'moving' if shot.get('motion') else 'still'}"


def judge_shot(shot, lit_of=lit_share, least=None):
    """A page_shot.mjs report made into shoot's: each tab with its lit share, `ok`, and
    `problems` in plain words; the page's own problems; and a summary line."""
    least = LIT_LEAST['phone' if shot.get('phone') else 'desktop'] if least is None else least
    page = []
    if shot.get('crashed'):
        page.append('the page crashed its tab')
    if shot.get('failed'):
        page.append(f'the page failed: {shot.get("error") or "(no words)"}')
    elif not shot.get('ready'):
        page.append('the page never stood' + (f': {shot["error"]}' if shot.get('error') else ''))
    if shot.get('lost'):
        page.append(f'the page lost its WebGL context {shot["lost"]} time(s)')
    said = troubling(shot.get('console', []))
    if said:
        page.append(f'{len(said)} message(s) in the console say something went wrong, the first: {said[0].splitlines()[0][:240]}')
    if shot.get('page_errors'):
        page.append(f'{len(shot["page_errors"])} uncaught error(s)')
    if shot.get('blocked'):
        page.append(f'the page tried to send {len(shot["blocked"])} request(s) that are not reads (stopped)')
    if shot.get('bad_responses'):
        page.append(f'{len(shot["bad_responses"])} request(s) failed')
    if shot.get('missing_events'):
        page.append('the stream never sent ' + ', '.join(shot['missing_events']))
    if shot.get('slow_peak', 0) > .6:
        page.append('frames were slow enough for the page to lower its quality')
    views = []
    for one in shot.get('views', []):
        problems = []
        if one.get('missing'):
            problems.append('the page has no such tab')
        elif not one.get('reached', True):
            problems.append(f'a tap on its button lands on {one.get("under") or "something else"}, not on the button')
        elif not one.get('pressed'):
            problems.append('its button did not stay pressed')
        if one.get('failed'):
            problems.append(f'the page failed: {one.get("error") or "(no words)"}')
        if one.get('lost'):
            problems.append('the WebGL context was lost')
        if troubling(one.get('console', [])):
            problems.append('the console said something went wrong')
        if one.get('page_errors'):
            problems.append('uncaught errors')
        if one.get('slow_peak', 0) > .6:
            problems.append('slow frames: the page may have lowered its quality')
        lit = hole = None
        bare = bool(one.get('tabless'))         # no tab to press: the page as it stands, right when it says nothing is drawn
        if bare and not shot.get('says_nothing'):
            problems.append('the page has no tab and does not say that nothing is drawn')
        if one.get('picture') and Path(one['picture']).exists():
            lit = round(lit_of(one['picture']), 4)
            if lit < least and not bare:
                problems.append(f'only {lit:.1%} of the picture is lit: the 3D view drew nothing there')
            hole = holes(one['picture'])
            if hole:
                problems.append(f'{hole} block(s) of {HOLE} × {HOLE} pixels are pure black: a hole in the drawing')
        elif not one.get('missing') and one.get('reached', True):
            problems.append('no picture was taken')
        # The page draws at the device's pixels, two to a CSS pixel at most (case-view.js, MAX_PIXEL_RATIO).
        expected = [math.floor(size * min(2, shot.get('scale', 1))) for size in shot.get('size', [])]
        if one.get('canvas') and expected and one['canvas'] != expected:
            problems.append(f'the 3D view drew at {one["canvas"][0]} × {one["canvas"][1]}, not {expected[0]} × {expected[1]}: it lowered its quality')
        views.append({'view': one.get('view'), 'ok': not problems, 'problems': problems, 'lit': lit, 'holes': hole, 'picture': one.get('picture'),
                      'tabless': bare,
                      'failed': bool(one.get('failed')), 'lost': one.get('lost', 0), 'console': one.get('console', []),
                      'page_errors': one.get('page_errors', []), 'canvas': one.get('canvas'), 'ms': one.get('ms')})
    ok = not page and bool(views) and all(view['ok'] for view in views)
    bad = [view['view'] for view in views if not view['ok']]
    if views and all(view['tabless'] for view in views):
        summary = 'no tab on the page, which was looked at as it stands: ' + ('it says that nothing is drawn' if not bad else 'not right')
    else:
        summary = (f'{len(views)} tab(s) looked at, ' + ('none failed' if not bad else f'{len(bad)} not right ({", ".join(bad)})')) if views else 'no tab drawn'
    summary += f'; the page: {"; ".join(page)}' if page else ''
    return {'command': 'shoot', 'ok': ok, 'summary': summary, 'shape': shape_of(shot), 'url': shot.get('url'), 'size': shot.get('size'),
            'scale': shot.get('scale'), 'phone': shot.get('phone'), 'software': shot.get('software'), 'motion': shot.get('motion'),
            'frozen': shot.get('frozen'), 'chromium': shot.get('chromium'), 'could_not_run': shot.get('could_not_run') or '',
            'problems': page, 'views': views,
            'page': {key: shot.get(key) for key in ('ready', 'ready_ms', 'failed', 'error', 'lost', 'crashed', 'console', 'page_errors', 'blocked',
                                                     'bad_responses', 'loaded', 'events', 'missing_events', 'views_on_page', 'says_nothing',
                                                     'slow_peak', 'slow_frames')},
            'timings': shot.get('timings', {})}


# The screen saver and the card -------------------------------------------------------------

def saver_showing():
    return subprocess.run(['systemctl', '--user', 'is-active', '--quiet', 'rgb-screensaver']).returncode == 0


def wait_for_saver(limit=SAVER_WAIT, showing=saver_showing, wait=time.sleep, say=note):
    """Wait while the screen saver shows (nothing is drawn beside it). Returns the
    seconds waited; raises Trouble after `limit`."""
    waited = 0
    while showing():
        if waited >= limit:
            raise Trouble(f'the screen saver showed for {waited} s: nothing was drawn (docs/SCREENSAVER.md: never beside it)')
        say('the screen saver shows: waiting for it to end before drawing')
        wait(WAITED)
        waited += WAITED
    return waited


def display_card(drm=DRM):
    """The display card as DRI_PRIME names it ('pci-0000_03_00_0' for the card at 0000:03:00.0),
    found as the PC stands now. The cards that drive a screen are sandbox.display_cards's (the
    card that showed the PC's picture at boot, and any with a monitor plugged in): the same
    cards a test may draw on. Where that is one card, it is the display card; where it is more,
    the one a monitor is plugged in to, or of several such the one that showed the picture at
    boot. Trouble when no card, or no one card, is found: the pictures are never drawn on
    another card instead, whose work may be its own (docs/SCREENSAVER.md: off-screen drawing goes on the
    display card)."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    from sandbox import display_cards       # beside this file

    def device(node):
        return os.path.realpath(os.path.join(drm, os.path.basename(node), 'device'))

    def says(path, word):
        try:
            with open(path) as text:
                return text.read().strip() == word
        except OSError:
            return False

    def monitor_on(node):
        folder = os.path.join(device(node), 'drm')
        try:
            return any(socket_.startswith(card + '-') and says(os.path.join(folder, card, socket_, 'status'), 'connected')
                       for card in os.listdir(folder) for socket_ in os.listdir(os.path.join(folder, card)))
        except OSError:
            return False

    no_other = 'the pictures are drawn on no other card (--software draws without a card)'
    found = display_cards(drm)
    if not found:
        raise Trouble(f'no display card was found: no graphics card in {drm} has a monitor plugged in or showed '
                      f"the PC's picture at boot, and {no_other}")
    if len(found) > 1:
        monitors = [node for node in found if monitor_on(node)]
        booted = [node for node in monitors if says(os.path.join(device(node), 'boot_vga'), '1')]
        if len(monitors) == 1 or len(booted) == 1:
            found = booted if len(booted) == 1 else monitors
        else:
            cards = ', '.join(os.path.basename(device(node)) for node in found)
            raise Trouble(f'more than one card drives a screen ({cards}) and which is the display card cannot be '
                          f'told: {no_other}')
    address = os.path.basename(device(found[0]))
    if not PCI_ADDRESS.fullmatch(address):
        raise Trouble(f'the display card ({found[0]}) is not a PCI card, and DRI_PRIME names a card by its PCI '
                      f'address: {no_other}')
    return 'pci-' + address.replace(':', '_').replace('.', '_')


def programs(run=subprocess.run, say=note):
    """The shooter's two programs, playwright-core and Chromium, from the project's own folder
    for them, as orchestratorgb/pc/pictures.py of the checkout these checks are in says: {PAGE_PLAYWRIGHT,
    PAGE_CHROMIUM}, for the shooter's environment. Asked in a process of its own (`python3 -m
    orchestratorgb.pc.pictures --json` in REPO), so that no ledlab is loaded here: tree and world load the
    ledlab of the tree they stand up. CouldNotRun, in that module's words, where one is missing:
    nothing is drawn then."""
    pictures = app_files.module(REPO, 'pictures')
    if pictures is None:
        raise CouldNotRun(f'{REPO} has no ledlab/pictures.py, which says where the programs the pictures are drawn with are')
    done = run([sys.executable, '-m', pictures, '--json'], cwd=REPO, capture_output=True, text=True, timeout=120)
    try:
        said = json.loads((done.stdout or '').strip().splitlines()[-1])
        whole, playwright, chromium, words = bool(said['whole']), said['playwright'], said['chromium'], str(said['words'])
    except (ValueError, IndexError, KeyError, TypeError, AttributeError):
        raise CouldNotRun(f"{pictures} said nothing that reads (exit {done.returncode}): {(done.stderr or '')[-300:]}") from None
    if not whole:
        missing = CouldNotRun('the programs the pictures are drawn with are not all there, so nothing was drawn:\n' + words)
        say(str(missing))           # in plain lines for a person too, besides the report's `error`
        raise missing
    return {'PAGE_PLAYWRIGHT': str(playwright), 'PAGE_CHROMIUM': str(chromium)}


def drawing_env(software, find=display_card):
    """The shooter's environment: where its two programs are (programs), and the display card
    (DRI_PRIME), or SwiftShader with no card at all (--software), which still names the
    display card where one is found and needs none."""
    env = dict(os.environ)
    env.update(programs())
    try:
        env['DRI_PRIME'] = find()
    except Trouble:
        if not software:
            raise
        env.pop('DRI_PRIME', None)
    return env


# shoot ------------------------------------------------------------------------------------

def shoot(url, out, views=None, phone=False, scale=None, software=False, motion=False, freeze=False, settle_ms=None, events=None,
          run=subprocess.run, say=note):
    """Take the pictures and return shoot's report (see the top of this file). Raises
    CouldNotRun when no verdict could be had."""
    out = own_folder(Path(out).resolve())
    config = {'url': url, 'out': str(out), 'views': list(views or []), 'phone': phone, 'scale': scale or (2 if phone else 1),
              'software': software, 'motion': motion, 'freeze': freeze}
    if settle_ms is not None:
        config['settle_ms'] = settle_ms
    if events is not None:
        config['events'] = list(events)
    done = run(['node', str(SHOOTER), json.dumps(config)], capture_output=True, text=True, env=drawing_env(software), timeout=900)
    for line in (done.stderr or '').splitlines():
        say(line)
    lines = [line for line in (done.stdout or '').splitlines() if line.strip()]
    try:
        shot = json.loads(lines[-1])
    except (IndexError, ValueError):
        raise CouldNotRun(f'the shooter said nothing that reads (exit {done.returncode})') from None
    if shot.get('could_not_run'):
        raise CouldNotRun(f'no pictures could be taken ({shape_of(shot)}): {shot["could_not_run"]}')
    return judge_shot(shot)


# The stamp ----------------------------------------------------------------------------------

def stamps():
    """tools/verify/stamp.py beside this file, or None while it is not there."""
    path = HERE / 'stamp.py'
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location('verify_stamp', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def work_tree(folder):
    """`folder` when it is the top of a git working tree, else None."""
    try:
        top = subprocess.run(['git', '-C', str(folder), 'rev-parse', '--show-toplevel'], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return Path(folder).resolve() if top and Path(top).resolve() == Path(folder).resolve() else None


def head_of(folder):
    """The commit a git working tree's top stands on, or None."""
    if work_tree(folder) is None:
        return None
    done = subprocess.run(['git', '-C', str(folder), 'rev-parse', '-q', '--verify', 'HEAD^{commit}'], capture_output=True, text=True)
    return done.stdout.strip() or None


def holds(folder, repo, commit, part=None):
    """Whether `folder`'s `part` (the app's folder, by default) is `commit`'s (of the repository
    at `repo`), file for file and byte for byte: the page, its modules and the viewer that
    serves them. Python's own __pycache__ folders are left out: a viewer stood up from the
    folder writes them."""
    part = part or app_files.package(folder) or 'ledlab'
    try:
        listing = subprocess.run(['git', '-C', str(repo), 'ls-tree', '-r', '-z', '--full-tree', commit, '--', part],
                                 capture_output=True, check=True).stdout.decode('utf-8', 'surrogateescape')
    except (OSError, subprocess.CalledProcessError):
        return False
    want = {}
    for entry in filter(None, listing.split('\0')):
        meta, path = entry.split('\t', 1)
        want[path] = meta.split()[2]
    folder = Path(folder)
    have = sorted(path.relative_to(folder).as_posix() for path in (folder / part).rglob('*')
                  if not path.is_dir() and '__pycache__' not in path.parts)
    if not want or have != sorted(want):
        return False
    done = subprocess.run(['git', 'hash-object', '--no-filters', '--stdin-paths'], input=''.join(f'{folder / path}\n' for path in have),
                          capture_output=True, text=True)
    return done.returncode == 0 and done.stdout.split() == [want[path] for path in have]


def old_side(old_tree, new_tree, base):
    """compare's old tree in words, and whether it is HEAD itself: 'HEAD (485efeb)' when its
    ledlab/ is `base` (the commit the new tree stood on as the run began), 'itself' when it
    is the new tree's own folder and that is not HEAD's, else the folder."""
    old = Path(old_tree).resolve()
    if base and holds(old, new_tree, base):
        return f'HEAD ({base[:7]})', True
    return ('itself' if old == Path(new_tree).resolve() else str(old)), False


def partly(views=(), shapes=tuple(SHAPES), scale=None):
    """Why a run drew only part of the page, or None. Such a run is stamped when it failed
    (a failure in one tab is the page's, and its summary says what was drawn), never when
    it passed: a pass says every tab draws (else compare and shoot of one tab are
    stamped "page passed")."""
    if views:
        return 'only some tabs were drawn (--views)'
    if set(shapes) != set(SHAPES):
        return 'only some page shapes were drawn (--shapes)'
    if scale is not None:
        return 'the page was not drawn at its own pixels (--scale)'
    return None


def unstamped(paint, tolerance, old, is_head):
    """Why what compare finds is not stamped, or None: its two sides were not held to each
    other as a stamp says (the top of this file). A failure of the new page itself to draw
    is stamped all the same."""
    if paint:
        return 'a painting of its own (--paint) can leave the lights a change shows in dark'
    if tolerance > TOLERANCE:
        return f'a tolerance of {tolerance} lets changes pass as the same'
    if not is_head:
        return f'the old tree is {old}, not HEAD'
    return None


GIVEN_WORLD = ('a world given (--world) is not read from this PC now: a light it leaves out is dark on both sides, '
               'and a change to it unseen')


def world_now(tree, say=note):
    """The world read now from `tree`'s own readers, in a process of its own (`page.py
    world`), as JSON text."""
    done = subprocess.run([sys.executable, str(HERE / 'page.py'), 'world', '--tree', str(tree)], capture_output=True, text=True, timeout=120)
    for line in done.stderr.splitlines():
        say(line)
    if done.returncode:
        raise Trouble(f'the world could not be read from {tree}')
    return done.stdout


def judge_of(root):
    """'HEAD' when the checks that ran are the copy `root`'s HEAD holds, else 'tree'."""
    for path in (HERE / 'page.py', SHOOTER):
        try:
            mine = subprocess.run(['git', 'hash-object', '--no-filters', str(path)], capture_output=True, text=True, check=True).stdout.strip()
            held = subprocess.run(['git', '-C', str(root), 'rev-parse', '-q', '--verify', f'HEAD:tools/verify/{path.name}'],
                                  capture_output=True, text=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return 'tree'
        if mine != held:
            return 'tree'
    return 'HEAD'


def page_files(loaded, root):
    """The project's files a page loaded, from the paths it asked the viewer for, as they are
    named in the tree at `root`: the viewer (fan_map.py) serves /case from case-view.html,
    /assets/three/<name> from vendor/three/<name> and /assets/<name>.js from <name>.js, each
    in the page's folder (ledlab/ before the app's code had folders, its page/ after:
    layout.py). The API's answers are the viewer's Python, which a shoot does not vouch for."""
    files = set()
    page = ((app_files.path(root, 'ledlab/case-view.html') if root else None) or 'ledlab/case-view.html').rpartition('/')[0]
    for path in loaded:
        if path in ('/case', '/case/'):
            first = page + '/case-view.html'
        elif path.startswith('/assets/three/') and '/' not in path[len('/assets/three/'):]:
            first = page + '/vendor/three/' + path[len('/assets/three/'):]
        elif path.startswith('/assets/') and path.endswith('.js') and '/' not in path[len('/assets/'):]:
            first = page + '/' + path[len('/assets/'):]
        else:
            continue
        files.add((app_files.path(root, first) if root else None) or first)
    return files


class Stamp:
    """begin() before the page is loaded, end() with the verdict (stamp.py's begin and
    record). end(seen=files) vouches for those files and this check's own, no others: the
    stamp's part of the tree (stamp.record's scope), named on the commit's line as
    `name` (SCOPE, or VIEWER's for a viewer that did not stand up); every other changed
    path is left unseen."""

    def __init__(self, root, say=note):
        self.module, self.root, self.view, self.say = stamps(), work_tree(root) if root else None, None, say
        self.part = self.apart = None
        if self.module is None:
            self.why = 'no stamp: tools/verify/stamp.py is not there'
        elif not root:
            self.why = 'no stamp: shoot stamps only a tree named with --root'
        elif self.root is None:
            self.why = f'no stamp: {root} is not the top of a git working tree'
        else:
            self.why = None
            self.view = self.module.begin(self.root)

    def withhold(self, why):
        """No stamp for this run, passed or failed: end() says why instead."""
        self.why = self.why or f'no stamp: {why}'

    def held_apart(self, why):
        """The two sides were not held to each other as a stamp says (unstamped()): no stamp
        for what the comparison found, only for a failure of the new page itself to draw."""
        self.apart = self.apart or why

    def partial(self, why):
        """The run draws only part of the page (partly()): a stamp if it fails, none if it
        passes."""
        self.part = self.part or why

    def end(self, ok, summary, seen, drew=True, name=SCOPE):
        """`drew` is False when the new page itself did not draw (its viewer did not stand up,
        or a tab of it was not right)."""
        why = self.why
        if not why and self.apart and drew:
            why = f'no stamp: {self.apart}'
        if not why and ok and self.part:
            why = f'no stamp: {self.part}, and it passed'
        if why:
            self.say(why)
            return why
        scope = (name, sorted(set(seen) | set(JUDGE_FILES)))
        return str(self.module.record(self.root, 'page', ok, summary, view=self.view, judge=judge_of(self.root), scope=scope))


# The world and the painting ----------------------------------------------------------------

def every_light(lights, second=None):
    """A painting that lights every light in its own colours, LED by LED: each light runs
    once round the colour wheel from its own starting hue, so an LED drawn in another's
    place, or a light in another's, shows. `lights` and `second` are {name: LED count}."""
    def wheel(start, count):
        out = []
        for led in range(count):
            hue = (start + led / max(1, count)) % 1
            sector, part = divmod(hue * 6, 1)
            rise, fall = round(255 * part), round(255 * (1 - part))
            out.append([[255, rise, 0], [fall, 255, 0], [0, 255, rise], [0, fall, 255], [rise, 0, 255], [255, 0, fall]][int(sector) % 6])
        return out
    golden = (math.sqrt(5) - 1) / 2
    frame = {'this': {name: wheel(number * golden % 1, count) for number, (name, count) in enumerate(lights.items()) if count > 0}}
    if second:
        frame['second'] = {name: wheel((number + .5) * golden % 1, count) for number, (name, count) in enumerate(second.items()) if count > 0}
    return {'frames': [frame]}


def fitted(painted, count):
    """A light's painted colours as exactly `count` [r, g, b]: one colour for all, a list
    cut or filled out with dark, or None when it is not colours."""
    def colour(value):
        return type(value) is list and len(value) == 3 and all(type(part) is int and 0 <= part <= 255 for part in value)
    if colour(painted):
        return [list(painted)] * count
    if type(painted) is list and painted and all(colour(one) for one in painted):
        return [list(one) for one in painted[:count]] + [[0, 0, 0]] * max(0, count - len(painted))
    return None


def for_lights(painting, lights):
    """A painting with only the lights of `lights` on this PC's side: a made-up PC has fewer
    than were painted, and each one left out needs no note."""
    if type(painting) is not dict:
        return painting
    frames = painting['frames'] if 'frames' in painting else [painting]
    if type(frames) is not list or not frames or type(frames[0]) is not dict or type(frames[0].get('this')) is not dict:
        return painting
    first = {**frames[0], 'this': {name: value for name, value in frames[0]['this'].items() if name in lights}}
    return {**painting, 'frames': [first, *frames[1:]]} if 'frames' in painting else first


def frame_of(painting, lights, second):
    """The first frame of a painting as ({light: colours}, {device: colours}, notes): only
    the lights this tree has, each fitted to its count; a light not named is dark."""
    if type(painting) is not dict:
        raise Trouble('a painting is {"frames": [...]}, or one frame')
    frames = painting['frames'] if 'frames' in painting else [painting]
    if type(frames) is not list or not frames or type(frames[0]) is not dict:
        raise Trouble('a painting has at least one frame')
    notes = [f'only the first of {len(frames)} frames is shown'] if len(frames) > 1 else []
    out = []
    for side, have in (('this', lights), ('second', second or {})):
        painted, colours = frames[0].get(side) or {}, {}
        for name, value in painted.items():
            if name not in have:
                notes.append(f'{side}: no light called {name!r} here, left out')
                continue
            fit = fitted(value, have[name])
            if fit is None:
                raise Trouble(f'{side}, {name}: its colours are one [r, g, b] or a list of them, each part 0 to 255')
            if type(value) is list and value and type(value[0]) is list and len(value) != have[name]:
                notes.append(f'{side}: {name} has {have[name]} lights here, {len(value)} were painted')
            colours[name] = fit
        out.append(colours)
    return out[0], out[1], notes


def read_world(tree, say=note):
    """What the viewer reads from this PC itself, read once with `tree`'s own readers (run
    in a process of its own with that tree first on the path): {'usb', 'memory', 'gpus',
    'cpu', 'display', 'screen', 'layout', 'sizes', 'second', 'lights', 'second_lights',
    'captured', 'notes'}. Nothing is asked of the app, the hub or a slave; nothing is
    written. The monitor is set lit with the screen saver off: its glass shows the plain
    glow, drawn once. The page's copy of the screen saver is drawn only while the glass is
    seen, so the moment it shows in a tab would depend on which earlier frames saw the
    glass: with the cameras flying, a change to one tab's camera would move it in the tabs
    after, and compare would say they changed too."""
    tree = Path(tree).resolve()
    sys.path.insert(0, str(tree))
    fan_map, state = (importlib.import_module(app_files.module(tree, name)) for name in ('fan_map', 'state'))   # the tree's own
    notes = []
    world = {'version': 1, 'captured': time.time(), 'tree': str(tree)}
    readers = {'usb': lambda: fan_map.read_usb(), 'memory': lambda: fan_map.memory_snapshot(), 'gpus': lambda: fan_map.read_gpus(),
               'cpu': lambda: fan_map.read_cpu()}
    for name, read in readers.items():
        try:
            world[name] = read()
        except Exception as error:          # an old tree without one: its page does without
            world[name] = None
            notes.append(f'{name} not read: {error!r}')
    with tempfile.TemporaryDirectory() as scratch:
        kept = state.STATE_DIR / 'displays.json'
        copy = Path(scratch) / 'displays.json'
        if kept.exists():
            shutil.copyfile(kept, copy)         # the monitor's remembered socket, read from a copy: nothing is written
        try:
            world['display'] = fan_map.Displays(copy).read()
        except Exception as error:
            world['display'] = None
            notes.append(f'display not read: {error!r}')
    world['screen'] = {'saver': False, 'scene': None, 'lit': True}
    try:
        world['layout'] = json.loads((state.STATE_DIR / 'fan-layout.json').read_text())
    except (OSError, ValueError):
        world['layout'] = None
        notes.append('no saved fan layout: the page will say its fan map is incomplete')
    try:
        world['sizes'] = fan_map.Sizes(state.STATE_DIR / fan_map.SIZES_FILE).read()
    except Exception:
        world['sizes'] = {}
    world['second'] = None
    try:
        sys.path.insert(0, str(tree / 'tools'))
        import twin     # noqa: E402  (the tree's own: the slave's map as this PC keeps it)
        maps = twin.slave_maps()
        world['second'] = maps[0]['map'] if maps else None
    except Exception as error:
        notes.append(f'the slave\'s map not read: {error!r}')
    world['lights'] = dict(state.LIGHTS)
    world['second_lights'] = {device['name']: device['lights'] for device in world['second']['devices']} if world['second'] else {}
    world['notes'] = notes
    for line in notes:
        say(line)
    return world


def made_up(world):
    """The made-up PC a world names (its `desk`, see the top of this file) as {'parts': [...],
    'drawn': [...], 'second': bool}, or None when it names none: the PC that has every part
    and every drawing then stands. Raises Trouble for a `desk` that is not one."""
    said = world.get('desk')
    if said is None:
        return None

    def names(value):
        return type(value) is list and all(type(name) is str for name in value)
    if type(said) is not dict or set(said) != {'parts', 'drawn', 'second'} or not names(said['parts']) or not names(said['drawn']) \
            or type(said['second']) is not bool:
        raise Trouble('a world\'s `desk` is {"parts": [names], "drawn": [names], "second": true or false}')
    return {'parts': list(said['parts']), 'drawn': list(said['drawn']), 'second': said['second']}


def second_of(world):
    """The slave's map as the world holds it, or None: none was read, or the world's
    made-up PC leads no slave."""
    pc = made_up(world)
    return world.get('second') if pc is None or pc['second'] else None


# What the canvas makes up besides the lights ---------------------------------------------

DECK_REVISION = 'made-up'       # the deck's stills never change while a canvas stands


def fan_readings(channels, qx):
    """The engine's /v1/state as the canvas answers it: every fan of `channels` (and the
    supply's, 25) turning at a speed of its own, just measured, and each QX fan's
    temperature; the deck's stills named. The viewer makes its `motion` event of it
    (fan_map.motion_snapshot), so the page's fans turn, their air streams flow and their
    tags read the speeds."""
    readings = {}
    for number, channel in enumerate((*channels, 25)):
        sample = {'rpm': {'status': 'ok', 'value': 640 + 47 * number, 'sample_age_seconds': 0.0}}
        if channel in qx:
            sample['temperature_c'] = {'status': 'ok', 'value': round(24 + .7 * number, 1), 'sample_age_seconds': 0.0}
        readings[str(channel)] = sample
    return {'observed': {'link_sensors': {'status': 'ok', 'channels': readings}, 'deck': {'revision': DECK_REVISION}}, 'desired': {'scene': None}}


def deck_stills():
    """Made-up pictures for the drawn deck, as the app sends them (/v1/deck's twelve key
    stills, 80 px, and /v1/deck/screen's still, 240 × 128): base64 JPEGs, each key in a
    colour of its own with a light bar at a height of its own, the screen a band of the
    twelve colours. Shapes only, no lettering: the same bytes on every PC with this Pillow."""
    def jpeg(image):
        with io.BytesIO() as out:
            image.save(out, 'JPEG', quality=85)
            return base64.b64encode(out.getvalue()).decode('ascii')
    colours = [tuple(part for part in colour) for colour in every_light({'deck': 12})['frames'][0]['this']['deck']]
    keys = []
    for number, colour in enumerate(colours):
        image = Image.new('RGB', (80, 80), tuple(part // 3 for part in colour))
        draw = ImageDraw.Draw(image)
        draw.rectangle([10, 8 + number * 5, 70, 14 + number * 5], fill=colour)
        draw.ellipse([28, 50, 52, 74], outline=(240, 240, 240), width=3)
        keys.append(jpeg(image))
    screen = Image.new('RGB', (240, 128), (6, 8, 12))
    draw = ImageDraw.Draw(screen)
    for number, colour in enumerate(colours):
        draw.rectangle([4 + number * 19, 40, 19 + number * 19, 88], fill=colour)
    return keys, jpeg(screen)


def deck_answers():
    """(/v1/deck, /v1/deck/screen) as the canvas answers them."""
    keys, screen = deck_stills()
    return ({'revision': DECK_REVISION, 'present': True, 'page': 'main', 'level': 1.0, 'keys': keys, 'names': [None] * 12,
             'dials': {'left': {'sets': 'brightness', 'value': '80%'}, 'right': {'sets': 'fans', 'value': '50%'}}},
            {'revision': DECK_REVISION, 'jpeg': screen, 'width': 240, 'height': 128})


# tree ---------------------------------------------------------------------------------------

def serve_tree(tree, ports, painting, world, say=note, ready=print, stop=None, held=False):
    """Stand the viewer up from `tree` (see the top of this file) on the first of `ports`
    that is free, and serve until `stop` (a threading.Event) is set. Prints one JSON line
    with its address when it stands."""
    tree = Path(tree).resolve()
    if app_files.module(tree, 'fan_map') is None:
        raise Trouble(f'{tree} has no ledlab/fan_map.py: not a folder of this project')
    sys.path.insert(0, str(tree))
    fan_map = importlib.import_module(app_files.module(tree, 'fan_map'))     # the tree's own viewer, serving its own page
    LIGHTS = importlib.import_module(app_files.module(tree, 'state')).LIGHTS
    pc, told = made_up(world), second_of(world)
    accepted = inspect.signature(fan_map.Server.__init__).parameters
    lights, given = dict(LIGHTS), {}
    if pc is not None:
        if not {'has', 'lights'} <= set(accepted):
            raise Trouble(f"{tree}'s viewer cannot be told what a PC has: a made-up PC (the world's `desk`) needs a tree whose viewer can")
        shelf = importlib.import_module(app_files.module(tree, 'parts'))      # the tree's own shelf of parts
        lights = dict(shelf.lights(pc['parts']))
        given = {'lights': tuple(lights.items()), 'has': pc}
        painting = for_lights(painting, lights)
    second_lights = {device['name']: device['lights'] for device in told['devices']} if told else {}
    this, other, notes = frame_of(painting, lights, second_lights)
    state = fan_readings(fan_map.STRAND_ORDER, {channel for channel, fan in fan_map.FANS.items() if fan[1] == 'qx'})
    if pc is not None:
        state['parts'] = list(pc['parts'])       # as the app says them (GET /v1/state): the viewer's motion event goes by it
    deck, deck_screen = deck_answers()

    class Canvas(fan_map.Server):
        """The viewer with nothing behind it: what the app would answer is made up from
        the painting and the made-up readings, and what it would read from the PC from
        the world."""

        def read_engine(self, path):
            if path == '/v1/lighting':
                return {name: {'led_count': count, 'desired': {'mode': 'scene'},
                               'observed': {'status': 'ok', 'rendered_colors': this.get(name) or [[0, 0, 0]] * count}}
                        for name, count in lights.items()}
            if path == '/v1/machines':
                return {'machines': [] if told is None else [{'machine': '1', 'live': True, 'behind': False, 'map': told}]}
            if path == '/v1/state':
                return state
            if path == '/v1/deck':
                return deck
            if path == '/v1/deck/screen':
                return deck_screen
            raise OSError('the canvas has no app behind it')

        def push_frames(self, publish):
            raise OSError('the canvas has no frames but the painted one')

        def stream_screen_pictures(self):
            """Every theme's sheets of the cooler's screen: the canvas has no beat, so no
            theme is in play, and its screen shows the first theme whose sheet is made
            (machine_screen_frame). A tree that sends only the themes in play's sheets
            (screen_sheet.in_play) would send none, and the drawn screen would stay dark."""
            if not getattr(self, 'machine_screens', ()) or not hasattr(self, 'sheets'):
                return {'themes': []}
            return self.sheets.read()

        def machine_lighting(self, engine_ms=0.0):
            machines = []
            for number, plan in self.machine_plans:
                rgb = b''.join(bytes(part for colour in other.get(name) or [[0, 0, 0]] * lights for part in colour)
                               for name, (_, _, lights) in zip(plan['names'], plan['devices']))
                machines.append({'machine': number, 'key': plan['key'], 'rgb': base64.b64encode(rgb).decode('ascii')})
            return {'machines': machines}

        def machine_screen_frame(self):
            """The cooler's screen: one frame of the first theme whose pictures are made,
            the same frame always; None until they are."""
            if not self.machine_screens:
                return None
            for theme in sorted(getattr(self.sheets, 'by_theme', {}) or {}):
                facts = self.sheets.facts(theme)
                if facts:
                    key, _, count = facts
                    return {'machines': [{'machine': number, 'theme': theme, 'key': key, 'frame': count // 3, 'level': 1.0}
                                         for number in self.machine_screens]}
            return None

        def paint(self, stop):
            """Until `stop`: the slave's painted colours and its cooler's screen, ten
            times a second. Each is numbered, so it goes out every time and not only when
            it changes: an older tree's page lets a frame go that comes before the `machines`
            event it belongs to, and a viewer that has stood for an
            earlier page has its plans ready before that event goes out (the slave's
            drawing came out dark in one load of five). Held, both go out once, at connect
            (hold below)."""
            number = 0
            while not held and not stop.wait(.1):
                number += 1
                self.feed.publish_now('machine-lighting', {**self.machine_lighting(), 'painted': number})
                screen = self.machine_screen_frame()
                if screen is not None:
                    self.feed.publish_now('machine-screen', {**screen, 'painted': number})

    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        layout = scratch / 'fan-layout.json'
        if world.get('layout') is not None:
            layout.write_text(json.dumps(world['layout']))
        (scratch / 'fan-sizes.json').write_text(json.dumps({'version': 1, 'sizes': world.get('sizes') or {}}))
        paths = {key: scratch / name for key, name in (('display_path', 'displays.json'), ('sizes_path', 'fan-sizes.json')) if key in accepted}
        canvas = None
        for port in ports:
            try:
                canvas = Canvas((LOOP, port), f'http://{LOOP}:9', layout_path=layout, **paths, **given)
                break
            except OSError:
                continue                        # taken (another viewer, another session's compare): the next
        if canvas is None:
            raise Trouble(f'none of the ports {", ".join(map(str, ports))} is free')
        # What the viewer reads from the PC itself: the world, read once.
        frozen = {'read_usb': 'usb', 'read_memory': 'memory', 'read_gpus': 'gpus', 'read_cpu': 'cpu', 'read_screen': 'screen', 'read_display': 'display'}
        for reader, key in frozen.items():
            if getattr(canvas.feed, reader, None) is None:
                notes.append(f'this tree\'s viewer has no {reader}: left as it is')
            elif world.get(key) is None:
                setattr(canvas.feed, reader, None)
                notes.append(f'{key} is not in the world: its event is not sent')
            else:
                setattr(canvas.feed, reader, lambda value=world[key]: value)
        if held:
            notes.extend(hold(canvas))
        halt = threading.Event()
        threads = [threading.Thread(target=canvas.serve_forever, args=(.05,), daemon=True),
                   threading.Thread(target=canvas.paint, args=(halt,), daemon=True)]
        for thread in threads:
            thread.start()
        for line in notes:
            say(line)
        ready(json.dumps({'command': 'tree', 'ok': True, 'tree': str(tree), 'port': canvas.server_port,
                          'url': f'http://{LOOP}:{canvas.server_port}/case', 'held': held, 'notes': notes}), flush=True)
        try:
            (stop or threading.Event()).wait()
        finally:
            halt.set()
            canvas.shutdown()
            canvas.server_close()


def hold(canvas, wait=time.sleep, clock=time.monotonic):
    """The live viewer's order while the slave's colours and its cooler screen's
    frame stand still (a Time Warp colour hold; a screen whose picture is one still):
    they do not change, so they go out once, the moment a page connects, ahead of its map
    (its plans are ready from an earlier page), and never again. The screen's pictures
    are made first (screen_sheet.py makes them on a thread), so its frame is there to
    send; the notes say when they were not made in a minute."""
    canvas.stream_machines()
    canvas.stream_screen_pictures()
    until = clock() + 60
    while canvas.machine_screens and canvas.machine_screen_frame() is None and clock() < until:
        wait(.1)
    late = bool(canvas.machine_screens) and canvas.machine_screen_frame() is None
    sent = threading.Event()
    subscribe, machines = canvas.feed.subscribe, canvas.feed.read_machines

    def subscribed():
        sent.clear()
        subscribe()
        canvas.feed.publish_now('machine-lighting', canvas.machine_lighting())
        screen = canvas.machine_screen_frame()
        if screen is not None:
            canvas.feed.publish_now('machine-screen', screen)
        sent.set()

    def machines_after():
        sent.wait(5)
        return machines()
    canvas.feed.subscribe, canvas.feed.read_machines = subscribed, machines_after
    return ["held: the cooler screen's pictures were not made in 60 s, so the screen may stay dark"] if late else []


class Viewer:
    """A `tree` in a process of its own, on the first free port of `ports`; stops when
    its input closes."""

    def __init__(self, tree, ports, paint, world, held=False):
        self.process = subprocess.Popen([sys.executable, str(HERE / 'page.py'), 'tree', '--tree', str(tree), '--ports', f'{ports.start}-{ports.stop - 1}',
                                         '--paint', str(paint), '--world', str(world), *(['--held'] if held else [])],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        line = self.process.stdout.readline()
        try:
            self.facts = json.loads(line)
        except ValueError:
            self.facts = {'broken': True}
        if self.facts.get('ok') is not True:
            self.stop()
            words = f'the viewer from {tree} did not stand up' + (f': {self.facts["error"]}' if self.facts.get('error') else '')
            raise (Broken if self.facts.get('broken') else Trouble)(words)
        self.url = self.facts['url']

    def stop(self):
        if self.process.stdin:
            self.process.stdin.close()
        try:
            self.process.wait(15)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()


# compare --------------------------------------------------------------------------------------

def check_places(old_tree, new_tree, out):
    """Refuse a layout where the pictures would land in a tree checked, or a tree in the
    pictures' folder (`--out W` with the trees at W/old and W/new would delete
    both)."""
    out = Path(out).resolve()
    for name, tree in (('old', old_tree), ('new', new_tree)):
        tree = Path(tree).resolve()
        if app_files.module(tree, 'fan_map') is None:
            raise Trouble(f'{tree} has no ledlab/fan_map.py: not a folder of this project')
        if tree == out or out in tree.parents:
            raise Trouble(f'the {name} tree {tree} is inside --out {out}: give the pictures a folder of their own')
        if tree in out.parents:
            raise Trouble(f'--out {out} is inside the {name} tree {tree}: the pictures would be part of what is checked')


def verdict(shots, diffs, expect=()):
    """compare's verdict from its shoot reports and diffs, each {shape: ...} (shots
    {shape: {'old', 'new'}}): (ok, summary, the tabs that changed but were not expected,
    the tabs expected that changed at no shape, the tabs expected). Both pages must draw
    every tab at every shape, both must have the same tabs, every tab that changed (at any
    shape) must be one of `expect` ('all' expects any), and every one of `expect` must
    have changed at some shape."""
    changed = in_order(set().union(*(diff['changed'] for diff in diffs.values())))
    anything = 'all' in expect
    allowed = set(changed) if anything else set(expect)
    unexpected = [view for view in changed if view not in allowed]
    unchanged = [] if anything else in_order(view for view in allowed if view not in changed)
    drew = all(side['ok'] for sides in shots.values() for side in sides.values())
    ok = drew and all(diff['ok'] for diff in diffs.values()) and not unexpected and not unchanged
    parts = []
    for shape, diff in diffs.items():
        sides = shots[shape]
        drawn = (f'{len(sides["new"]["views"])} tabs drawn on both, none failed' if sides['old']['ok'] and sides['new']['ok']
                 else '; '.join(f'{side} page: {sides[side]["summary"]}' for side in ('old', 'new') if not sides[side]['ok']))
        parts.append(f'{sides["new"].get("shape") or shape}: {drawn}; {diff["summary"]}')
    summary = ' | '.join(parts)
    if unexpected:
        summary += f'; not expected: {", ".join(unexpected)}'
    if unchanged:
        summary += f'; expected but unchanged: {", ".join(unchanged)}'
    if changed and not unexpected and not unchanged:
        summary += '; as expected'
    return ok, summary, unexpected, unchanged, sorted(allowed)


def compare(old_tree, new_tree, out, views=None, shapes=tuple(SHAPES), scale=None, software=False, paint=None, world=None, expect=(),
            tolerance=TOLERANCE, held=False, say=note):
    """The differential test (see the top of this file). Returns its report."""
    began = time.monotonic()
    out = Path(out).resolve()
    check_places(old_tree, new_tree, out)
    for shape in shapes:
        if shape not in SHAPES:
            raise Trouble(f'no page shape called {shape!r} (there are: {", ".join(SHAPES)})')
    stamp = Stamp(new_tree, say)
    old, is_head = old_side(old_tree, new_tree, stamp.view['base'] if stamp.view else head_of(new_tree))
    why, part = unstamped(paint, tolerance, old, is_head), partly(views, shapes, scale)
    if world:
        stamp.withhold(GIVEN_WORLD)
    if why:
        stamp.held_apart(why)
    if part:
        stamp.partial(part)
    try:
        return compared(old_tree, new_tree, out, stamp, views, shapes, scale, software, paint, world, expect, tolerance, held, say, began, old)
    except Broken as error:                 # the new tree's viewer did not stand up (an old one's is Trouble)
        stamp.end(False, f'against {old}: could not compare: {error}', VIEWER[1], drew=False, name=VIEWER[0])
        raise


def compared(old_tree, new_tree, out, stamp, views, shapes, scale, software, paint, world, expect, tolerance, held, say, began, old):
    """compare's work once its stamp is begun."""
    own_folder(out, clear=False)
    drawing_env(software)
    timings = {}
    world_path = out / 'world.json'
    if world:
        shutil.copyfile(world, world_path)
    else:
        started = time.monotonic()
        world_path.write_text(world_now(new_tree, say))
        timings['world_s'] = round(time.monotonic() - started, 2)
    facts = json.loads(world_path.read_text())
    paint_path = out / 'paint.json'
    if paint:
        shutil.copyfile(paint, paint_path)
        frame_of(json.loads(paint_path.read_text()), facts['lights'], facts.get('second_lights'))      # a painting that cannot be shown stops here, before either tree is tried
    else:
        paint_path.write_text(json.dumps(every_light(facts['lights'], facts.get('second_lights'))))
    second = second_of(facts)
    screen = bool(second) and any(device.get('kind') == 'cap' for device in second['devices'])
    events = list(EVENTS) + (['machine-lighting'] if second else []) + (['machine-screen', 'machine-screen-pictures'] if screen else [])
    shots = {shape: {} for shape in shapes}
    for side, tree in (('old', old_tree), ('new', new_tree)):
        started = time.monotonic()
        timings[f'saver_wait_{side}_s'] = wait_for_saver(say=say)
        try:
            viewer = Viewer(tree, PORTS, paint_path, world_path, held=held)
        except Broken as error:
            if side == 'new':
                raise
            raise Trouble(f'the old tree: {error}') from None        # no verdict on the new tree
        try:
            for shape in shapes:
                if shape != shapes[0]:
                    wait_for_saver(say=say)
                folder = own_folder(out / shape / side)
                shots[shape][side] = shoot(viewer.url, folder, views=views, phone=SHAPES[shape]['phone'], motion=SHAPES[shape]['motion'],
                                           scale=scale, software=software, freeze=True, events=events, say=say)
        finally:
            viewer.stop()
        timings[f'{side}_s'] = round(time.monotonic() - started, 2)
    started = time.monotonic()
    diffs = {shape: diff_folders(out / shape / 'old', out / shape / 'new', out / shape / 'diff', tolerance) for shape in shapes}
    timings['diff_s'] = round(time.monotonic() - started, 2)
    timings['total_s'] = round(time.monotonic() - began, 2)
    ok, summary, unexpected, unchanged, allowed = verdict(shots, diffs, expect)
    summary = f'against {old}: {summary}'
    loaded = page_files((path for sides in shots.values() for path in sides['new']['page'].get('loaded') or ()), new_tree)
    report = {'command': 'compare', 'ok': ok, 'summary': summary, 'old_tree': str(old_tree), 'old': old, 'new_tree': str(new_tree), 'out': str(out),
              'shapes': list(shapes), 'changed': {shape: diff['changed'] for shape, diff in diffs.items()}, 'unexpected': unexpected,
              'unchanged': unchanged, 'expected': allowed, 'vouched': sorted(loaded), 'world': str(world_path), 'paint': str(paint_path),
              'diffs': diffs, 'shots': shots, 'timings': timings}
    report['stamp'] = stamp.end(ok, summary, seen=loaded, drew=all(shots[shape]['new']['ok'] for shape in shapes))
    return report


# The commands -----------------------------------------------------------------------------------

def ports_of(text):
    """'27660-27669' or '27660' as a range of ports."""
    first, _, last = text.partition('-')
    return range(int(first), int(last or first) + 1)


def stopping(*_):
    """SIGTERM ends a command as Ctrl-C does: the shooter it waits on is killed and a
    viewer it stood up is stopped (else node and Chromium go on drawing after page.py
    is gone)."""
    raise SystemExit(143)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0], epilog='The top of tools/verify/page.py says more.')
    commands = parser.add_subparsers(dest='command', required=True)
    shooting = commands.add_parser('shoot', help='every tab of the page at URL drawn and read')
    shooting.add_argument('--url', required=True, help='the page, e.g. http://127.0.0.1:27602/case (the live one)')
    shooting.add_argument('--out', required=True, help="the folder the pictures go into (this tool's own: made, or one it made before)")
    shooting.add_argument('--views', default='', help='which tabs, with commas (every tab the page has when not given; given, the run is stamped only '
                          'when it fails): ' + ', '.join(VIEWS))
    shooting.add_argument('--phone', action='store_true', help="a phone's page (390 × 680) instead of a desktop window (1600 × 900)")
    shooting.add_argument('--scale', type=float, help='device pixels to a CSS pixel (1 on a desktop, 2 on a phone when not given; given, stamped only '
                          'when it fails)')
    shooting.add_argument('--software', action='store_true', help='draw with SwiftShader instead of the display card')
    shooting.add_argument('--motion', action='store_true', help='let the page move (by default it is told the viewer prefers reduced motion)')
    shooting.add_argument('--settle', type=float, help='seconds the page stands, once the stream has given it everything, before the first picture')
    shooting.add_argument('--freeze', action='store_true', help="hold the page's clock and draw only the frames asked for (compare always does)")
    shooting.add_argument('--root', help='the git working tree whose page files the URL serves, to stamp; no stamp without it')
    comparing = commands.add_parser('compare', help='two folders of this project stood up with one painting, shot and diffed')
    comparing.add_argument('--old-tree', required=True, help='the old side: any folder of this project; only a git archive of HEAD is stamped')
    comparing.add_argument('--new-tree', required=True)
    comparing.add_argument('--out', required=True, help='<shape>/old, <shape>/new and <shape>/diff go in it, with world.json and paint.json')
    comparing.add_argument('--views', default='', help='which tabs, with commas (every tab the page has when not given; given, the run is stamped only '
                           'when it fails): ' + ', '.join(VIEWS))
    comparing.add_argument('--shapes', default=','.join(SHAPES), help='the page shapes, with commas: desktop (moving), phone (still); fewer are stamped '
                           'only when they fail')
    comparing.add_argument('--scale', type=float, help='device pixels to a CSS pixel (1 on a desktop, 2 on a phone when not given; given, stamped only '
                           'when it fails)')
    comparing.add_argument('--software', action='store_true', help='draw with SwiftShader instead of the display card')
    comparing.add_argument('--paint', help='PAINT.json (as tools/twin.py reads one); every light in its own colours when not given (given, not stamped)')
    comparing.add_argument('--world', help='WORLD.json, from an earlier compare; read now from this PC when not given (given, never stamped)')
    comparing.add_argument('--expect', default='', help='the tabs meant to change (each must), with commas, or all')
    comparing.add_argument('--tolerance', type=int, default=TOLERANCE, help='levels a channel may move and count as the same (%(default)s; more, not stamped)')
    comparing.add_argument('--held', action='store_true', help="the slave's colours and cooler screen sent once, ahead of its map (they stand still)")
    treeing = commands.add_parser('tree', help='the viewer from a folder of this project, with nothing behind it')
    treeing.add_argument('--tree', required=True)
    treeing.add_argument('--port', type=int, default=0, help='0: any free port')
    treeing.add_argument('--ports', help='the first free of these, as 27660-27669 (instead of --port)')
    treeing.add_argument('--paint', help='PAINT.json; every light in its own colours when not given')
    treeing.add_argument('--world', help='WORLD.json; read now when not given')
    treeing.add_argument('--held', action='store_true', help="the slave's colours and cooler screen sent once, ahead of its map (they stand still)")
    differing = commands.add_parser('diff', help='two folders of pictures compared tab by tab')
    differing.add_argument('--old', required=True)
    differing.add_argument('--new', required=True)
    differing.add_argument('--out', required=True)
    differing.add_argument('--tolerance', type=int, default=TOLERANCE, help='levels a channel may move and count as the same (%(default)s)')
    worlding = commands.add_parser('world', help="what the viewer reads from this PC itself, read once with a tree's own readers (JSON)")
    worlding.add_argument('--tree', default=str(REPO))
    worlding.add_argument('--parts', help="a made-up PC's parts, with commas ('' for none); with --drawn and --second, the world's `desk`")
    worlding.add_argument('--drawn', help="a made-up PC's drawings, with commas ('' for none)")
    worlding.add_argument('--second', action='store_true', help='the made-up PC leads a slave whose map it holds')
    args = parser.parse_args(argv)
    views = [view for view in getattr(args, 'views', '').split(',') if view]
    if args.command == 'tree':
        return tree_command(args)
    signal.signal(signal.SIGTERM, stopping)
    try:
        if args.command == 'shoot':
            stamp = Stamp(args.root)
            part = partly(views, scale=args.scale)
            if part:
                stamp.partial(part)
            wait_for_saver()
            report = shoot(args.url, args.out, views=views, phone=args.phone, scale=args.scale, software=args.software, motion=args.motion,
                           freeze=args.freeze, settle_ms=None if args.settle is None else round(args.settle * 1000))
            report['summary'] = f'{report["shape"]}: {report["summary"]}'
            report['vouched'] = sorted(page_files(report['page'].get('loaded') or (), args.root))
            report['stamp'] = stamp.end(report['ok'], report['summary'], seen=report['vouched'])
        elif args.command == 'diff':
            report = diff_folders(args.old, args.new, args.out, args.tolerance)
        elif args.command == 'compare':
            report = compare(args.old_tree, args.new_tree, args.out, views=views, shapes=tuple(shape for shape in args.shapes.split(',') if shape),
                             scale=args.scale, software=args.software, paint=args.paint, world=args.world,
                             expect=[view for view in args.expect.split(',') if view], tolerance=args.tolerance, held=args.held)
        else:
            world = read_world(args.tree)
            if args.parts is not None or args.drawn is not None or args.second:
                world['desk'] = {'parts': [name for name in (args.parts or '').split(',') if name],
                                 'drawn': [name for name in (args.drawn or '').split(',') if name], 'second': args.second}
            print(json.dumps(world))
            return 0
    except Broken as error:
        print(json.dumps({'command': args.command, 'ok': False, 'error': str(error), 'verdict': 'the new tree is broken'}))
        return 1
    except (Trouble, OSError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({'command': args.command, 'ok': False, 'error': str(error), 'could_not_run': True}))
        return 2
    print(json.dumps(report))
    return 0 if report['ok'] else 1


def tree_command(args):
    """`tree`: one JSON line once it stands (or says why it cannot), then serves until its
    input ends, SIGTERM or Ctrl-C. `broken` in a failure is a verdict on that tree: its
    own code broke, not a port or a file."""
    stop = threading.Event()
    for name in ('SIGTERM', 'SIGINT'):
        signal.signal(getattr(signal, name), lambda *_: stop.set())
    try:
        world = json.loads(Path(args.world).read_text()) if args.world else read_world(args.tree)
        painting = json.loads(Path(args.paint).read_text()) if args.paint else every_light(world['lights'], world.get('second_lights'))
        if not sys.stdin.isatty():
            threading.Thread(target=lambda: (sys.stdin.read(), stop.set()), daemon=True).start()
        serve_tree(args.tree, ports_of(args.ports) if args.ports else [args.port], painting, world, stop=stop, held=args.held)
        return 0
    except (Trouble, OSError, ValueError) as error:
        print(json.dumps({'command': 'tree', 'ok': False, 'error': str(error), 'broken': False}), flush=True)
        return 2
    except Exception as error:          # the tree's own viewer broke: said, as a verdict on that tree
        print(json.dumps({'command': 'tree', 'ok': False, 'error': f'{type(error).__name__}: {error}', 'broken': True}), flush=True)
        raise


if __name__ == '__main__':
    raise SystemExit(main())
