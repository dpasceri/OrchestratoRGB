"""What the deck's keys show of a PC's own themes, asked of the deck's own code.

Four keys of the deck wear a theme with no file of the theme's (orchestratorgb/themes/own.py):
the number pad's key and page, the dictation's key and the bars of its page, the screen
saver's key and the Time Warp page's theme key. facts(folder) starts a program that is told
`folder` as the PC's themes (own.FOLDER), as the theme tool does, so the deck's lists are
made as the app makes them, and gives back for each theme in it what those keys then show:
measured on the pictures the deck would be sent, never on a table of colours.

A helper, not a test: tests/test_own_themes.py holds a made-up theme to it, and a PC's own
test may hold the PC's themes to it.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

CODE = r'''
import contextlib, io, json
from PIL import ImageStat
from orchestratorgb.devices.deck import controls, deck_icons, dictation, dictation_art, key_icons, numpad, pad_keys, warp_keys
from orchestratorgb.themes import own

def colour(img, mask=None):
    return [round(v) for v in ImageStat.Stat(img, mask).mean]

def strongest(img):
    """The most coloured point of a picture: the one whose three numbers stand furthest apart."""
    data = img.tobytes()
    return list(max((data[at:at + 3] for at in range(0, len(data), 3)), key=lambda p: max(p) - min(p)))

out = {}
for theme in own.live():
    name, said = theme.name, io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        art = dictation.Art()
        door, talk = numpad.DoorKey(), dictation.DoorKey(art)
        door.pictures(name, 1.0, 100.0, {})
        talk.pictures(name, True, 1.0, 100.0, {})
        page = numpad.PageKeys()
        page.pictures(numpad.Pad(True, 0.0), name, True, 1.0, 100.0)
        seven = pad_keys.picture(name, '7')
        sign = pad_keys.tinted_sign('7').point(lambda v: 255 if v > 200 else 0)
        left, top, right, bottom = sign.getbbox()
        loud = dictation.Levels((1.0,) * dictation.BANDS, (1.0,) * dictation.BANDS, 1.0)
        glass = art.panel(dictation.theme_of(name), loud, 'listening', 1.0, 1.0)
        bar = dictation_art._bar_x(5) + dictation_art.BAR_W // 2          # a bar that is not behind Back
        key = art.door(name)
        bank = deck_icons.IconBank(start=False)         # as the app's bank draws a key, keeping nothing
        bank._add(f'screen_{name}')
        icon = controls.screen_icon(name, bank.missing)
        toggle = deck_icons.ToggleKey(bank, controls.SCREEN_KEY)
        toggle.pictures(icon, True, 1.5, 1.0, 100.0, {})
        still = bank.image(icon, 27) if bank.has(icon) else None
        out[name] = {
            'two': own.two(theme),
            'pad': pad_keys.style(name), 'pad door': door.steady.get(numpad.KEY), 'pad page': sorted({tag[1] for tag in page.steady.values()}),
            'pad sizes': [list(pad_keys.picture(name, label).size) for label in pad_keys.LABELS],
            'pad top': seven.getpixel(((left + right) // 2 - 12, top + 1)), 'pad foot': seven.getpixel(((left + right) // 2 - 12, bottom - 2)),
            'pad seven': colour(seven), 'pad failed': name in pad_keys._failed,
            'talk': dictation.theme_of(name), 'talk door': talk.steady.get(dictation.KEY),
            'talk foot': glass.getpixel((bar, dictation_art.FOOT - 1)), 'talk top': glass.getpixel((bar, dictation_art.HEAD + 1)),
            'talk key': key.getpixel((26 + 2 * 23 + 8, 132 - 104 + 1)), 'talk failed': sorted(art.failed),
            'screen': icon, 'screen key': toggle.steady.get(controls.SCREEN_KEY), 'screen made': key_icons.two_of(f'screen_{name}'),
            'screen light': colour(still) if still else None,
            'screen print': deck_icons.fingerprint(f'screen_{name}'),
            'warp': strongest(warp_keys.theme(name, False)), 'warp plain': strongest(warp_keys.theme('cycle', False)),
            'warp door': strongest(warp_keys.door(name, 1.0)),
        }
        out[name]['said'] = said.getvalue()
out['beads'] = {'pad seven': colour(pad_keys.picture('beads', '7')), 'screen light': colour(key_icons.load('screen_beads')[1](1.5))}
print(json.dumps(out))
'''


def facts(folder):
    """{theme: what the deck's keys show of it} for the themes in `folder`, and under 'beads'
    what the project's standing theme shows in two of the same places."""
    from orchestratorgb.themes import own
    done = subprocess.run([sys.executable, '-c', CODE], capture_output=True, text=True, cwd=ROOT,
                          env={**os.environ, own.FOLDER: str(folder)})
    if done.returncode != 0:
        raise AssertionError(done.stdout + done.stderr)
    return json.loads(done.stdout.strip().splitlines()[-1])
