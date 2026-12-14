#!/usr/bin/env python3
"""Print fun facts about this project, OrchestratoRGB, measured fresh from the code and
the live app.

    python3 tools/funfacts.py          # lines appear one by one (for filming)
    python3 tools/funfacts.py --fast   # everything at once

This file is what the page says. tools/funfacts_page.py lays it out (in a colour
terminal big enough, one screen: the masthead's big numbers beside the logo, the
panels in columns under it; anywhere else, top to bottom) and tools/funfacts_art.py
draws the ORCHESTRATORGB logo and Corsair's sails getting pwned.

Read-only: it reads the repository, /proc and /sys, the app's own constants, this PC's
own settings (what its deck's keys open, which themes play their new look), and the GET
endpoints of the app and of the 3D page's server. It never opens a device or changes a
setting.

The page speaks of what this PC has, of the PCs it leads and of the desk, as they are
found when it runs, and leaves out what nothing it reads can tell. Where each number
comes from:

- measured this run: the lights, the frame rates, memory and processor on this PC,
  the fans' speed, the lines of code, the tests, the commits;
- read this run from the app and the 3D page's server: this PC's parts and the
  drawings on its page (GET /api/topology), the map of each PC it leads, with each
  fan's size (GET /api/machines, else the app's GET /v1/machines, which has no
  sizes), and what this PC's build stands in the other PC (GET
  /assets/case-build.js);
- read this run from the app's own code (CODE): the timings and counts it runs by,
  the fans the twelve fans' stage is drawn with (stage_fans) and the order a change
  of theme takes (switch_order);
- facts of a product, kept here by product (from the web, SOURCES, kept for checking
  and not printed): what it costs at Corsair, what comes in its box, which maker's
  app it needs, a monitor's size and speed.
"""

from collections import namedtuple
import datetime
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import funfacts_page as page  # the layout, in this folder
from funfacts_page import FAINT, LABEL, NOTE, TEXT, VALUE, Panel, Stat

ROOT = Path(__file__).resolve().parents[1]
API = 'http://127.0.0.1:27600'          # the app
VIEWER = 'http://127.0.0.1:27602'       # the 3D page's server (python3 -m orchestratorgb.page.fan_map)
# What counts is what is in the project: the files git tracks, in the lines and in the size,
# and the project's own two services, in the memory and the processor.
CGROUPS = {  # label: the service's cgroup
    'engine': '/sys/fs/cgroup/user.slice/user-{uid}.slice/user@{uid}.service/app.slice/rgb-app.service',
    '3D view': '/sys/fs/cgroup/user.slice/user-{uid}.slice/user@{uid}.service/app.slice/rgb-viewer.service',
}

# --- Products: facts of a product, kept by product ----------------------------------
# Which of them a PC has is never written here: it is read each run (measure()).

ICUE_DISK_MB = 1500            # a third-party estimate of iCUE's installed size
PRICES_AS_OF = 'November 2026'
SOURCES = [  # where the figures from the web came from, read in PRICES_AS_OF where no line says otherwise; not printed
    'iCUE size: techdows.com/download-corsair-icue-for-pc-windows-11-10-mac.html',
    'Fan prices: corsair.com US store, single-fan listings (CO-9051001-WW, CO-9051003-WW, CO-9051017-WW,'
    ' CO-9051025-WW, CO-9051027-WW, CO-9051049-WW)',
    'Card lighting app: aorus.com/graphics-cards/gv-r9070xtaorus-e-16gd/support (GIGABYTE Control Center)',
    'Board lighting app: msi.com/Motherboard/MAG-B550-TOMAHAWK-MAX-WIFI (Mystic Light, in MSI Center)',
    'Keyboard price and apps: corsair.com/us/en/galleon-100-sd (FAQ: Web Hub; Elgato Stream Deck software)',
    'Keyboard number pad: corsair.com/explorer/gamer/keyboards/galleon-100-sd/ ("In HARDWARE MODE, the left dial ...")',
    'Keyboard dial lights: corsair.com/explorer/gamer/keyboards/corsair-galleon-100-sd-rgb-lighting-for-the-dials/',
    'Board lighting app: drivers.softpedia.com/downloadTag/X570%20AORUS%20XTREME%20RGB%20Fusion%20Utility',
    'Cases: corsair.com US: FRAME 5000D RS black CC-9011307-WW $189.99 (the base black FRAME 5000D);'
    ' 7000D AIRFLOW CC-9011218-WW $289.99 list',
    'Cold Air Intake Kit: corsair.com US, FRAME 5000 Series Cold Air Intake Kit CC-8901145-WW $49.99 (the white listing)',
    'Power supplies: corsair.com US, HX1500i SHIFT CP-9020269-NA $449.99, HX1200i SHIFT CP-9020267-NA $399.99;'
    ' each "the first CORSAIR power supply to feature an iCUE LINK System Hub"',
    'Cooler: corsair.com US, iCUE LINK TITAN 360 RX LCD CW-9061023-WW $219.99 list ($189.99 on sale)',
    'Cooler, in its box: three iCUE LINK RX120 RGB fans and an iCUE LINK System Hub (jbhifi.com.au listing of'
    ' CW-9061023-WW; Corsair\'s "TITAN RX RGB AIOs: everything you need to know": every TITAN RX comes with RX'
    ' RGB fans)',
    'Mouse: NIGHTSWORD RGB CH-9306011-NA, $79.99 at launch (techpowerup.com review); Corsair now sells it'
    ' only as its Revival Series',
    'Mousepad: corsair.com US, MM700 RGB Extended 3XL CH-9417080-WW $119.99',
    'Headset stand: ST100 RGB CA-9011167-NA, $79.99 regular price at US shops (altex.com, lttpartners.com)',
    'Light towers: corsair.com US, LT100 Smart Lighting Towers Starter Kit CD-9010002-NA $149.99, the price in'
    ' the page\'s own data, where Corsair calls it discontinued (read December 2026)',
]

# A product: what it is sold as, Corsair's US list price (None: no price is kept for it
# alone), and what comes in its box besides it ({a fan's model: how many}).
Product = namedtuple('Product', 'name price box', defaults=(None, None))

# A fan by its model, named as the 3D page names the kinds it draws (case-fans.js,
# FAN_KINDS), in the order the bill lists them. A hub says QX, LX or RX and no size: the
# size is the drawing's (the twelve fans' stage) or the PC's own word on the mapper.
FAN_MODELS = {
    'QX120': Product('QX120 RGB', 54.99),
    'QX140': Product('QX140 RGB', 59.99),
    'LX120': Product('LX120 RGB', 44.99),
    'LX140': Product('LX140 RGB', 49.99),
    'LXR120': Product('LX120-R RGB', 44.99),
    'RX120': Product('RX120 RGB'),       # no price for one alone: it is counted where a cooler's box brings it
}
# The products a drawing on this PC's page is of (GET /api/topology, desk.draws;
# orchestratorgb/page/drawings.py says what each drawing is).
BY_DRAWING = {
    'frame-5000d': (Product('FRAME 5000D case', 189.99), Product('Cold Air Intake Kit', 49.99)),
    'power-supply': (Product('HX1500i SHIFT power supply, a hub built in', 449.99),),
}
# The product on the desk that a part of this PC's drives (its config's `parts`; orchestratorgb/devices/parts.py).
BY_PART = {
    'galleon-100-sd': Product('GALLEON 100 SD keyboard', 349.99),      # its launch price; $299.99 on sale
    'nightsword-rgb': Product('NIGHTSWORD RGB mouse', 79.99),
    'mm700-rgb': Product('MM700 RGB Extended 3XL mousepad', 119.99),
    'st100-rgb': Product('ST100 RGB headset stand', 79.99),
    'lt100-starter-kit': Product('LT100 Smart Lighting Towers starter kit', 149.99),
}
# A mapped PC's case, by the kind of case its map names (orchestratorgb/map/kinds.py, CASES).
BY_CASE = {'7000d': Product('7000D AIRFLOW case', 289.99)}
# What a build stands in the other PC (its part `second-pc`; orchestratorgb/pc/build.py, SECOND_PC),
# by the place and the name the build gives it, in the order the bill lists them.
BY_BUILD = {
    ('cooler', 'titan-360'): Product('TITAN 360 RX LCD cooler, 3 RX120 fans and a hub in its box', 219.99,
                                     {'RX120': 3}),
    ('supply', 'hx1200i'): Product('HX1200i SHIFT power supply, a hub built in', 399.99),
}
WHAT_STANDS = ('supply', 'board', 'memory', 'cooler', 'card')     # the build's places that hold a product

# The X570 AORUS XTREME (the part `x570-aorus-xtreme`): its top-left cover is six lights the chip only
# sets as one (docs/HARDWARE.md, "The board's light chip"), so the app lists the board as three.
BOARD_COVER_LEDS = 6
# The LT100 starter kit has 46 LEDs per tower. The app gives the whole base one colour
# and each of the 26 spots up the post its own (docs/PARTS.md).
LT100_TOWERS = 2
LT100_LEDS_EACH = 46
# A board a build stands in the other PC, by its name there: its own lights, which the
# slave lights as one and its map does not list (docs/windows/board.md).
BOARD_LIGHTS_THERE = {'b550-tomahawk': 1}
# A monitor by the name of its drawing (orchestratorgb/page/drawings.py): pixels across and down, frames
# a second, and whether it is an OLED (docs/HARDWARE.md, "Device constraints").
MONITORS = {'monitor': (5120, 2160, 165, True)}
# The screen saver's budget: the middle frame's time on the display card, at 5120 × 2160
# (docs/SCREENSAVER.md).
WALLPAPER_BUDGET_MS = 4.5

# --- Read from the app's own code ---------------------------------------------------

# As last read, for when the app's modules do not load where this runs;
# from_the_code() reads them again each run.
CODE = dict(
    switch_s=1.9,              # engine.SWITCH_S: a theme change, from the key to the last light (with the sample build)
    lcd_hz=18,                 # engine.LCD_HZ: the deck's screen
    lcd_lead_ms=50,            # engine.LCD_LEAD_S: how far ahead of the fans it is drawn
    ring_hz=30,                # engine.RING_HZ: the dial rings
    beat_hz=4,                 # 1 / beatlink.EVERY
    fan_dial=(10, 100, 2),     # controls.FAN_MIN, FAN_MAX, STEP_FAN: the fans' dial, percent
    coolant=((40, 0), (42, 80), (45, 100)),  # keeper.NET: the keeper's own rule for a hot coolant
    warp_gain=5,               # timewarp.GAIN: a frozen fan is sent this much more light
    warp_ms=(25, 21),          # timewarp.HOLD_BASE_MS, HOLD_FAN_MS: what a change costs at the hub
    warp_places=7,             # len(warp_page.TURNS): the left dial's places while Time Warp is on
    warp_colours=9,            # len(warp_menu.COLORS)
    strip=13,                  # case_strip.STRIP_LEN: the case strip's real lights (the app lists 64 places)
    tornado_hold_s=4,          # tornado.ARM_S
    rest_min=30,               # monitor.REST_AFTER_S: the screen saver this long on a lit monitor, and it sleeps
)


def from_the_code(strict=False):
    """The app's own numbers, from its modules (loading them opens nothing). A checkout
    mid-edit may not load: the page then goes on with the numbers as last read, and with
    strict the failure is raised instead (the test's way of seeing a name that is gone)."""
    code = dict(CODE)
    sys.path.insert(0, str(ROOT))
    try:
        from orchestratorgb.link import beatlink
        from orchestratorgb.devices import case_strip, monitor
        from orchestratorgb.devices.deck import controls, tornado, warp_menu, warp_page
        from orchestratorgb.engine import engine, keeper, timewarp
        code.update(
            switch_s=engine.SWITCH_S, lcd_hz=engine.LCD_HZ, lcd_lead_ms=round(1000 * engine.LCD_LEAD_S),
            ring_hz=engine.RING_HZ, beat_hz=round(1 / beatlink.EVERY),
            fan_dial=(controls.FAN_MIN, controls.FAN_MAX, controls.STEP_FAN), coolant=tuple(keeper.NET),
            warp_gain=round(timewarp.GAIN), warp_ms=(round(timewarp.HOLD_BASE_MS), round(timewarp.HOLD_FAN_MS)),
            warp_places=len(warp_page.TURNS), warp_colours=len(warp_menu.COLORS),
            strip=case_strip.STRIP_LEN, tornado_hold_s=round(tornado.ARM_S),
            rest_min=round(monitor.REST_AFTER_S / 60))
    except Exception:
        if strict:
            raise
    finally:
        sys.path.remove(str(ROOT))
    return SimpleNamespace(**code)


def own_rpms(path=None):
    """The fans' speeds on this PC's own hubs, as the app last wrote them down in its log
    (keeper.log's reading line: "AB12 fans at 50 %: 1000 980 rpm", a pump's after the fans');
    [] where none was written."""
    try:
        if path is None:
            sys.path.insert(0, str(ROOT))
            try:
                from orchestratorgb.engine.state import STATE_DIR
            finally:
                sys.path.remove(str(ROOT))
            path = STATE_DIR / 'keeper.log'
        lines = Path(path).read_text(errors='ignore').splitlines()[-400:]
    except Exception:
        return []
    for line in reversed(lines):
        if ' fans at ' in line and line.rstrip().endswith(' rpm'):
            speeds = []
            for fans in re.findall(r'\w{4} fans at \S+ %: ([^;,]*?)(?:, pump [^;]*?)? rpm', line):
                speeds += [int(n) for n in fans.split() if n.isdigit() and int(n) > 0]
            return speeds
    return []


def new_looks():
    """The themes this PC plays in their new look, the one made for the whole rig
    (orchestratorgb/themes/rig.py's trial; the others play the kept look), or None when
    that cannot be read."""
    sys.path.insert(0, str(ROOT))
    try:
        from orchestratorgb.themes import rig
        from orchestratorgb.engine.state import STATE_DIR
        if not (STATE_DIR / rig.TRIAL_FILE).exists():    # a PC that never chose has no look it kept
            return None
        return set(rig.read_trial(STATE_DIR / rig.TRIAL_FILE)['new'])
    except Exception:
        return None
    finally:
        sys.path.remove(str(ROOT))


# What a launcher key's picture is called on the page (orchestratorgb/devices/deck/key_icons, NAMES).
PICTURES = {'claude': 'Claude', 'chatgpt': 'ChatGPT', 'terminal': 'a terminal'}


def launchers():
    """What the deck's second row opens on this PC, left to right, by each key's picture
    (None for an empty key; its config's `launchers`, orchestratorgb/pc/config.py), or None where
    the config cannot be read."""
    sys.path.insert(0, str(ROOT))
    try:
        from orchestratorgb.pc import config
        held, _ = config.read()
        return [entry[0] if entry else None for entry in held['launchers']]     # (picture, what it runs), or None
    except Exception:
        return None
    finally:
        sys.path.remove(str(ROOT))


def stage_fans():
    """The twelve fans' stage by fan model, {model: how many}: each fan's kind as the stage
    has it (linkmap.FANS) and its size, and its traced kind where the drawing names one, as
    the FRAME 5000D's drawing stands it (case-fans.js, CASE_MOUNTS). Empty where either
    cannot be read."""
    sys.path.insert(0, str(ROOT))
    try:
        from orchestratorgb.map import linkmap
        mounts = (ROOT / 'orchestratorgb/page/case-fans.js').read_text()
        out = {}
        for channel, (_, kind, _, _) in linkmap.FANS.items():
            mount = re.search(rf"'fan-{channel}': \{{([^}}]*)\}}", mounts)
            size = re.search(r'\bsize: (\d+)', mount.group(1)) if mount else None
            if not size:
                return {}
            traced = re.search(r"\bkind: '(\w+)'", mount.group(1))
            model = traced.group(1) if traced else f'{kind.upper()}{size.group(1)}'
            out[model] = out.get(model, 0) + 1
        return out
    except Exception:
        return {}
    finally:
        sys.path.remove(str(ROOT))


# What a theme key changes, by the engine's name for it (engine.SWITCH_DELAYS): its words,
# and the part of this PC's that has it.
SWITCHED = {'deck': ('deck', 'galleon-100-sd-deck'), 'kb': ('keyboard', 'galleon-100-sd'), 'mouse': ('mouse', 'nightsword-rgb'),
            'pad': ('pad', 'mm700-rgb'), 'towers': ('LT100 towers', 'lt100-starter-kit'),
            'stand': ('the headset stand', 'st100-rgb')}


def switch_order(parts):
    """What a theme key changes on this PC, in the order the change reaches it, as words:
    the desk's by engine.SWITCH_DELAYS, the fans' by engine.FAN_DELAY (worked out from
    where this PC's build has its fans and its deck), or None where the engine's module
    does not load."""
    sys.path.insert(0, str(ROOT))
    try:
        from orchestratorgb.engine import engine
        reached = [(delay, SWITCHED[light][0]) for light, delay in engine.SWITCH_DELAYS.items()
                   if light in SWITCHED and SWITCHED[light][1] in parts]
        if 'twelve-fans' in parts:
            reached.append((min(engine.FAN_DELAY.values()), 'the fans nearest first'))
        return [words for _, words in sorted(reached)]
    except Exception:
        return None
    finally:
        sys.path.remove(str(ROOT))


# --- Measuring ----------------------------------------------------------------------

LANGUAGES = [  # (name, file endings, what it does here)
    ('Python', ('.py',), 'the engine, themes, deck, the beat, a slave'),
    ('JavaScript', ('.js', '.mjs'), 'the 3D twin'),
    ('HTML', ('.html',), 'the web pages'),
    ('GLSL', ('.frag', '.vert', '.comp', '.glsl'), 'the wallpaper, on the graphics card'),
    ('CSS', ('.css',), ''),
    ('Shell', ('.sh',), ''),
]
FAN_KINDS = ('qx', 'rx', 'lx')
WARP_KINDS = ('qx', 'lx')      # an RX's hub refuses Time Warp (docs/TIMEWARP.md, "On a slave")


def from_the_shelf(parts):
    """(whether a PC with these parts has devices on its own map, the map's kinds of a plain fan), as
    the project's own code says them (parts.mapped, kinds.PLAIN), loaded from the repository; (False,
    ()) where it cannot be."""
    sys.path.insert(0, str(ROOT))
    try:
        from orchestratorgb.devices import parts as shelf
        from orchestratorgb.map import kinds
        return shelf.mapped(parts), tuple(kinds.PLAIN)
    except Exception:
        return False, ()
    finally:
        sys.path.remove(str(ROOT))
PARTS_THERE = {'titan': 'cooler and its cap', 'cap': 'cooler and its cap', 'aorus': 'graphics card', 'board': 'board'}


def get(path):
    """The answer to a GET of `path`, as data, or None: the 3D page's server answers its
    own paths (/api/..., /assets/...), the app the others. A module of the page's
    (/assets/case-build.js) is one line of plain data, `export const NAME = {...};`, and
    that data is the answer."""
    base = VIEWER if path.startswith(('/api/', '/assets/')) else API
    try:
        with urllib.request.urlopen(base + path, timeout=3) as reply:
            text = reply.read().decode('utf-8')
        if path.endswith('.js'):
            line = next(line for line in text.splitlines() if line.startswith('export const '))
            text = line.split(' = ', 1)[1].rstrip().rstrip(';')
        return json.loads(text)
    except Exception:
        return None


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True,
                          text=True, check=True).stdout


def tracked_files():
    names = git('ls-files', '-z').split('\0')
    return [ROOT / n for n in names if n and not n.startswith(('orchestratorgb/vendor/', 'orchestratorgb/page/vendor/'))]


def read_int(path, key):
    try:
        text = path.read_text()
    except OSError:
        return None
    for line in text.splitlines():
        name, _, value = line.partition(' ')
        if name == key:
            return int(value)
    return None


def cpu_usec(groups):
    return {k: read_int(p / 'cpu.stat', 'usage_usec') for k, p in groups.items()}


def resident(group):
    """Resident memory of every process in a cgroup, in bytes, shared pages
    included (what Windows calls working memory), or None."""
    try:
        pids = (group / 'cgroup.procs').read_text().split()
    except OSError:
        return None
    total = 0
    for pid in pids:
        try:
            status = Path(f'/proc/{pid}/status').read_text()
        except OSError:
            continue                       # it ended between the two reads
        for line in status.splitlines():
            if line.startswith('VmRSS:'):  # 'VmRSS:    176952 kB'
                total += int(line.split()[1]) * 1024
    return total or None


def lights_here(devices, code, own=None, plain=()):
    """This PC's and the desk's lights as the app lists them, and what is on this PC's
    own map as that lists it (`own`, where it has one; `plain`: the map's kinds of a plain
    fan, counted with the fans): two lists of (name, lights)."""
    pc = {'fans': 0, 'case strip': 0, 'RAM': 0, 'board': 0}
    desk = {'keyboard': 0, 'deck': 0, 'headset stand': 0, 'mouse': 0, 'mousepad': 0}
    fans = 0
    for d in devices:
        i, n = d.get('id', ''), d.get('led_count') or 0
        if i.startswith('fan-'):
            pc['fans'] += n
            fans += 1
        elif i == 'case-strip':            # 64 places, 13 real lights
            pc['case strip'] += code.strip
        elif i.startswith('ram-'):
            pc['RAM'] += n
        elif i == 'board':                 # three sections; the cover's six lights count as six
            pc['board'] += n - 1 + BOARD_COVER_LEDS
        elif i == 'keyboard':
            desk['keyboard'] += n
        elif i in ('deck-keys', 'deck-rings'):     # its twelve keys and the two dials' rings
            desk['deck'] += n
        elif i == 'headset-stand':
            desk['headset stand'] += n
        elif i == 'light-towers' and n:
            desk['LT100'] = LT100_TOWERS * LT100_LEDS_EACH
        elif i in ('mouse', 'mousepad'):
            desk[i] += n
    for d in (own or {}).get('devices') or []:
        if d.get('kind') in FAN_KINDS or d.get('kind') in plain:
            pc['fans'] += d.get('lights') or 0
            fans += 1
        elif d.get('lights'):
            name = PARTS_THERE.get(d.get('kind'), 'the rest')
            pc[name] = pc.get(name, 0) + d['lights']
    pc[f'{fans} fans'] = pc.pop('fans')
    return [sorted(((k, v) for k, v in group.items() if v), key=lambda kv: -kv[1]) for group in (pc, desk)]


def lights_there(machine, stands=None):
    """A paired PC's lights from this PC's copy of its map: a list of (name, lights). A
    board this PC's build stands in it (`stands`, the build's `second-pc`) whose lights the
    map does not list is counted by what that board has (BOARD_LIGHTS_THERE)."""
    devices = machine['map'].get('devices') or []
    fans = [d for d in devices if d.get('kind') in FAN_KINDS]
    parts = {f'{len(fans)} fans': sum(d.get('lights') or 0 for d in fans)}
    for d in devices:
        if d not in fans and d.get('lights'):
            name = PARTS_THERE.get(d.get('kind'), 'the rest')
            parts[name] = parts.get(name, 0) + d['lights']
    board = (stands or {}).get('board')
    if board in BOARD_LIGHTS_THERE and not any(d.get('kind') == 'board' for d in devices):
        parts['board'] = BOARD_LIGHTS_THERE[board]
    return sorted(((k, v) for k, v in parts.items() if v), key=lambda kv: -kv[1])


def fan_models(told):
    """The fans of a map ({'devices': [...]}) by model, {model: how many}: its kind and the
    size each device says (the 3D page's server adds it); a fan whose size nobody says is
    under None."""
    out = {}
    for d in (told or {}).get('devices') or []:
        if d.get('kind') in FAN_KINDS:
            model = f'{d["kind"].upper()}{d["size"]}' if type(d.get('size')) is int else None
            out[model] = out.get(model, 0) + 1
    return out


def measure():
    """Everything this run measures, as one bag of names."""
    uid = os.getuid()
    groups = {k: Path(v.format(uid=uid)) for k, v in CGROUPS.items()}
    code = from_the_code()

    # Live first: one second of frames and processor, side by side.
    state0, cpu0, t0 = get('/v1/state'), cpu_usec(groups), time.monotonic()
    time.sleep(1.0)
    state1, cpu1, t1 = get('/v1/state'), cpu_usec(groups), time.monotonic()
    seen = (state1 or {}).get('observed') or {}
    engine = seen.get('engine') or {}
    # The engine's count of frames, when it has one: an engine that has not drawn for five
    # seconds (the first moments after a start) answers without it, and an app that
    # restarted between the two reads counts from nothing again.
    frames = [((s or {}).get('observed') or {}).get('engine', {}).get('frames') for s in (state0, state1)]
    fps = None
    if all(type(f) is int for f in frames) and frames[1] > frames[0]:
        fps = (frames[1] - frames[0]) / (t1 - t0)
    channels = (seen.get('link_sensors') or {}).get('channels') or {}
    rpms = [c['rpm']['value'] for ch, c in channels.items()      # channel 25 is the power supply's own fan
            if ch != '25' and (c.get('rpm') or {}).get('status') == 'ok' and c['rpm']['value']]
    devices = (get('/v1/devices') or {}).get('devices')
    # The processor's heat as its own driver names it: AMD's k10temp (its control temperature,
    # Tctl) or Intel's coretemp (the whole package); none where neither says it.
    sensors = (get('/v1/sensors') or {}).get('sensors') or []
    tctl = next((s['value'] for chip, name in (('k10temp', 'Tctl'), ('coretemp', 'Package id 0')) for s in sensors
                 if s.get('chip') == chip and s.get('name') == name and s.get('value') is not None), None)

    # What this PC is made of, as the 3D page's server says it: its parts and the drawings
    # on its page; every PC it leads and holds a map of (none when this PC is alone), each
    # fan with its size, and this PC's own map where it has one (its hubs', a plug's); and
    # this PC's build. Where the page speaks of one other PC, it is the first of them: the one
    # the 3D page draws beside this one, and the one the build says what stands in.
    desk = (get('/api/topology') or {}).get('desk') or {}
    parts = desk.get('parts') or (state1 or {}).get('parts') or []
    draws = desk.get('draws') or []
    machines = get('/api/machines') or get('/v1/machines') or {}
    others = [one for one in machines.get('machines') or [] if one.get('map')]
    mine, plain = from_the_shelf(parts)
    own = (machines.get('own') or {}).get('map') if mine else None
    # This PC's own mapped devices, where it has them: whether the app lights them now, and what
    # the fans of its hubs go by (GET /v1/own: this PC's number, a master's dial or a cooler's coolant).
    held = ((get('/v1/own') or {}).get('own') or {}) if mine else {}
    if not rpms and 'icue-link-hub' in parts:
        rpms = own_rpms()
    mapped = [d for d in (own or {}).get('devices') or []]
    told = others[0]['map'] if others else {}
    beside = ((get('/assets/case-build.js') or {}).get('second-pc') or {}) if told.get('case') == '7000d' else {}
    there = told.get('devices') or []
    kinds = {d.get('kind') for d in there}
    other = {place: name for place, name in beside.items() if place in WHAT_STANDS and name != 'none'}
    other.update(case=told.get('case'), cooler_lit='titan' in kinds, screen='cap' in kinds)

    memory = {k: resident(p) for k, p in groups.items()}
    used = None
    if all(cpu0[k] is not None and cpu1[k] is not None for k in groups):
        used = 100 * sum(cpu1[k] - cpu0[k] for k in groups) / 1e6 / (t1 - t0)

    # Every PC by its place on the page, this one first: (place, the case its map names,
    # its fans by model).
    pcs = [('this PC', (own or {}).get('case'),
            stage_fans() if 'twelve-fans' in parts else fan_models(own))]
    pcs += [(pc_name(n, len(others)), one['map'].get('case'), fan_models(one['map'])) for n, one in enumerate(others)]
    places = []                # (place, [(name, lights)]), this PC first
    if devices:
        pc, on_desk = lights_here(devices, code, own, plain)
        places = [('this PC', pc), ('the desk', on_desk)]
    for n, one in enumerate(others):
        places.append((pc_name(n, len(others)), lights_there(one, beside if n == 0 else None)))

    files = [f for f in tracked_files() if f.is_file()]        # a file deleted but not yet committed is still listed
    app_bytes = sum(f.stat().st_size for f in files)
    lines = {name: sum(len(f.read_bytes().splitlines()) for f in files if f.suffix in ends)
             for name, ends, _ in LANGUAGES}

    def count(pattern, wanted):
        return sum(len(re.findall(pattern, f.read_text(errors='ignore'), re.M)) for f in files if wanted(f))
    first = datetime.date.fromisoformat(git('log', '--reverse', '--format=%ad', '--date=short').split()[0])
    return SimpleNamespace(
        code=code, live=state1 is not None, fps=fps, rpms=rpms, tctl=tctl,
        own_live=held.get('live'), own_fans=held.get('fans'),
        own_placed=(sum(bool(d.get('place')) for d in mapped), len(mapped)) if mapped else None, mapped=mine,
        own_plain=sum(d.get('kind') in plain for d in mapped),
        frames=frames[1] if type(frames[1]) is int else None, late=engine.get('hub_latency_ms') or {},
        scene=((state1 or {}).get('desired') or {}).get('scene'), new_looks=new_looks(),
        hub_fps=(seen.get('hub_frames') or {}).get('per_s'),
        watts=(seen.get('psu') or {}).get('output_watts'),
        paired=bool(others), pcs=1 + len(others), linked=bool(others) and bool(others[0].get('live')),
        parts=tuple(parts), draws=tuple(draws), machines=pcs, other=other, order=switch_order(parts),
        launchers=launchers() if 'galleon-100-sd-deck' in parts else None,
        places=places, total_lights=sum(n for _, found in places for _, n in found),
        tower_zones=next((d.get('led_count') for d in devices or [] if d.get('id') == 'light-towers'), 0),
        fans_here=sum(1 for d in devices or [] if d.get('id', '').startswith('fan-')),
        fans_there=sum(d.get('kind') in FAN_KINDS for d in there),
        placed_there=sum(bool(d.get('place')) for d in there),
        warp_there=sum(d.get('kind') in WARP_KINDS for d in there),
        memory=memory if all(memory.values()) else None, cpu=used,
        app_bytes=app_bytes, lines=lines,
        tests=(count(r'^\s*def test_', lambda f: f.suffix == '.py' and 'tests' in f.parts),
               count(r'^\s*(?:test|it)\(', lambda f: f.suffix == '.mjs' and 'tests' in f.parts)),
        commits=int(git('rev-list', '--count', 'HEAD')), first=first,
        days=(datetime.date.today() - first).days + 1,
        added=sum(int(n) for n in re.findall(r'(\d+) insertion', git('log', '--shortstat', '--format='))),
        rules=len((ROOT / 'AGENTS.md').read_text().splitlines()))


def pc_name(n, of):
    """The n-th PC this one leads, of `of`, as the page names it: "the other PC" where
    there is one, else "PC 2", "PC 3", ... as the deck's fan dial counts them."""
    return 'the other PC' if of == 1 else f'PC {n + 2}'


# --- What the page says ---------------------------------------------------------------

NUMBERS = ('no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten')


def word(n):
    """A small number as its word."""
    return NUMBERS[n] if 0 <= n < len(NUMBERS) else str(n)


def money(n):
    return f'${n:,.2f}'


def every_pc(m):
    """The PCs the page speaks of, as words that begin a phrase."""
    return 'this PC' if not m.paired else 'both PCs' if m.pcs == 2 else f'all {word(m.pcs)} PCs'


def has(m, *parts):
    """Whether this PC has any of these parts."""
    return any(part in m.parts for part in parts)


def size_of(model):
    """A fan model's size in millimetres, or None."""
    found = re.search(r'(\d+)$', model or '')
    return int(found.group(1)) if found else None


def monitor(m):
    """This PC's monitor, by the drawing on its page: (across, down, a second, OLED), or None."""
    return next((MONITORS[name] for name in m.draws if name in MONITORS), None)


def the_other(m):
    """Of the PCs this one leads, the one the page speaks of (the first of them), by the
    name the page gives it, or None."""
    return m.machines[1][0] if len(m.machines) > 1 else None


def corsair_pieces(m):
    """Every Corsair piece found on this PC, the PCs it leads and the desk, at its list
    price: [(PLACE, [(name, how many, price each)])], and how many fans came in another
    piece's box. A piece with no price kept for it is left out, and so is a fan whose
    model is not known."""
    bill, boxed = [], 0
    for n, (place, case, models) in enumerate(m.machines):
        gear = [BY_CASE[case]] if case in BY_CASE else []
        if n == 0:
            gear += [product for name, products in BY_DRAWING.items() if name in m.draws for product in products]
        elif n == 1:
            gear += [product for (spot, name), product in BY_BUILD.items() if m.other.get(spot) == name]
        left = dict(models)
        for product in gear:
            for model, many in (product.box or {}).items():
                came = min(many, left.get(model, 0))
                left[model] = left.get(model, 0) - came
                boxed += came
        items = [(f'{FAN_MODELS[model].name} fan', left[model], FAN_MODELS[model].price) for model in FAN_MODELS
                 if left.get(model) and FAN_MODELS[model].price is not None]
        items += [(product.name, 1, product.price) for product in gear if product.price is not None]
        if items:
            bill.append((place.upper(), items))
    desk = [BY_PART[part] for part in BY_PART if part in m.parts or (part == 'galleon-100-sd' and 'galleon-100-sd-deck' in m.parts)]
    if desk:
        bill.append(('THE DESK', [(product.name, 1, product.price) for product in desk]))
    return bill, boxed


def makers_apps(m):
    """What the makers have you install for what was found, each with what it is for
    (SOURCES): [(app, what it lights)], in the order they are met. The keyboard's lights
    and settings are in CORSAIR Web Hub, a browser tool, and its Stream Deck needs
    Elgato's software, neither of them iCUE. The X570 AORUS XTREME board and the strip on
    its light chip's header have GIGABYTE's RGB Fusion, Windows only, now inside GIGABYTE
    Control Center, which the AORUS card uses too; the MSI board has Mystic Light, in MSI
    Center."""
    there, other = the_other(m), m.other
    here_fans, fans_there = bool(m.machines[0][2]), any(models for _, _, models in m.machines[1:])
    icue = []
    if here_fans and fans_there:
        icue.append("both PCs' fans" if m.pcs == 2 else "every PC's fans")
    elif here_fans or fans_there:
        icue.append("this PC's fans" if here_fans else f"{there}'s fans")
    if other.get('cooler_lit'):
        icue.append('cooler and screen' if other.get('screen') else 'the cooler')
    desk = (('nightsword-rgb', 'mouse'), ('mm700-rgb', 'pad'), ('st100-rgb', 'stand'), ('lt100-starter-kit', 'towers'))
    icue += [what for part, what in desk if has(m, part)]
    gigabyte = [what for part, what in (('x570-aorus-xtreme', 'board'), ('it8297-strip', 'case strip')) if has(m, part)]
    gigabyte = ["this PC's " + ' and '.join(gigabyte)] if gigabyte else []
    if other.get('card') == 'aorus-9070xt':
        gigabyte.append(f"{there}'s graphics card")
    apps = [('iCUE', ', '.join(icue))] if icue else []
    if has(m, 'galleon-100-sd', 'galleon-100-sd-deck'):
        apps.append(('CORSAIR Web Hub', 'the keyboard\'s lights and settings, from a browser tab'))
    if has(m, 'galleon-100-sd-deck'):
        apps.append(('Elgato Stream Deck', 'the keyboard\'s own Stream Deck: its keys, screen and dials'))
    if gigabyte:
        apps.append(('GIGABYTE Control Center', ', '.join(gigabyte)))
    if other.get('board') == 'b550-tomahawk':
        apps.append(('MSI Center', f"{there}'s board"))
    return apps


def masthead(m):
    """The big numbers beside the logo, the first ones first: a narrow window shows fewer."""
    stats = []
    if m.total_lights:
        stats.append(Stat(m.total_lights, 'LIGHTS',
                          f'on {word(m.pcs)} PCs and a desk,' if m.paired else 'on a PC and its desk,', 'all on one clock'))
    apps = makers_apps(m)
    if len(apps) > 1:
        stats.append(Stat(1, 'APP', 'where the makers', f'ask for {word(len(apps))}'))
    if m.paired:
        stats.append(Stat(m.pcs, 'PCS, ONE BEAT', 'kept in step by', f'{word(m.code.beat_hz)} beats a second'))
    stats.append(Stat(0, 'LINES', 'of Corsair\'s code', 'in any of it'))
    if m.fps:
        stats.append(Stat(round(m.fps), 'FRAMES A SECOND', 'to the fans,' if has(m, 'twelve-fans') else 'drawn by the engine,',
                          'measured just now'))
    screen = monitor(m)
    if screen:
        stats.append(Stat(screen[2], 'TIMES A SECOND', f'a {screen[0] // 1000}K wallpaper,', 'painted live'))
    return stats


def corsair_way(m):
    """The bill: every Corsair piece by where it is, each line's total, and the sum."""
    bill, boxed = corsair_pieces(m)
    panel = Panel('THE CORSAIR WAY', 'What this rig costs at Corsair\'s own list prices, bought piece by piece.')
    total = boxes = fans = 0
    for place, items in bill:
        sub = sum(count * price for _, count, price in items)
        total, boxes = total + sub, boxes + sum(count for _, count, _ in items)
        fans += sum(count for name, count, _ in items if name.endswith(' fan'))
        panel.add((VALUE, place), ('', ' '), (FAINT, '·' * (page.PANEL - len(place) - len(money(sub)) - 2)),
                  ('', ' '), (VALUE, money(sub)))
        for name, count, price in items:
            many = f'{count:>3} × ' if count > 1 else ' ' * 6
            each = f'  {money(price)} each' if count > 1 else ''
            dots = page.PANEL - len(many) - len(name) - len(each) - 12
            panel.add((TEXT, many + name), ('', ' '), (FAINT, '·' * dots), (NOTE, each),
                      (TEXT, money(count * price).rjust(11)))
    panel.add((FAINT, '─' * page.PANEL))
    words = f'{boxes} boxes, {fans + boxed} fans in them'
    panel.add((VALUE, 'TOTAL'), (NOTE, f'   {words}'),
              (VALUE, money(total).rjust(page.PANEL - 8 - len(words))))
    panel.add((NOTE, f'Corsair\'s US list prices, {PRICES_AS_OF}.' + (' And then come the apps.' if makers_apps(m) else '')))
    return panel


def apps_panel(m):
    apps = makers_apps(m)
    panel = Panel(f'{len(apps)} APP{"S" if len(apps) > 1 else ""} TO LIGHT IT',
                  'What the makers have you install before you can change a single light.')
    for app, what in apps:
        panel.row('', app, what)
    if any(app == 'iCUE' for app, _ in apps):
        panel.add((TEXT, 'And for Linux, which this PC runs, '), (VALUE, 'iCUE does not exist'), (TEXT, '.'))
    return panel


def one_app(m):
    """The makers' way beside this app, line for line."""
    apps = makers_apps(m)
    panel = Panel('ONE APP INSTEAD', 'The same hardware, run by one program that knows every light at once.')
    rows = [('apps', f'{len(apps)}', '1')]
    if any(app == 'iCUE' for app, _ in apps):
        rows += [('on Linux', 'iCUE does not exist', 'this PC runs it'),
                 ('installed', f'about {ICUE_DISK_MB / 1000:.1f} GB, iCUE alone', f'{m.app_bytes / 1e6:.0f} MB, all of it')]
    if has(m, 'galleon-100-sd', 'galleon-100-sd-deck'):
        rows.append(('the keyboard', '2 apps, neither is iCUE', 'the same app'))
    if has(m, 'galleon-100-sd-deck'):
        rows += [('its number pad', 'gone once Web Hub runs it', 'a key on the deck, any time'),
                 ('its dial rings', 'one effect for both dials', 'four lights each, moving with the theme')]
    rows.append(('a change of theme', 'app by app', 'one key, and everything turns together' if has(m, 'galleon-100-sd-deck')
                 else 'one word to the app, and everything turns together'))
    a = max(len(r[0]) for r in rows) + 2
    b = max(len(r[1]) for r in rows) + 3
    panel.add(('', ' ' * a), (NOTE, 'THE MAKERS\' WAY'.ljust(b)), (VALUE, page.art.WORD))
    for label, theirs, ours in rows:
        panel.add((LABEL, label.ljust(a)), (NOTE, theirs.ljust(b)), (VALUE, ours))
    return panel


def lights(m):
    panel = Panel(f'{m.total_lights:,} LIGHTS ON ONE CLOCK',
                  f'Everything that glows on {every_pc(m)} and the desk, painted to one show clock.')
    for place, parts in m.places:
        panel.row(place, f'{sum(n for _, n in parts):,}', ' · '.join(f'{name} {n}' for name, n in parts))
    if m.tower_zones:
        panel.row('LT100 towers', f'{LT100_TOWERS} × {LT100_LEDS_EACH} LEDs',
                  f'{m.tower_zones} controllable zones, one colour per base')
    panel.row('a theme key' if has(m, 'galleon-100-sd-deck') else 'a new theme', f'{m.code.switch_s:.1f} s',
              ('for a change to roll out from the key' if has(m, 'galleon-100-sd-deck') else 'for the change to roll out')
              + (f', on {every_pc(m)} at once' if m.paired else ''))
    if m.order and len(m.order) > 1:
        panel.row('in this order', '', ', '.join(m.order))
    every = sum(many for _, _, models in m.machines for many in models.values())
    sized = [(many, size_of(model)) for _, _, models in m.machines for model, many in models.items() if size_of(model)]
    known = sum(many for many, _ in sized)
    if known:
        panel.row('fans in a row', f'{sum(many * size for many, size in sized) / 1000:.2f} m',
                  f'all {known}, side by side' if known == every else f'{known} of the {every}, side by side')
    return panel


def reach(m):
    """How the app speaks to each kind of device this PC has (docs/HARDWARE.md, docs/ENGINE.md)."""
    panel = Panel('HOW IT REACHES THEM', 'No maker\'s kit: each device is spoken to in its own tongue.')
    if has(m, 'twelve-fans', 'icue-link-hub'):
        panel.row('the fans', '', 'colour frames to their hubs, the newest frame always winning')
    if has(m, 'galleon-100-sd'):
        panel.row('the keyboard', '', '440 bytes a frame, on the one USB interface that carries no keys')
    if has(m, 'galleon-100-sd-deck'):
        panel.row('the deck', '', 'a JPEG for every key and for its screen')
    if has(m, 'trident-z-rgb-ddr4'):
        panel.row('the RAM', '', 'over the motherboard\'s SMBus, one byte at a time')
    chip = [what for part, what in (('it8297-strip', 'strip'), ('x570-aorus-xtreme', 'board'), ('it8297-fans', 'fans on its plug'))
            if has(m, part)]
    if chip:
        panel.row(f'{", ".join(chip[:-1])} and {chip[-1]}' if len(chip) > 1 else f'the {chip[0]}', '',
                  'through the motherboard\'s own light chip')
    if has(m, 'st100-rgb'):
        panel.row('headset stand', '', 'written straight to its USB node')
    if m.paired and m.other.get('screen'):
        panel.row('cooler\'s screen', '', f'480 × 480 JPEGs, on {the_other(m)}')
    panel.row('the monitor', '', 'OpenGL 4.6 and a hand-written Wayland client: no toolkit, no engine')
    return panel


# Each theme's look for the whole rig, and where else it plays: (name, colour, its idea
# and how the towers play it where this PC leads another, the same alone, and what it
# shows on the keyboard and on a cooler's screen).
LOOKS = [
    ('ember', (255, 110, 40),
     ('one fire in two hearths', 'coal beds low, flames up the stacks; both towers breathe and roar as one'),
     ('a fire with a shape', 'flames up every column, gold at the foot to red at the tip; sparks and a roar'),
     ('raked coals', 'sparks bursting with each roar')),
    ('beads', (70, 220, 200),
     ('one rain on everything', 'drops gather, fall and splash; a heavy one lands on both PCs at once'),
     ('one rain on everything', 'drops gather, fall and splash, and leave a wet trail behind'),
     ('drops off the top bar', 'a soap film they fall into')),
    ('firefly', (190, 230, 60),
     ('two groves, one summer night', 'each tower a grove under its own moon; they fall into step, call and answer'),
     ('a summer night', 'fireflies over a meadow under the moon, falling into step'),
     ('a meadow under the sky', 'the moon behind cloud')),
]


def themes(m):
    """Each theme's one idea for the whole rig, and where else it plays. A theme whose
    look for the whole rig is switched off on this PC (python3 -m orchestratorgb.themes.rig) says so:
    this PC then plays the kept look, and a PC it leads the one described."""
    panel = Panel('THREE THEMES', 'Each is one idea played on everything at once, not a colour scheme.')
    for name, colour, rig, alone, (keys, screen) in LOOKS:
        idea, towers = rig if m.paired else alone
        playing = [('', '   '), (page.tint(colour), '● playing now')] if name == m.scene else []
        panel.add((page.tint(colour, bold=True), name.upper().ljust(9)), (VALUE, idea), *playing)
        if m.new_looks is not None and name not in m.new_looks:
            panel.add(('', ' ' * 9), (NOTE, 'off on this PC, which plays the look you kept'
                                       + (f'; {the_other(m)} plays this' if m.paired else '')))
        else:
            panel.add(('', ' ' * 9), (TEXT, towers))
        rest = ([f'keyboard: {keys}'] if has(m, 'galleon-100-sd') else []) + ([f'cooler\'s screen: {screen}'] if m.other.get('screen') else [])
        if rest:
            panel.add(('', ' ' * 9), (NOTE, ' · '.join(rest)))
    panel.add((LABEL, 'THE RULE '), (TEXT, 'no gimmicks: nothing reacts to sound, and no light blacks out to make a point'))
    return panel


def two_towers(m):
    c = m.code
    climb = ', '.join(f'{percent} % at {degrees}' for degrees, percent in c.coolant[1:])
    one = m.pcs == 2
    panel = Panel(f'{word(m.pcs).upper()} TOWERS, ONE BEAT',
                  'This PC is the maestro. ' + ('The other keeps its beat and paints its own lights.' if one
                                                else 'The others keep its beat and paint their own lights.'))
    if m.linked:
        panel.row('right now', 'linked', 'and following every beat')
    else:
        panel.row('right now', 'not linked', 'that PC is off or out of reach just now')
    panel.row('the beat', f'{c.beat_hz} a second', 'a number, the show clock, the theme, the brightness')
    panel.row('never crosses', 'a picture', 'or a key press, a file\'s name, a command')
    panel.row('the other PC' if one else 'a slave', 'never answers', 'and this PC reads nothing it sends')
    panel.row('pairing', 'a 6-digit PIN', 'typed once, and never sent across the network')
    panel.row('new looks', 'come by git', f'{"both" if one else "all"} run the same code, so the 3D twin matches')
    if m.placed_there:
        panel.row('its map', f'{m.placed_there} devices', 'each placed by hand, one white test light at a time')
    if m.other.get('cooler_lit'):
        panel.row('a hot coolant', 'its own rule', f'past {c.coolant[0][0]} °C its fans climb: {climb}')
        panel.row('in doubt', 'louder', 'never hotter: a reading it cannot get sends its fans up')
    return panel


def speed(m):
    panel = Panel('SPEED', 'This PC, measured over the last second.')
    if not m.live:
        panel.row('the app', 'no answer', f'on {API}: nothing live to measure')
    elif m.fps is None:
        panel.row('the engine', 'no frames', 'the app answers, but counted none this second')
    else:
        if has(m, 'twelve-fans'):
            panel.row('frames to the fans', f'{m.fps:.1f} a second', 'the hub tops out near 100')
        else:
            panel.row('frames drawn', f'{m.fps:.1f} a second', 'by the engine, for every light it lights')
        if m.late.get('p50') is not None and m.late.get('max') is not None:
            panel.row('a frame arrives in', f'{m.late["p50"]:.1f} ms', f'typically; {m.late["max"]:.1f} ms at the slowest lately')
        if m.hub_fps:
            panel.row('the hub confirms', f'{m.hub_fps:.0f} a second')
        if m.fps > 60 and has(m, 'nightsword-rgb'):     # at the fans' rate the mouse takes every second fan frame (engine.mouse_every)
            panel.row('frames to the mouse', f'{m.fps / 2:.1f} a second', 'every second fan frame, evenly spaced')
        panel.row('drawn so far', f'{m.frames:,}', 'frames since the app last started')
    if m.rpms:
        panel.row('the fans turn at', f'{sum(m.rpms) / len(m.rpms):,.0f} RPM', f'the average of {len(m.rpms)}')
    if has(m, 'icue-link-hub'):
        panel.row('the hubs', 'held' if m.own_live else 'not held',
                  'the app lights them and sets their fans' if m.own_live else 'keeper.log says why')
        by = (m.own_fans or {}).get('by')
        if by == 'coolant':
            panel.row('the fans go by', 'the coolant', 'the cooler\'s own temperature')
        elif by in ('number', 'dial') and type(m.own_fans.get('percent')) in (int, float):
            panel.row('the fans go by', f'{m.own_fans["percent"]:.0f} %',
                      'this PC\'s fan number' if by == 'number' else 'the master\'s dial')
    if m.memory:
        panel.row('memory', f'{sum(m.memory.values()) / 1e6:.0f} MB',
                  ' · '.join(f'{k} {v / 1e6:.0f}' for k, v in m.memory.items()))
    if m.cpu is not None:
        panel.row('processor', f'{m.cpu:.0f} %', 'of one core, both services together')
    return panel


def time_warp(m):
    c = m.code
    here = m.fans_here
    turning = f'it turns at {round(sum(m.rpms) / len(m.rpms), -1):,.0f} RPM' if m.rpms else 'the fan keeps turning'
    panel = Panel('TIME WARP', f'Every fan frozen mid-spin: the blades stand still while {turning}.')
    panel.row('how', '', 'a chip in each fan flashes its lights in step with its own blades')
    panel.row('the switch', '4 bytes a fan', 'channel, mode, speed, blades')
    if has(m, 'galleon-100-sd-deck'):
        panel.row('on the deck', f'{c.warp_colours} colours', 'in a U around Back, Off and Theme')
        panel.row('the left dial', f'{c.warp_places} places', 'from fast backwards, through still, to fast forwards')
    panel.row('the catch', f'{c.warp_gain}× dimmer', f'so the engine sends a frozen fan up to {c.warp_gain}× the light')
    panel.row('the law', 'still light', 'a slow breath turns it into a violent strobe')
    panel.row('a change costs', f'about {round(c.warp_ms[0] + c.warp_ms[1] * here, -1)} ms',
              f'at the hub for all {here}: {c.warp_ms[0]} ms, and {c.warp_ms[1]} more a fan')
    if m.paired:
        cannot = m.fans_there - m.warp_there
        panel.row(f'on {every_pc(m)}', f'{here + m.warp_there} fans freeze',
                  f'the cooler\'s {cannot} RX fans can\'t' if cannot else '')
    matched = [what for part, what in (('trident-z-rgb-ddr4', 'RAM'), ('x570-aorus-xtreme', 'board')) if has(m, part)]
    if matched:
        panel.row('matched', ' and '.join(matched), 'take the picked colour with the fans')
    return panel


def deck(m):
    c = m.code
    low, high, _ = c.fan_dial
    ways = ''
    if m.linked:
        ways = '; a double tap steps PC 1, PC 2, SYNC'
    elif m.paired:
        ways = ' (PC 1, PC 2 or SYNC when both are on)'
    panel = Panel('THE DECK', 'The keyboard\'s built-in Stream Deck, run by the same engine, not Elgato\'s app.')
    panel.row('12 keys', 'moving pictures', 'in the theme\'s colours, drawn by the app')
    panel.row('the screen', 'two live gauges', 'brightness and fans, over each theme\'s own backdrop')
    panel.row('drawn', f'{c.lcd_lead_ms} ms early', 'so the screen lands on the fans\' moment')
    panel.row('left dial', 'brightness', 'of every light at once')
    panel.row('right dial', 'fan speed', f'{low} to {high} %{ways}')
    panel.row('dial rings', '4 lights each', 'each its own colour, moving with the theme')
    panel.row('top left', 'a number pad', 'typed by a helper that knows only digits and the dot')
    if m.launchers and any(m.launchers):
        panel.row('second row', '', ' · '.join(PICTURES.get(name, name) if name else 'an empty key' for name in m.launchers))
    panel.row('third row', '', 'monitor to sleep · the wallpaper · Time Warp')
    panel.row('bottom row', '', 'ember · beads · firefly')
    panel.row('one easter egg', '', f'hold both knobs down for {c.tornado_hold_s} seconds')
    return panel


def wallpaper(m):
    screen = monitor(m)
    panel = Panel('THE WALLPAPER', 'A live picture for each theme on the monitor, drawn fresh every frame.')
    if screen:
        w, h, hz, _ = screen
        film = w * h * 3 * hz * 60 / 1e9       # 8 bits a colour, nothing packed
        panel.row('painted at', f'{w} × {h}', f'{hz} times a second, in HDR')
        panel.row('never recorded', f'{film:.0f} GB a minute', 'is what a film of it would weigh, unpacked')
    else:
        panel.row('painted at', 'the monitor\'s own size', 'as often as it shows a new frame')
    panel.row('frame budget', f'{WALLPAPER_BUDGET_MS} ms', 'for the middle frame, on the display card')
    panel.row('while unseen', '1 frame a second', 'so the card rests until the screen is back')
    if has(m, 'galleon-100-sd-deck'):
        panel.row('it holds', 'keyboard and pointer', 'until the deck\'s key ends it')
    panel.row('after', f'{m.code.rest_min} minutes', 'it puts the monitor to sleep, to rest the '
              + ('OLED' if screen and screen[3] else 'screen'))
    return panel


# What the 3D page calls a drawing on this PC's page, in the order the page lists them:
# (the drawing, its words); the cards and the fans are counted apart.
HERE_DRAWN = (('frame-5000d', 'case'), ('own-pc', 'case'), ('power-supply', 'power supply'), ('board', 'board'),
              ('processor', 'processor'))
ON_THE_DESK = (('monitor', 'monitor'), ('keyboard', 'keyboard'), ('mouse', 'mouse'), ('mousepad', 'mousepad'),
               ('headset-stand', 'headset stand'), ('light-towers', 'two LT100 towers'), ('antenna', 'Z-Wave antenna'))
# What the 3D page stands in the other PC, by the build's place (orchestratorgb/pc/build.py, SECOND_PC): its words.
THERE_DRAWN = (('supply', 'power supply'), ('board', 'board'), ('memory', 'RAM'), ('cooler', 'cooler'),
               ('card', 'graphics card'))


def twin(m):
    drawn_here = [what for name, what in HERE_DRAWN if name in m.draws]
    cards = sum(name.startswith('card-') for name in m.draws)
    drawn_here += [f'{cards} graphics card{"s" if cards > 1 else ""}'] if cards else []
    drawn_here += ['RAM'] if 'memory' in m.draws else []
    fans_here = sum(m.machines[0][2].values()) + m.own_plain if has(m, 'twelve-fans') or m.mapped else 0
    drawn_here += [f'{fans_here} fans'] if fans_here else []
    placed = (m.own_placed or (0, 0)) if m.mapped else (0, 0)
    on_desk = [what for name, what in ON_THE_DESK if name in m.draws]
    who = every_pc(m) if m.paired else 'the whole PC'
    panel = Panel('THE DIGITAL TWIN', f'{who[0].upper()}{who[1:]}' + (' and the desk' if on_desk else '')
                  + ' in live 3D, on a web page.')
    panel.row('drawn from', '', 'the makers\' own drawings, manuals and photographs, part by part')
    if drawn_here:
        panel.row('this PC', '', ', '.join(drawn_here))
    if placed[1]:
        panel.row('its map', f'{placed[0]} of {placed[1]}', 'of what is on its hubs has its place')
    if on_desk:
        panel.row('the desk', '', ', '.join(on_desk))
    if m.paired:
        there = ['its case'] if m.other.get('case') else []
        there += [what for spot, what in THERE_DRAWN if m.other.get(spot)]
        panel.row(the_other(m), '', ', '.join(there) + f'{" and " if there else ""}{m.fans_there} fans')
    panel.row('every light', '', 'lit as the real one is, frame by frame')
    if m.paired:
        panel.row('that PC\'s', '', 'worked out here with the code that PC runs: no colour is sent over')
    panel.row('the fans', '', 'turn at their measured speed, slowed 40×')
    panel.row('cables', '', 'run to the USB socket each is really in')
    if 'monitor' in m.draws:
        panel.row('the monitor\'s', '', 'in the card and DisplayPort it is really in')
        panel.row('its glass', '', 'plays a small copy of the wallpaper; black while the monitor sleeps')
    if m.paired and m.other.get('screen'):
        panel.row('cooler\'s screen', '', 'shows the very frame the real one is showing')
    if has(m, 'galleon-100-sd-deck'):
        panel.row('the deck', '', 'works: tap a theme or a Time Warp colour and the real deck flips too')
    now = [f'{m.watts:.0f} W at the power supply'] if m.watts is not None else []
    now += [f'the processor at {m.tctl:.0f} °C'] if m.tctl is not None else []
    if now:
        panel.row('right now', '', ' · '.join(now))
    return panel


def cannot(m):
    """What each part is kept from, by a rule of the system or the shape of what it is
    handed, not by its own good behaviour. (The wallpaper is not here: while it holds
    the keyboard the desktop hands it every key, and it drops them.)"""
    panel = Panel('WHAT IT CANNOT DO', 'Each of these by how it is built, not by a promise.')
    panel.row('the engine', 'sees no key', 'it is given the keyboard\'s lights, never its keys')
    panel.row('typing', '0 to 9 and "."', 'through a helper that knows no other key')
    panel.row('the 3D monitor', 'sees no screen', 'it is told three things: lit, wallpaper, which theme')
    if m.paired:
        panel.row('the line', 'runs nothing', 'between the PCs it carries no program and no command')
        panel.row('the other PC' if m.pcs == 2 else 'a slave', 'is never heard', 'so nothing there can tell this PC what to do')
    if has(m, 'galleon-100-sd-deck'):
        panel.row('the 3D deck', 'lights and fans', 'it starts no app and types nothing')
    return panel


def built(m):
    total = sum(m.lines.values())
    panel = Panel('HOW IT IS BUILT', 'Counted just now, every test included.')
    panel.row('lines of code', f'{total:,}')
    most = max(max(m.lines.values()), 1)
    for name, _, what in sorted(LANGUAGES, key=lambda lang: -m.lines[lang[0]]):
        n = m.lines[name]
        eighths = max(1, round(8 * 16 * n / most))
        bar = '█' * (eighths // 8) + ' ▏▎▍▌▋▊▉'[eighths % 8].strip()
        panel.add((LABEL, f'  {name:<11}'), (VALUE, f'{n:>8,}'), ('', '  '), (page.tint((255, 205, 60)), bar),
                  ('', ' ' * (18 - len(bar))), (NOTE, what))
    panel.row('Corsair\'s code', '0 lines')
    py, js = m.tests
    panel.row('tests', f'{py + js:,}', f'{py:,} Python · {js} for the 3D twin')
    panel.row('a test fails', 'by rule', 'if it opens a real device, a program or the home folder')
    panel.row('commits', f'{m.commits:,}', f'in {m.days} days: about {m.commits / m.days:.0f} a day, adding {m.added:,} lines')
    panel.row('the rulebook', f'{m.rules:,} lines', 'the rules every change to the project is held to')
    return panel


def panels(m):
    """Every panel, in the order the page tells it: each only where this PC has what it
    is about."""
    made = [corsair_way(m)] if corsair_pieces(m)[0] else []
    if makers_apps(m):
        made += [apps_panel(m), one_app(m)]
    if m.places:
        made += [lights(m), reach(m)]
    made.append(themes(m))
    if m.paired:
        made.append(two_towers(m))
    made.append(speed(m))
    if m.fans_here:
        made.append(time_warp(m))
    if has(m, 'galleon-100-sd-deck'):
        made.append(deck(m))
    return made + [wallpaper(m), twin(m), cannot(m), built(m)]


def main():
    m = measure()
    footer = (f'Measured fresh on {datetime.datetime.now():%-d %B %Y at %H:%M} from the code and the running app. '
              f'Corsair\'s prices and iCUE\'s size are as of {PRICES_AS_OF}.')
    page.present(masthead(m), panels(m), footer, sys.stdout.isatty(), '--fast' in sys.argv)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:              # while it measures, or while the page scrolls by
        sys.stdout.write('\033[0m\033[?25h\n' if sys.stdout.isatty() else '\n')
