"""A cooler's screen for the 3D page: each theme's pictures, small, on one sheet.

The round screen on a slave's cooler shows the pictures in orchestratorgb/themes/<theme>/: for the
theme that plays, the frame rig.screen_frame names for the show time (keeper.py). This PC
holds the same pictures, since they travel by git, and can ask the same function. So the
3D page can show what that screen shows without anything coming from that PC: the viewer
says which frame (fan_map.py, the stream's `machine-screen`), and this file gives the
page the pictures themselves (`machine-screen-pictures`): only the sheets of the themes in play
(in_play), sent again when another comes in, since every theme's together are megabytes for
every page that opens.

A sheet is one JPEG: every frame of the theme, shrunk and laid in rows, first frame top
left, so frame n is cell n. A frame is CELL dots across, or less when the theme has so
many that the sheet would be more than SIDE dots a side: then every frame is made
smaller, and none is left out: a theme that picks its own frames jumps from clip to clip,
and the frame before a clip's first is a picture of another clip, which the page would
flash. It is a copy at very low settings, as the drawn monitor's are (docs/VIEWER.md): the
drawn screen is a few dozen dots across on the page, and it must never load a phone.

Nothing here opens a device or asks another machine: it reads this checkout's files.
"""
import base64
import hashlib
import io
import math
from pathlib import Path
import re
import threading

from ..devices import coolerscreen
from ..link import follow
from ..themes import own

CELL = 128              # dots across one picture on a sheet, at the most
SIDE = 1536             # dots a sheet is across and down, at the most: the 600 frames a loop may have are then 61 dots each
QUALITY = 80            # of the sheet's JPEG
# With three loops of 398, 450 and 263 frames, a sheet of 2,048 dots at quality 82 made the
# event 2.7 MB for every page that opens; at these two it is about half that, and the drawn screen is still drawn from
# more dots than it shows in any of the page's views.
NO_PICTURES = {'themes': []}
_NAME = re.compile(r'[a-z][a-z0-9-]{0,23}')


def themes(folder=coolerscreen.PICTURES):
    """The themes that have something for the screen in `folder`, each in a folder of its own
    there: a folder of frames (cooler_pictures/), a still (cooler_still.jpg), or both. Sorted."""
    found = set()
    try:
        for path in Path(folder).iterdir():
            if _NAME.fullmatch(path.name) and ((path / 'cooler_pictures').is_dir() or (path / 'cooler_still.jpg').is_file()):
                found.add(path.name)
    except OSError:
        pass
    if folder is coolerscreen.PICTURES:         # and the live themes of this PC's own that bring some (coolerscreen.theme_folder)
        for theme in own.live():
            if theme.name not in found and ((theme.folder / 'cooler_pictures').is_dir() or (theme.folder / 'cooler_still.jpg').is_file()):
                found.add(theme.name)
    return sorted(found)


def in_play(held, show=None):
    """The themes a screen may show while `held` stands (follow.Following.held: the settings
    that stand and the ones they still fade from, each with its own 'before'), at the show
    time `show`: the one that stands, even before its change begins, and each one under it
    while the fade from it is not over (follow.ROLL and FADE after the change from it was
    chosen). Without a show time, every one it holds. None held: none."""
    if held is None:
        return frozenset()
    level, before = held[:2]
    found = {level['theme']}
    while before is not None and (show is None or show < level['theme_at'] + follow.ROLL + follow.FADE):
        found.add(before['theme'])
        level, before = before, before.get('before')
    return frozenset(found)


def stamp(folder=coolerscreen.PICTURES):
    """Something that changes when the pictures do, cheap enough to ask every second:
    for each theme its frames' folder's, its loop.json's, its first frame's and its still's
    time and size."""
    def of(path):
        try:
            told = path.stat()
            return told.st_mtime_ns, told.st_size
        except OSError:
            return None
    where = {theme: coolerscreen.theme_folder(theme, folder) for theme in themes(folder)}
    return tuple((theme, of(at / 'cooler_pictures'), of(at / 'cooler_pictures' / 'loop.json'),
                  of(at / 'cooler_pictures' / '000.jpg'), of(at / 'cooler_still.jpg'))
                 for theme, at in where.items())


def sheet(theme, folder=coolerscreen.PICTURES, cell=CELL, side=SIDE):
    """One theme's sheet as the `machine-screen-pictures` event carries it, or None when
    the theme has no picture the screen is shown (coolerscreen.theme_loop and
    theme_picture decide, as they do for the real screen): {'theme', 'key', 'rate',
    'count', 'every', 'cell', 'columns', 'rows', 'picture'}. `count` and `rate` are the
    real loop's (1 and 1 for a theme that has a still only); `every` is 1, since every
    frame is on the sheet (a reader shows frame n as cell n // every); `cell` is how many
    dots a frame is across here; `key` names these very pictures, so a frame's number is
    never read against another set."""
    from PIL import Image
    loop = coolerscreen.theme_loop(theme, folder)
    if loop is not None:
        rate, frames = loop
    else:
        still = coolerscreen.theme_picture(theme, folder)
        if still is None:
            return None
        rate, frames = 1, [still]
    every = 1
    columns = math.ceil(math.sqrt(len(frames)))
    rows = math.ceil(len(frames) / columns)
    cell = max(1, min(cell, side // columns))
    page = Image.new('RGB', (columns * cell, rows * cell))
    mark = hashlib.sha256(f'{theme} {rate} {len(frames)} {every} {cell}'.encode())
    for at, jpeg in enumerate(frames):
        mark.update(hashlib.sha256(jpeg).digest())
        with Image.open(io.BytesIO(jpeg)) as picture:
            picture.draft('RGB', (2 * cell, 2 * cell))          # the decoder hands it over at half size or a quarter: quicker, and as good at this size
            small = picture.convert('RGB').resize((cell, cell), Image.LANCZOS)
        page.paste(small, (at % columns * cell, at // columns * cell))
    out = io.BytesIO()
    page.save(out, 'JPEG', quality=QUALITY)
    return {'theme': theme, 'key': mark.hexdigest()[:8], 'rate': rate, 'count': len(frames), 'every': every, 'cell': cell,
            'columns': columns, 'rows': rows, 'picture': 'data:image/jpeg;base64,' + base64.b64encode(out.getvalue()).decode('ascii')}


def sheets(folder=coolerscreen.PICTURES):
    """The `machine-screen-pictures` event: every theme's sheet. A theme whose sheet
    cannot be made is left out, and the page shows that screen dark."""
    made = []
    for theme in themes(folder):
        try:
            one = sheet(theme, folder)
        except Exception:
            one = None
        if one is not None:
            made.append(one)
    return {'themes': made}


class Sheets:
    """The sheets, made once and again only when the pictures change, never on the
    thread that asks: read() gives the ones last made at once (none before the first
    are), and starts the making when stamp() says the pictures are others; `made` is
    called with the new ones when they are ready. facts() is what a frame is picked
    with."""

    def __init__(self, folder=coolerscreen.PICTURES, made=None):
        # The folder as handed, never a copy of it: themes() and coolerscreen.theme_folder
        # look among this PC's own themes only for coolerscreen.PICTURES itself.
        self.folder, self.made = folder, made
        self.lock = threading.Lock()
        self.value, self.stamp, self.making = NO_PICTURES, None, False
        self.by_theme = {}

    def read(self, themes=None):
        """The sheets last made: all of them, or only those of `themes` (the same order)."""
        now = stamp(self.folder)
        with self.lock:
            if now != self.stamp and not self.making:
                self.making = True
                threading.Thread(target=self._make, args=(now,), daemon=True, name='viewer-screen-sheets').start()
            value = self.value
        return value if themes is None else {'themes': [one for one in value['themes'] if one['theme'] in themes]}

    def _make(self, stamped):
        try:
            value = sheets(self.folder)
        except Exception:
            value = NO_PICTURES
        with self.lock:
            self.value, self.stamp, self.making = value, stamped, False
            self.by_theme = {one['theme']: (one['key'], one['rate'], one['count']) for one in value['themes']}
        if self.made is not None:
            self.made(value)

    def facts(self, theme):
        """(the sheet's key, frames a second, how many frames) for a theme whose sheet is
        made, or None."""
        return self.by_theme.get(theme)
