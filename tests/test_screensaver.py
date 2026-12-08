"""The screen saver: its key on the deck, the Wayland wire client, and the scenes
themselves drawn off-screen (on the monitor's card, beside the desktop; skipped where
there is no card). Nothing here opens a window or starts the real screen saver."""
import inspect
import math
import os
import socket
import struct
import tempfile
import threading
import time
import unittest
import zlib
from unittest.mock import Mock, patch

from PIL import Image, ImageChops, ImageEnhance, ImageStat

from ledlab import controls as controlsmod
from ledlab import deck_icons, engine, key_icons
from ledlab.controls import SCREEN_KEY, Controls, screen_icon
from ledlab.screensaver import control, show, wl
from ledlab.state import State


class SwitchTests(unittest.TestCase):
    def switch(self, running):
        done, calls = threading.Event(), []

        def run(cmd, **kw):
            calls.append(cmd)
            done.set()
            return Mock(returncode=0)
        return control.Switch(run, lambda: running), done, calls

    def test_a_press_starts_it_in_its_own_user_unit_when_it_is_off(self):
        switch, done, calls = self.switch(False)
        self.assertTrue(switch.press(now=10.0))
        self.assertTrue(done.wait(2))
        cmd = calls[0]
        self.assertEqual(cmd[:2], ['systemd-run', '--user'])           # outlives the RGB app
        self.assertIn('--unit=rgb-screensaver', cmd)
        self.assertEqual(cmd[cmd.index('--') + 2:], ['-m', 'ledlab.screensaver', 'show', '--hold'])   # the key's showing holds the keyboard
        folder = next(arg for arg in cmd if arg.startswith('WorkingDirectory=')).split('=', 1)[1]
        self.assertTrue(os.path.isdir(os.path.join(folder, 'ledlab', 'screensaver')))

    def test_a_press_stops_it_when_it_is_on(self):
        switch, done, calls = self.switch(True)
        switch.press(now=10.0)
        self.assertTrue(done.wait(2))
        self.assertEqual(calls[0], ['systemctl', '--user', 'stop', 'rgb-screensaver.service'])

    def test_a_double_press_is_one_press(self):
        switch = control.Switch(Mock(return_value=Mock(returncode=0)), lambda: True)
        self.assertTrue(switch.press(now=10.0))                        # a stop
        self.assertFalse(switch.press(now=10.5))
        self.assertTrue(switch.press(now=11.2))

    def test_a_press_just_after_a_start_does_not_stop_it(self):
        """A scene can take 1.7 s to appear: a press again 1.8 s in must not stop it
        before a single frame."""
        state = {'running': False}
        done, calls = threading.Event(), []

        def run(cmd, **kw):
            calls.append(cmd[0])
            state['running'] = cmd[0] == 'systemd-run'
            done.set()
            return Mock(returncode=0)
        switch = control.Switch(run, lambda: state['running'])
        self.assertTrue(switch.press(now=10.0))
        self.assertTrue(done.wait(2))
        self.assertFalse(switch.press(now=11.8))                       # still coming up: not a stop
        self.assertFalse(switch.press(now=12.9))
        done.clear()
        self.assertTrue(switch.press(now=13.1))                        # after the guard: a stop
        self.assertTrue(done.wait(2))
        self.assertEqual(calls, ['systemd-run', 'systemctl'])

    def test_the_lock_says_whether_one_is_showing(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_RUNTIME_DIR': folder}):
            self.assertFalse(control.running())                        # no lock file at all
            held = control.hold_lock()
            self.assertIsNotNone(held)
            self.assertTrue(control.running())
            self.assertIsNone(control.hold_lock())                     # a second one may not start
            os.close(held)
            self.assertFalse(control.running())                        # a dead one lets go by itself

    def test_controls_route_the_middle_key_and_remember_it_for_the_squeeze(self):
        controls = Controls(State(None), Mock())
        controls.screensaver = Mock()              # a real press would take over the monitor
        controls.shortcuts = Mock()
        controls.on_event(('key', SCREEN_KEY, True))
        controls.screensaver.press.assert_called_once_with()
        self.assertIn(SCREEN_KEY, controls.pressed)
        controls.on_event(('key', SCREEN_KEY, False))
        self.assertEqual(controls.screensaver.press.call_count, 1)
        controls.shortcuts.press.assert_not_called()

    def test_the_key_sits_between_the_shortcuts_and_the_themes(self):
        from ledlab.shortcuts import KEYS as LAUNCHER_KEYS
        self.assertEqual(SCREEN_KEY, 7)            # row 3 of 4, the middle column
        self.assertNotIn(SCREEN_KEY, LAUNCHER_KEYS)
        self.assertNotIn(SCREEN_KEY, controlsmod.THEME_KEYS)


class ScreenKeyPictureTests(unittest.TestCase):
    PAGE = 1016

    def loops(self):
        for name in key_icons.SCREENS:
            with self.subTest(name=name):
                source = key_icons.load(name)
                self.assertIsNotNone(source, f'key_icons/{name}.py is missing or broken')
                yield name, source[0], source[1]

    def test_there_is_a_picture_for_every_theme_and_beads_stands_in_for_the_rest(self):
        self.assertEqual(set(key_icons.SCREENS), {screen_icon(name) for name, _ in controlsmod.THEME_KEYS.values()})
        self.assertEqual(screen_icon('candydrip'), 'screen_beads')

    def test_every_loop_joins_up_and_draws_the_same_every_time(self):
        for name, loop, render in self.loops():
            self.assertAlmostEqual(loop * deck_icons.HZ, round(loop * deck_icons.HZ), 6)
            self.assertTrue(0.0 <= key_icons.POSTER_S[name] < loop)
            first = render(0.0)
            self.assertEqual((first.size, first.mode), ((160, 160), 'RGB'))
            self.assertEqual(first.tobytes(), render(0.0).tobytes())
            diff = ImageChops.difference(first, render(loop))
            self.assertLessEqual(max(hi for _, hi in diff.getextrema()), 4, name)

    def test_every_frame_fits_five_usb_pages_and_the_sleeping_still_reads(self):
        from ledlab.deck import Deck
        for name, loop, render in self.loops():
            sizes = [len(Deck.jpeg(render(i / deck_icons.HZ))) for i in range(round(loop * deck_icons.HZ))]
            self.assertLessEqual(max(sizes), 5 * self.PAGE, name)
            still = ImageEnhance.Color(render(key_icons.POSTER_S[name])).enhance(deck_icons.IDLE_SATURATION)
            still = still.point(lambda v: int(v * deck_icons.IDLE_LEVEL))
            self.assertGreater(max(hi for _, hi in still.getextrema()), 60, name)
            self.assertGreater(sum(ImageStat.Stat(still).mean) / 3, 3.5, name)

    def bank(self, names):
        bank = deck_icons.IconBank(start=False)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (i * 5, 200, 90)).tobytes())
                              for i in range(36)] for name in names}
        bank.ready.set()
        return bank

    def test_the_key_sleeps_while_off_plays_while_on_and_follows_the_theme(self):
        key = deck_icons.ToggleKey(self.bank(['screen_beads', 'screen_ember']), SCREEN_KEY)
        asleep = key.pictures('screen_beads', False, 0.0, 1.0, 100.0, {})
        self.assertEqual(set(asleep), {SCREEN_KEY})
        self.assertEqual(key.pictures('screen_beads', False, 1.0, 1.0, 101.0, {}), {})     # a still: sent once
        waking = key.pictures('screen_beads', True, 1.0, 1.0, 102.0, {})
        self.assertEqual(set(waking), {SCREEN_KEY})
        a = key.pictures('screen_beads', True, 5.0, 1.0, 110.0, {})                        # awake: it plays
        b = key.pictures('screen_beads', True, 5.5, 1.0, 110.5, {})
        self.assertNotEqual(a[SCREEN_KEY], b[SCREEN_KEY])
        self.assertNotEqual(a[SCREEN_KEY], asleep[SCREEN_KEY])
        self.assertEqual(set(key.pictures('screen_ember', True, 5.5, 1.0, 110.6, {})), {SCREEN_KEY})
        self.assertEqual(key.pictures('screen_firefly', True, 6.0, 1.0, 111.0, {}), {})    # not drawn yet: its colour stays

    def test_the_deck_covers_the_key_with_its_picture_once_it_is_ready(self):
        calls = []
        fake = Mock()
        fake.events.side_effect = lambda timeout: time.sleep(timeout) or ()
        fake.key_color.side_effect = lambda k, *rgb, force=False: calls.append(('color', k))
        fake.key_jpeg.side_effect = lambda k, jpeg: calls.append(('picture', k))
        state = State(None)
        controls = Controls(state, Mock())
        controls.screensaver = Mock(on=False)
        bank = self.bank(list(key_icons.THEMES) + ['screen_beads'])
        with patch.object(engine.deckmod, 'Deck', return_value=fake):
            deck = engine.Deck(controls, bank)
        try:
            deck.send(([(10, 20, 30)] * 12, 1.0, state.view(), 'beads', 0.0))
            self.assertIn(('picture', SCREEN_KEY), calls)
            self.assertNotIn(('color', SCREEN_KEY), calls)
            calls.clear()
            deck.send(([(10, 20, 30)] * 12, 1.0, state.view(), 'ember', 0.1))    # ember's is not ready
            self.assertIn(('color', SCREEN_KEY), calls)
        finally:
            deck.close(restore=False)


class WireTests(unittest.TestCase):
    """wl.Display against a few lines standing in for the compositor."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, 'wayland-test')
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(self.path)
        self.server.listen(1)
        self.received = []
        self.thread = threading.Thread(target=self.compositor, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.close()
        self.folder.cleanup()

    def compositor(self):
        """Answers get_registry with two globals and every sync with done + delete_id."""
        try:
            peer, _ = self.server.accept()
        except OSError:
            return
        data = b''
        with peer:
            while True:
                try:
                    chunk = peer.recv(65536)
                except OSError:
                    return
                if not chunk:
                    return
                data += chunk
                while len(data) >= 8:
                    ident, opcode, size = struct.unpack_from('<IHH', data)
                    if len(data) < size:
                        break
                    body, data = data[8:size], data[size:]
                    self.received.append((ident, opcode, body))
                    if ident == 1 and opcode == 1:                      # get_registry
                        registry, = struct.unpack('<I', body)
                        for name, interface, version in ((1, b'wl_compositor', 6), (2, b'wp_viewporter', 1)):
                            text = interface + b'\0'
                            text += b'\0' * (-len(text) % 4)
                            event = struct.pack('<II', name, len(interface) + 1) + text + struct.pack('<I', version)
                            peer.sendall(struct.pack('<IHH', registry, 0, 8 + len(event)) + event)
                    elif ident == 1 and opcode == 0:                    # sync
                        callback, = struct.unpack('<I', body)
                        peer.sendall(struct.pack('<IHHI', callback, 0, 12, 0)
                                     + struct.pack('<IHHI', 1, 1, 12, callback))    # done, then delete_id

    def test_globals_requests_and_reused_ids(self):
        display = wl.Display(self.path)
        try:
            self.assertEqual(display.globals, {'wl_compositor': [(1, 6)], 'wp_viewporter': [(2, 1)]})
            compositor = display.bind('wl_compositor', 4)
            self.assertEqual((compositor.interface, compositor.version), ('wl_compositor', 4))
            self.assertIsNone(display.bind('wp_presentation', 2))       # not offered
            surface = compositor.create_surface()
            surface.damage_buffer(1, 2, 3, 4)
            surface.attach(None, 0, 0)
            display.roundtrip()
            bind = next(body for ident, opcode, body in self.received if ident == display.registry.id)
            self.assertEqual(bind, struct.pack('<II', 1, 14) + b'wl_compositor\0\0\0'
                             + struct.pack('<II', 4, compositor.id))
            sent = [(opcode, body) for ident, opcode, body in self.received if ident == surface.id]
            self.assertEqual(sent, [(9, struct.pack('<iiii', 1, 2, 3, 4)), (1, struct.pack('<Iii', 0, 0, 0))])
            # the sync callbacks were deleted by the compositor: their id is used again
            before = display._next
            for _ in range(5):
                display.roundtrip()
            self.assertEqual(display._next, before)
        finally:
            display.close()


class MonitorTests(unittest.TestCase):
    def test_the_peak_brightness_is_read_from_the_monitors_own_data(self):
        block = bytearray(128)
        block[0], block[2] = 0x02, 4 + 7
        block[4:11] = bytes([0xE6, 0x06, 0x05, 0x01, 115, 88, 1])      # an HDR static metadata block
        edid = bytes(128) + bytes(block)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'edid')
            with open(path, 'wb') as data:
                data.write(edid)
            with patch('glob.glob', return_value=[path]):
                self.assertAlmostEqual(show.monitor_peak_nits(), 50 * 2 ** (115 / 32), 3)   # 604 nits
            with patch('glob.glob', return_value=[]):
                self.assertEqual(show.monitor_peak_nits(default=321.0), 321.0)

    def test_it_follows_the_lights_theme_and_keeps_showing_through_a_restart(self):
        follow = show.Follow()
        reply = Mock()
        reply.__enter__ = lambda s: s
        reply.__exit__ = lambda *a: False
        for scene, expected in (('ember', 'ember'), ('candydrip', None)):
            reply.read.return_value = ('{"scene": "%s", "brightness_percent": 80}' % scene).encode()
            with patch('urllib.request.urlopen', return_value=reply) as asked:
                self.assertEqual(follow.read(), expected)
            self.assertEqual(asked.call_args.args[0], 'http://127.0.0.1:27600/v1/controls')   # the settings alone
        with patch('urllib.request.urlopen', side_effect=OSError('refused')):
            self.assertIsNone(follow.read())


def spare_card():
    """True when there is a card to draw the scenes on (else those tests are skipped): the
    monitor's own, and only while the screen saver is not showing on it. Only what is not
    there skips: once a card is there, a fault in making its context fails the tests that
    draw."""
    try:
        from ledlab.screensaver import gl                      # Linux's own drawing libraries
        from ledlab.screensaver.tools import Showing, card_for
    except (ImportError, OSError):
        return False
    if gl._MISSING:                                            # it loads, and says there is nothing to draw with
        return False
    try:
        card_for()
    except Showing:
        return False
    return bool(gl.cards())


def firefly_scenes():
    """firefly, and its reworked version while there is one."""
    return ('firefly',) + (('firefly' + show.NEXT,) if show.reworked('firefly') else ())


def moment_for(scene, sky, lane):
    """A showing's moment at which the sky's to-and-fro is `sky` of the way round (0..1) and the moon's
    place among the stars `lane` of the way round its own (to within a few thousandths)."""
    near = ((sky - lane * scene.LANE_PERIOD / scene.SKY_PERIOD) + 0.5) % 1.0 - 0.5
    return lane * scene.LANE_PERIOD + near * scene.SKY_PERIOD


def lowest_moment(scene):
    """The moment at which a showing puts the moon lowest, nearest the trees: the sky turned to its end
    toward the right (a quarter of the way round), the moon at the low side of its path (three quarters)."""
    return moment_for(scene, 0.25, 0.75)


def moments_over_the_whole_range(scene, steps=40):
    """Moments that put the sky and the moon everywhere they can go: every pair of places on a grid of the
    two, the ends included."""
    return [moment_for(scene, i / steps, j / steps) for i in range(steps) for j in range(steps)]


# A fragment shader that draws nothing and writes down where fly.vert put the one mote it was drawn with.
MOTE_PROBE = """
flat in vec2 vCentre;
flat in vec3 vDepth;
uniform int uProbe;
layout(std430, binding = 1) buffer Seen { vec4 seen[]; };
out vec4 color;
void main() { seen[uProbe] = vec4(vCentre, vDepth.z, 1.0); color = vec4(0.0); }
"""


class MotePlaces:
    """Where firefly's motes are on the picture, read off the scene's own vertex shader (fly.vert) on the card.
    The scene draws its frame at the moment asked for, so what it hands the motes is its own; then each mote is
    drawn alone (fly.vert's uCount below 0 picks mote -uCount) with MOTE_PROBE, which writes down where it was
    put. Every mote is made bright enough to be drawn (uMote's first two): its place does not hang on how
    bright it is. One off the picture is left out."""

    def __init__(self, rig, folder):
        import ctypes
        from ledlab.screensaver import gl as G
        self.G, self.ctypes, self.rig = G, ctypes, rig
        self.scene = scene = rig.renderer.scene
        with open(os.path.join(folder, 'mote-probe.frag'), 'w') as out:
            out.write(MOTE_PROBE)
        self.probe = rig.ctx.program(fs='mote-probe.frag', vs='fly.vert', defines=scene.defines,
                                     dirs=[scene.kit.folder, folder])
        self.target = rig.ctx.target(rig.w, rig.h, 'rgba8')
        self.count = scene.motes
        self.seen = rig.ctx.buffer(data=bytes(16 * self.count))
        G._GL.setdefault('glGetBufferSubData', (None, [G._U, G._SIZE, G._SIZE, G._P]))

    def handed(self, t):
        """What the scene hands its fireflies and motes in its frame at t: (uniforms, buffers)."""
        from ledlab.screensaver.engine import Frame
        scene, kit, seen = self.scene, self.scene.kit, {}
        draw = kit.draw_instances

        def spy(program, *a, **k):
            if program is scene.fly:
                seen.update(uniforms=k['uniforms'], buffers=k['buffers'])
            return draw(program, *a, **k)
        with patch.object(kit, 'draw_instances', spy):
            scene.render(Frame(t, 1 / 165, 1, self.rig.w, self.rig.h, self.rig.renderer.headroom))
        return seen['uniforms'], seen['buffers']

    def at(self, t, ids):
        """{id: (x, y, z)}: where each mote is at t, picture heights from the middle, and metres away."""
        G, C = self.G, self.ctypes
        uniforms, buffers = self.handed(t)
        fixed = self.scene.fixed['fly']
        given = {'uRes': (float(self.rig.w), float(self.rig.h)), **fixed, **uniforms,
                 'uMote': (1e9, 1e9, *fixed['uMote'][2:])}
        self.seen.write(bytes(16 * self.count))
        for i in ids:
            given.update(uCount=-i, uProbe=i)
            self.rig.ctx.draw_instances(self.probe, self.target, 1, uniforms=given, blend=None,
                                        buffers={**buffers, 1: self.seen})
            given = {}                                     # (the rest stays as the first draw left it)
        G.gl.glMemoryBarrier(G.ALL_BARRIER_BITS)
        raw = (C.c_float * (4 * self.count))()
        G.gl.glBindBuffer(G.SHADER_STORAGE_BUFFER, self.seen.id)
        G.gl.glGetBufferSubData(G.SHADER_STORAGE_BUFFER, 0, C.sizeof(raw), raw)
        return {i: tuple(raw[4 * i:4 * i + 3]) for i in ids if raw[4 * i + 3] == 1.0}

    def across(self, t, ids, frames=2, hz=165.0):
        """{id: [x in pixels of the monitor (2160 to a picture height), frame by frame from t]} for the motes on
        the picture in every one of those frames and not taken back to the other side between two of them."""
        seen = [self.at(t + k / hz, ids) for k in range(frames)]
        out = {}
        for i in ids:
            xs = [frame[i][0] * 2160 for frame in seen if i in frame]
            if len(xs) == frames and all(abs(b - a) < 500 for a, b in zip(xs, xs[1:])):
                out[i] = xs
        return out


class SkyTests(unittest.TestCase):
    """firefly's sky, worked out in Python alone (no card needed): where a showing puts the moon and how
    it moves. A pixel of an OLED wears with the light it gives: were every showing to start the sky at
    the same point of a sine that stands nearly still for minutes at each end, the moon would lie on the
    same pixels every time (on the moon's worst pixel, 6.9 minutes at white in a half-hour showing)."""

    def scenes(self):
        import importlib
        return [importlib.import_module(f'ledlab.screensaver.scenes.{name}') for name in firefly_scenes()]

    @staticmethod
    def before(scene, t):
        """Where the moon is t seconds into a showing whose sky starts at the same point of the sine
        every time."""
        return scene.on_sky(scene.MOON_AT, scene.turn(scene.POLE, math.radians(2.5) * math.sin(2 * math.pi * t / 2400.0)))

    def test_without_a_moment_the_sky_starts_where_it_always_did(self):
        """The tests and the off-screen tools give no moment: a picture so many seconds in is the same
        picture every run, and it starts as the scene always started."""
        from ledlab.screensaver import tools
        from ledlab.screensaver.__main__ import main
        for scene in self.scenes():
            with self.subTest(scene=scene.__name__):
                self.assertEqual(scene.sky_turn(0.0), 0.0)
                self.assertLess(math.dist(scene.moon_place(0.0), scene.MOON_AT), 1e-12)
                went, was = (math.dist(f(1.0), scene.MOON_AT) for f in (scene.moon_place, lambda t: self.before(scene, t)))
                self.assertAlmostEqual(went / was, 1.0, delta=0.02)    # off the same way at the same pace as before
                self.assertLess(math.dist(scene.moon_place(1.0), self.before(scene, 1.0)) / was, 0.03)
        self.assertIsNone(inspect.signature(tools.Rig).parameters['showing'].default)
        with patch.object(tools, 'shots') as shots:
            main(['shots', 'firefly', '--at', '2'])
        self.assertIsNone(shots.call_args.args[0].showing)

    def test_a_moment_moves_the_moon_and_showings_spread_it_over_its_whole_place(self):
        import random
        rng = random.Random(7)
        for scene in self.scenes():
            with self.subTest(scene=scene.__name__):
                turns, lanes, moved = [], [], 0
                for _ in range(400):
                    s = rng.uniform(0.0, show.SHOWING_SPAN)
                    turns.append(scene.sky_turn(s) / math.radians(scene.SKY_SWING))
                    lanes.append(scene.even_swing(s / scene.LANE_PERIOD))
                    moved += math.dist(scene.moon_place(s), scene.MOON_AT) * 2160 > 10.0
                self.assertGreater(moved, 380)                         # nearly every showing puts it somewhere else
                for spread in (turns, lanes):                          # and over all of its place, evenly
                    self.assertLess(min(spread), -0.95)
                    self.assertGreater(max(spread), 0.95)
                    self.assertLess(abs(sum(spread) / len(spread)), 0.1)
                    self.assertGreater(sum(1 for v in spread if abs(v) > 0.5), 150)   # even: half the showings, not a few

    def test_both_scenes_are_given_the_same_sky_for_the_same_moment(self):
        """So that the flip (show --compare) shows the same sky in each."""
        scenes = self.scenes()
        if len(scenes) < 2:
            self.skipTest('firefly has no reworked scene just now')
        old, new = scenes
        for name in ('LATITUDE', 'SKY_SWING', 'SKY_PACE', 'SKY_TURN', 'SKY_PERIOD', 'MOON_LANE', 'LANE_PERIOD'):
            self.assertEqual(getattr(old, name), getattr(new, name), name)
        for s in (0.0, 1.0, 777.7, 123456.0, 2.5e7):
            self.assertEqual(old.turn(old.POLE, old.sky_turn(s)), new.turn(new.POLE, new.sky_turn(s)))
            self.assertEqual(old.even_swing(s / old.LANE_PERIOD), new.even_swing(s / new.LANE_PERIOD))
        self.assertLess(math.degrees(math.acos(sum(a * b for a, b in zip(old.ACROSS, new.ACROSS)))), 1.0)

    def test_the_show_picks_a_new_moment_each_showing_and_gives_both_versions_the_same(self):
        made = []

        def make():
            made.append(Mock(name=f'renderer{len(made)}'))
            return made[-1]
        with patch.object(show, 'reworked', side_effect=lambda name: name == 'firefly'), patch('builtins.print'):
            stage = show.Stage(make, compare=True)
            seen = []
            for _ in range(3):                                         # three showings, one after the other
                stage.start('firefly')
                first, second = (renderer.start.call_args for renderer in made)
                self.assertEqual(first.args, ('firefly',))
                self.assertEqual(second.args, ('firefly_next',))
                self.assertEqual(first.kwargs['showing'], second.kwargs['showing'])
                self.assertTrue(0.0 <= first.kwargs['showing'] < show.SHOWING_SPAN)
                seen.append(first.kwargs['showing'])
        self.assertEqual(len(set(seen)), 3)

    def test_the_moon_keeps_to_its_place_over_the_whole_range(self):
        """Its middle stays within the sky's to-and-fro along its path and MOON_LANE across it: the place
        whose ends the pictures show, and whose clearance of the trees SceneTests reads off the wood."""
        for scene in self.scenes():
            with self.subTest(scene=scene.__name__):
                ends = [scene.on_sky(scene.MOON_AT, scene.turn(scene.POLE, math.radians(a) * scene.SKY_SWING))
                        for a in (-1.0, 1.0)]
                way = ((ends[1][0] - ends[0][0]) / math.dist(*ends), (ends[1][1] - ends[0][1]) / math.dist(*ends))
                for s in moments_over_the_whole_range(scene):
                    x, y = scene.moon_place(s)
                    dx, dy = x - scene.MOON_AT[0], y - scene.MOON_AT[1]
                    along, off = dx * way[0] + dy * way[1], dx * -way[1] + dy * way[0]
                    self.assertLess(abs(along), 0.5 * math.dist(*ends) + 0.003, s)
                    self.assertLess(abs(off), scene.MOON_LANE + 0.003, s)
                lowest = scene.moon_place(lowest_moment(scene))
                self.assertLess(lowest[1], min(e[1] for e in ends) - 0.9 * scene.MOON_LANE * scene.ACROSS[1])

    def test_the_pace_is_even_turns_gently_and_is_never_faster_than_before(self):
        """Measured: the sine lets a tenth of the swing at each end hold 2.05 times its even
        share of the time; this pace gives the end tenths 1.11. Its turn: under half pace for about 13 s,
        the speed changing by under 0.04 px a second in any second; its fastest 0.417 px a second on the
        screen against the sine's 0.420."""
        for scene in self.scenes():
            with self.subTest(scene=scene.__name__):
                period, swing = scene.SKY_PERIOD, math.radians(scene.SKY_SWING)
                tenths = [0] * 10
                for i in range(20000):
                    v = scene.sky_turn((i + 0.5) / 20000 * period) / swing
                    tenths[min(9, int((v + 1.0) * 5.0))] += 1
                self.assertLess(max(tenths) / 2000, 1.15, tenths)     # no dwell at the turns
                fastest = max(math.dist(self.before(scene, t), self.before(scene, t + 1 / 165)) * 165
                              for t in range(0, 2400, 5))
                for s0 in moments_over_the_whole_range(scene, steps=12):
                    was = None
                    for k in range(int(period / 4)):                   # a quarter of the way round from there, second by second
                        a, b = scene.moon_place(s0 + 4 * k), scene.moon_place(s0 + 4 * k + 1 / 165)
                        speed = math.dist(a, b) * 165
                        self.assertLessEqual(speed, fastest, s0)       # never faster than before, frame to frame: no jump
                        if was is not None:
                            self.assertLess(abs(speed - was) * 2160, 0.15, s0)   # no jolt at a turn (in 4 s)
                        was = speed


@unittest.skipUnless(spare_card(), 'no graphics card to draw on, or the screen saver is showing on it')
class SceneTests(unittest.TestCase):
    """Every scene, drawn small and off-screen: it builds, lights the picture, stays
    within the screen's range, and is the same at 165 and at 60 frames a second."""
    SIZE = (640, 270)

    def rig(self, name, step_hz=165.0, options=None, size=None, showing=None):
        from ledlab.screensaver.tools import Rig, Showing
        try:
            rig = Rig(name, size or self.SIZE, step_hz=step_hz, options=options, showing=showing)
        except Showing as why:                                         # the owner switched it on mid-run
            self.skipTest(str(why))
        rig.lookout.stop = self.skipTest                               # ... or switches it on while this one draws
        self.addCleanup(rig.close)
        return rig

    def scenes(self):
        """The themes' scenes, and beside each its reworked version while there is one."""
        from ledlab.screensaver.engine import NAMES
        return NAMES + tuple(name + show.NEXT for name in NAMES if show.reworked(name))

    def test_every_theme_has_a_scene_that_draws(self):
        from ledlab.screensaver.engine import NAMES
        self.assertEqual(set(NAMES), {name for name, _ in controlsmod.THEME_KEYS.values()})
        for name in self.scenes() + ('example',):
            with self.subTest(name=name):
                rig = self.rig(name)
                rig.advance_to(2.0)
                stats = rig.renderer.stats()
                self.assertEqual(rig.ctx.errors(), [])
                self.assertGreater(stats['peak'], 0.05)                # something is lit
                self.assertLess(stats['mean'], 0.25)                   # an OLED dims a bright picture
                image = rig.picture('sdr')
                self.assertEqual(image.size, self.SIZE)
                self.assertGreater(max(hi for _, hi in image.getextrema()), 30)

    def test_a_scene_looks_the_same_stepped_coarser(self):
        for name in self.scenes():
            with self.subTest(name=name):
                means = []
                for step_hz in (165.0, 60.0):                          # one rig at a time: only the newest GL context is current
                    rig = self.rig(name, step_hz=step_hz)
                    rig.advance_to(6.0)
                    means.append(rig.renderer.stats()['mean'])
                    rig.close()
                a, b = means
                self.assertLess(abs(a - b), 0.5 * max(a, b) + 0.002, (a, b))

    def test_the_moon_is_pixels_off_on_its_unlit_side_beside_its_bright_limb(self):
        """firefly's moon, and its reworked one while there is one, dark on its unlit side to show
        an OLED's contrast between lit moon and dark shadow. Its unlit side is pixels switched off
        (the zones' black: under 0.002 of white, where the sky round it is not), a few pixels from a
        lit limb in the screen's highlights. And so it is
        where a showing's moment puts it (here the lowest place a showing can give it, near the trees):
        the moon is drawn where moon_place() says."""
        import importlib
        for name in firefly_scenes():
            scene = importlib.import_module(f'ledlab.screensaver.scenes.{name}')
            for showing in (None, lowest_moment(scene)):
                with self.subTest(name=name, showing=showing):
                    rig = self.rig(name, size=(1280, 540), showing=showing)
                    rig.advance_to(2.0)                                # (no cloud or haze over it yet)
                    (x, y), r, (sx, sy) = scene.moon_place((showing or 0.0) + rig.renderer.t), scene.MOON_RADIUS, scene.SUN_DIR
                    if showing is None:
                        self.assertLess(math.dist((x, y), scene.MOON_AT) * rig.h, 2.0)     # where it always started
                    else:
                        self.assertGreater(math.dist((x, y), scene.MOON_AT) * rig.h, 20.0)

                    def brightest(toward_sun, view):                   # round a point that many radii from its middle
                        px = round(((x + r * toward_sun * sx) / (rig.w / rig.h) + 0.5) * rig.w)
                        py = round((0.5 - (y + r * toward_sun * sy)) * rig.h)
                        patch = rig.picture(view, (px - 1, py - 1, 3, 3))
                        return max(hi for _, hi in patch.getextrema())
                    self.assertEqual(brightest(-0.5, 'zones'), 0)      # its unlit side
                    self.assertGreater(brightest(-2.5, 'zones'), 0)    # the sky beside it
                    self.assertGreater(brightest(0.85, 'sdr'), 150)    # its lit limb
                    rig.close()

    def test_the_trees_and_the_frame_stay_clear_of_the_moon_wherever_a_showing_puts_it(self):
        """Over the whole range of the sky's to-and-fro and of the moon's own place among the stars, its
        disc keeps more than a radius of open sky above the treetops of the scene's own wood (read from
        the wood's pictures as the scene built them) and more than a radius inside the frame."""
        import importlib
        for name in firefly_scenes():
            with self.subTest(name=name):
                scene = importlib.import_module(f'ledlab.screensaver.scenes.{name}')
                rig = self.rig(name, size=(1280, 540))
                built, w, h = rig.renderer.scene, rig.w, rig.h
                tops = [-0.5] * w                                      # the highest leaf in each column (picture heights)
                for wood in (built.trees_far, built.stand):
                    data, (tw, th) = rig.ctx.pixels(wood)
                    for row in range(th):                              # top row first: row r is at 0.5 - (r + 0.5) / h
                        for col in range(tw):
                            if data[(row * tw + col) * 4 + 3] and tops[col] < 0.5 - (row + 0.5) / h:
                                tops[col] = 0.5 - (row + 0.5) / h
                rig.close()
                r, aspect, clearest = scene.MOON_RADIUS, w / h, 1.0
                for s in moments_over_the_whole_range(scene):
                    x, y = scene.moon_place(s)
                    c0, c1 = (max(0, min(w - 1, round(((x + k * r) / aspect + 0.5) * w))) for k in (-2.0, 2.0))
                    clearest = min(clearest, y - r - max(tops[c0:c1 + 1]))
                    self.assertLess(abs(x) + 2 * r, aspect / 2, s)
                    self.assertLess(abs(y) + 2 * r, 0.5, s)
                self.assertGreater(clearest, r)

    def test_haze_crossing_the_moon_veils_its_dark_side_evenly_not_in_stripes(self):
        """firefly's moon while its first band of haze crosses it (about 110 to 150 s in). The
        haze lifts the unlit side, and evenly: its fibres, with only black behind them there, read as
        stripes on the moon itself, a banded planet. Along a line
        across the wind through the unlit side, neighbouring pixels may differ only a little."""
        import importlib
        name = 'firefly'
        scene = importlib.import_module(f'ledlab.screensaver.scenes.{name}')
        for showing in (None, lowest_moment(scene)):              # the first band follows the moon wherever it is
            rig = self.rig(name, step_hz=30.0, size=(1280, 540), showing=showing)
            for t in (125.0, 130.0, 135.0):
                with self.subTest(showing=showing, t=t):
                    rig.advance_to(t)
                    x, y = scene.moon_place((showing or 0.0) + rig.renderer.t)     # where it is now
                    r, (sx, sy), (wx, wy) = scene.MOON_RADIUS, scene.SUN_DIR, scene.HAZE_WIND
                    line = []
                    for k in range(-6, 7):                             # 0.09 radii apart, across the wind
                        px = x + r * (-0.45 * sx - 0.09 * k * wy)
                        py = y + r * (-0.45 * sy + 0.09 * k * wx)
                        spot = (round((px / (rig.w / rig.h) + 0.5) * rig.w), round((0.5 - py) * rig.h), 1, 1)
                        line.append(max(rig.picture('sdr', spot).getpixel((0, 0))))
                    self.assertGreater(min(line), 10, line)            # the haze is over it, lifting the black
                    self.assertLessEqual(max(abs(a - b) for a, b in zip(line, line[1:])), 5, line)   # no stripes
            rig.close()

    def test_the_coals_shimmer_and_grain_move_on_evenly_however_long_the_scene_runs(self):
        """ember's last pass: the fast shimmer of hot air over the coals, and the grain that creeps
        across the ones in focus, are noise moved along for as long as the scene runs. Were both
        to ride one clock wrapped at 4096 cells (2.3 a second), 1780.9 s in, 19 s before the
        monitor's 30-minute rest, the shimmer and every grain in focus would change in one frame
        (and again every 1780.9 s). Here the pass is drawn for three frames in a row across
        that moment, the next one, and at hour ten, day thirty and a year, with the rest of the scene
        held still (its heat, its flames, its drift): the frame across the moment changes the
        picture no more than the frame before it, and the patterns still move."""
        rig = self.rig('ember')
        scene, step = rig.renderer.scene, 1.0 / 165.0
        held = ('uShift', 'uFlameT', 'uFlameBase', 'uFlameTile', 'uFlameGlow', 'uFlameAny')
        for moment in (4096 / 2.3, 2 * 4096 / 2.3, 10 * 3600.0, 30 * 86400.0, 365 * 86400.0):
            with self.subTest(moment=moment):
                rig.renderer.t = moment - 2.5 * step                   # frames at the moment - 1.5, - 0.5 and + 0.5 steps
                with patch.object(scene.kit, 'draw', wraps=scene.kit.draw) as draw:
                    for _ in range(3):
                        rig.renderer.step(step)
                passes = [call.args[2] for call in draw.call_args_list if call.args[0] is scene.final]
                self.assertEqual(len(passes), 3)
                pictures = []
                for uniforms in passes:
                    rig.ctx.draw(scene.final, scene.out, {**uniforms, **{name: passes[0][name] for name in held}})
                    pictures.append(rig.picture('sdr'))
                before, across = (sum(ImageStat.Stat(ImageChops.difference(a, b)).mean)
                                  for a, b in zip(pictures, pictures[1:]))
                self.assertGreater(before, 0.0)                        # it moves, frame by frame
                self.assertLess(across, 3.0 * before + 0.05, (before, across))
                self.assertEqual(rig.ctx.errors(), [])

    def test_a_switch_the_scene_does_not_read_is_refused_and_one_it_reads_is_taken(self):
        """`bench ember --set sparks=0` timed the whole scene while it seemed to time it without its
        sparks: ember has never read a switch of that name."""
        from ledlab.screensaver import tools
        turns = {node: held[1] for node, held in tools._TURNS.items()}
        with self.assertRaises(tools.NotASwitch) as refused:
            self.rig('ember', options={'sparks': 0, 'risers': 0})
        said = str(refused.exception)
        self.assertIn('ember reads no switch called sparks, so setting it would change nothing', said)
        self.assertRegex(said, r'\(the switches it read: .*\brisers\b.*\)$')
        self.assertEqual({node: held[1] for node, held in tools._TURNS.items()}, turns)    # its turn on the card is handed back
        rig = self.rig('ember', options={'risers': 0})
        self.assertEqual(rig.renderer.scene.risers, 0.0)

    def test_the_motes_drift_at_their_own_pace_however_long_the_scene_runs(self):
        """firefly's motes, the seeds and midges on the night air (fly.vert). The air carries each across at
        its own pace, so across the screen it runs as it did at the start, however long the scene runs; only
        the sway of its depth changes that, by a tenth at most for the nearest. (Were the way across the
        pace times the time over the width the mote crosses at that moment's depth, the sway would swing
        them to and fro ever wider: the nearest tenth would run at three times their pace ten minutes in
        and eight times half an hour in (the median), half of them backwards.)
        And it runs evenly: ten hours in (the screen saver runs on while the monitor sleeps), frame after
        frame each step across is as long as the one before, where a float's time and way would go in
        uneven steps of a pixel."""
        rig = self.rig('firefly')
        motes = MotePlaces(rig, self.enterContext(tempfile.TemporaryDirectory()))
        placed = motes.at(0.0, range(motes.count))
        near = sorted(placed, key=lambda i: placed[i][2])[:motes.count // 10]       # the nearest tenth
        first = {i: (xs[1] - xs[0]) * 165 for i, xs in motes.across(0.0, near).items()}
        self.assertGreater(len(first), 0.75 * len(near))
        for t in (60.0, 600.0, 1800.0, 3600.0):
            with self.subTest(t=t):
                now = {i: (xs[1] - xs[0]) * 165 for i, xs in motes.across(t, near).items()}
                times = sorted(now[i] / first[i] for i in now if i in first)    # its pace now, for 1 at the start
                self.assertGreater(len(times), 0.6 * len(near))
                self.assertGreater(times[0], 0.85, times[:5])                 # none slower, and none running back
                self.assertLess(times[-1], 1.18, times[-5:])                   # nor faster
        late = motes.across(36000.0, near, frames=6)
        self.assertGreater(len(late), 0.6 * len(near))
        uneven = max(abs((c - b) - (b - a)) for xs in late.values() for a, b, c in zip(xs, xs[1:], xs[2:]))
        self.assertLess(uneven, 0.05)                                          # pixels of the monitor


class ToolTests(unittest.TestCase):
    """The off-screen tools: which card they draw on, and a scene's named switches."""

    def test_switches_are_read_as_numbers_where_they_are_numbers(self):
        from ledlab.screensaver.tools import parse_set
        self.assertEqual(parse_set('sparks=0,grass=2.5,look=old'), {'sparks': 0, 'grass': 2.5, 'look': 'old'})
        self.assertEqual(parse_set(''), {})

    def test_a_set_that_is_not_name_equals_value_is_refused_in_plain_words_before_any_card_is_touched(self):
        """`--set risers` (no value) went on to the scene, which failed somewhere inside its build."""
        import io
        from ledlab.screensaver import tools
        from ledlab.screensaver.__main__ import main
        for wrong in ('risers', '=1', 'risers=0,ash'):
            with self.subTest(wrong=wrong), self.assertRaises(tools.NotASwitch):
                tools.parse_set(wrong)
        with patch.object(tools, 'Rig') as rig, patch('sys.stderr', new_callable=io.StringIO) as said:
            self.assertEqual(main(['bench', 'ember', '--set', 'risers']), 2)
        rig.assert_not_called()
        self.assertEqual(said.getvalue(), "python3 -m ledlab.screensaver bench: --set takes name=value, not 'risers'\n")

    def test_a_scene_keeps_the_names_of_the_switches_it_asked_for(self):
        """What the tools refuse a switch by: a name the scene did not ask for as it was built (the
        real scenes are refused one in SceneTests, on the card)."""
        from ledlab.screensaver.engine import Kit, Scene

        class Asks(Scene):
            def setup(self):
                self.risers = self.kit.opt('risers', 1)
        kit = Kit(None, 4, 4, '.', 1.0, 1, options={'sparks': 0, 'risers': 0})
        self.assertEqual(Asks(kit).risers, 0)
        self.assertEqual(kit.unread(), ['sparks'])

    def test_the_tools_draw_on_the_monitors_card_and_not_at_all_while_the_screen_saver_shows(self):
        """The tools draw on the monitor's card and never move to another by themselves (another
        card may be busy with other work), and draw nothing while the screen saver shows."""
        from ledlab.screensaver import tools
        with patch.object(control, 'running', return_value=False):
            self.assertEqual(tools.card_for(), 'screen')               # the monitor's card, never another
        with patch.object(control, 'running', return_value=True):
            with self.assertRaises(tools.Showing):                     # no card: its picture must not stutter
                tools.card_for()
            self.assertEqual(tools.card_for('0000:06:00.0'), '0000:06:00.0')   # a card named outright is taken

    def test_a_tool_run_by_hand_waits_for_the_screen_saver_to_end_and_says_why_once(self):
        from ledlab.screensaver import tools
        showing = iter((True, True, True, False))
        with patch.object(control, 'running', side_effect=lambda: next(showing)), \
                patch.object(tools.time, 'sleep') as sleep, patch('builtins.print') as said:
            self.assertEqual(tools.card_for(wait=True), 'screen')
        self.assertEqual(sleep.call_count, 3)
        self.assertEqual(said.call_count, 1)
        self.assertIn('the screen saver is showing', said.call_args[0][0])


class MadeUpCard:
    """The tools with no card and no screen saver: one made-up clock, which drawing moves on (every
    frame and picture drawn takes `cost` of it, and is written down with the moment it was drawn)
    and a wait moves on, and a screen saver that shows from `comes` to `ends` on it."""

    def __init__(self, test, comes, ends=math.inf, cost=0.01, turn=0.0):
        from ledlab.screensaver import tools
        self.tools, self.now, self.comes, self.ends, self.cost = tools, 0.0, comes, ends, cost
        self.drawn, self.said = [], []
        made_up = self

        class Renderer:
            def __init__(self, ctx, w, h, headroom):
                self.t, self.n, self.scene = 0.0, 0, Mock(kit=Mock(unread=lambda: []))

            def start(self, *args):
                pass

            def step(self, dt):
                made_up.draw()
                self.t += dt
                self.n += 1

            def encode(self, *args, **more):
                made_up.draw()

        def queue(node):                                               # another tool's turn first: `turn` seconds
            self.now += turn
        clock = Mock(monotonic=lambda: self.now, perf_counter=lambda: self.now, sleep=self.sleep)
        for patched in (patch.object(tools, 'time', clock), patch.object(tools, 'Renderer', Renderer),
                        patch.object(tools.G, 'pick_card', return_value='/dev/dri/made-up'),
                        patch.object(tools.G, 'Context', side_effect=lambda node: Mock(node=node)),
                        patch.object(tools, 'card_turn', side_effect=queue), patch.object(tools, 'card_done'),
                        patch.object(control, 'running', side_effect=lambda: self.comes <= self.now < self.ends),
                        patch('builtins.print', side_effect=lambda *words, **how: self.said.append(' '.join(map(str, words))))):
            test.enterContext(patched)

    def sleep(self, seconds):
        self.now += seconds

    def draw(self):
        self.drawn.append(self.now)
        self.now += self.cost

    def beside(self):
        """The moments at which something was drawn while the screen saver showed."""
        return [t for t in self.drawn if self.comes <= t < self.ends]


class LookoutTests(unittest.TestCase):
    """The tools look at the screen saver while they draw, not only as they start: a run started
    before the screen saver comes on would go on drawing beside it, and it would show 5 to 41
    frames a second. A run that sees it come stops drawing within about a second (SECOND) and
    draws nothing more while it shows."""
    SECOND = 1.0

    def test_a_run_by_hand_that_sees_it_come_waits_within_a_second_and_goes_on_after(self):
        made_up = MadeUpCard(self, comes=2.5, ends=9.0)
        rig = made_up.tools.Rig('ember', (64, 27), wait=True)
        self.assertEqual(rig.advance_to(10.0), 1650)                  # the whole run, as without it
        self.assertLess(max(made_up.beside()), made_up.comes + self.SECOND + made_up.cost)
        self.assertGreaterEqual(min(t for t in made_up.drawn if t >= made_up.comes + self.SECOND), made_up.ends)
        self.assertEqual(len(made_up.said), 1)                        # it says why, once
        self.assertIn('the screen saver is showing', made_up.said[0])
        self.assertTrue(rig.ctx.finish.called)                        # what was handed to the card is drawn before a look

    def test_a_run_that_cannot_wait_stops_within_a_second_and_draws_nothing_after(self):
        made_up = MadeUpCard(self, comes=2.5)
        tools = made_up.tools
        rig = tools.Rig('ember', (64, 27), wait=False)
        with self.assertRaises(tools.Showing):
            rig.advance_to(10.0)
        self.assertLess(max(made_up.drawn), made_up.comes + self.SECOND + made_up.cost)
        stops = []
        rig.lookout.stop = stops.append                               # where the scene tests skip
        with self.assertRaises(tools.Showing):                        # a picture looks too
            rig.picture()
        self.assertEqual(stops, [tools.SHOWING])
        self.assertLess(max(made_up.drawn), made_up.comes + self.SECOND + made_up.cost)

    def test_bench_stops_and_says_so_when_it_comes_and_times_nothing_beside_it(self):
        import types
        made_up = MadeUpCard(self, comes=5.0)
        tools = made_up.tools
        args = types.SimpleNamespace(scene='ember', size='64x27', card='auto', headroom=3.0, seed=1, set='', showing=None,
                                     warm=1.0, seconds=4.0)
        self.assertIs(tools.bench(args), False)
        self.assertLess(max(made_up.drawn), made_up.comes + self.SECOND + 2 * made_up.cost)
        self.assertEqual(len(made_up.said), 1)
        self.assertIn('the screen saver started, so bench stopped', made_up.said[0])
        tools.card_done.assert_called_once_with('/dev/dri/made-up')   # the card is handed back

    def test_the_screen_saver_is_looked_at_again_once_the_turn_on_the_card_comes(self):
        """The turn can be a long wait behind another tool: here 3 s, and the screen saver came 1 s in."""
        made_up = MadeUpCard(self, comes=1.0, ends=6.0, turn=3.0)
        tools = made_up.tools
        with self.assertRaises(tools.Showing):
            tools.Rig('ember', (64, 27), wait=False)
        tools.card_done.assert_called_once_with('/dev/dri/made-up')   # the turn is handed back
        tools.card_done.reset_mock()
        made_up.now = 0.0
        tools.Rig('ember', (64, 27), wait=True)
        self.assertGreaterEqual(made_up.now, made_up.ends)            # it waited for the end, in its turn
        tools.card_done.assert_not_called()
        self.assertEqual(len(made_up.said), 1)
        self.assertEqual(made_up.drawn, [])

    def test_a_card_named_outright_is_taken_as_named_and_not_looked_after(self):
        made_up = MadeUpCard(self, comes=0.0)
        rig = made_up.tools.Rig('ember', (64, 27), card='0000:0f:00.0', wait=False)
        rig.advance_to(3.0)                                           # no look, no wait, no Showing
        control.running.assert_not_called()


class RestTests(unittest.TestCase):
    """The window notices that no frame is reaching the screen, and then asks for one a second:
    with the monitor put to sleep the desktop goes on taking frames as fast as they come (164 to
    273 a second were seen), and shows none."""

    def setUp(self):
        from ledlab.screensaver import window
        self.window = window
        self.clock = [100.0]
        self.on_screen = True                                          # the monitor is awake and the picture uncovered
        patcher = patch.object(window, 'time', Mock(monotonic=lambda: self.clock[0]))
        patcher.start()
        self.addCleanup(patcher.stop)
        win = self.win = window.Window.__new__(window.Window)
        win.closed, win.reason, win.keys = False, '', []
        win.width = win.height = 64
        win.surface, win.presentation, win.d = Mock(), Mock(), Mock()
        win.slots = [window.Slot(None, Mock()) for _ in range(3)]
        win._callback_due, win._asked, win._unseen_since = False, 0.0, None
        win.shown, win.discarded = [], 0
        asked, told = Mock(handlers={}), Mock(handlers={})
        win.surface.frame.return_value = asked
        win.presentation.feedback.return_value = told

        def desktop(timeout=None):
            # it takes every frame at once and asks for the next, awake or asleep; only while
            # the picture is on the screen does it say that the frame was shown
            if win._callback_due:
                for slot in win.slots:
                    slot.busy = False
                asked.handlers['done'](0)
                if self.on_screen:
                    told.handlers['presented'](0, 0, 0, 0, 0, 0, 0)
                return 1
            self.clock[0] += timeout or 0.0                            # nothing to say: time passes
            return 0
        win.d.dispatch.side_effect = desktop

    def run_for(self, seconds, draw_s=0.004):
        """The show's loop for `seconds`: take a buffer, draw into it (draw_s), hand it over."""
        frames, ends = 0, self.clock[0] + seconds
        while self.clock[0] < ends:
            slot = self.win.acquire(1.0)
            if slot is not None:
                self.clock[0] += draw_s
                self.win.present(slot)
                frames += 1
        return frames

    def test_frames_flow_as_fast_as_they_are_drawn_while_the_screen_shows_them(self):
        self.assertGreater(self.run_for(2.0), 450)                     # 4 ms each
        self.assertFalse(self.win.resting)

    def test_with_none_shown_one_frame_goes_out_a_second_and_the_first_one_shown_ends_the_rest(self):
        self.run_for(1.0)
        self.on_screen = False                                         # the monitor is put to sleep
        self.run_for(2.0)                                              # within a second it is noticed
        self.assertTrue(self.win.resting)
        self.assertIn(self.run_for(10.0), (9, 10, 11))                 # the card rests
        self.on_screen = True                                          # the monitor wakes
        self.assertGreater(self.run_for(2.0), 200)                     # the next frame is shown, and the rate is back
        self.assertFalse(self.win.resting)

    def test_a_long_scene_build_between_two_frames_is_not_taken_for_a_sleeping_monitor(self):
        self.run_for(0.5)
        self.clock[0] += 2.0                                           # two beds baked: nothing handed over meanwhile
        self.win.acquire(1.0)                                          # what the desktop said is read first
        self.assertFalse(self.win.resting)

    def test_a_desktop_that_cannot_say_what_was_shown_is_never_taken_for_asleep(self):
        self.win.presentation = None
        self.on_screen = False
        self.assertGreater(self.run_for(3.0), 700)
        self.assertFalse(self.win.resting)


class HoldTests(unittest.TestCase):
    """show --hold: the picture takes the desktop's shortcuts, so no key leads out of it or reaches a
    window under it. The real thing needs a desktop:
    `python3 tools/hold_trial.py` tries it on a hidden one."""

    def window(self, hold='waiting'):
        from ledlab.screensaver import window
        win = window.Window.__new__(window.Window)
        win.keys, win.closed, win.reason, win.hold = [], False, '', hold
        win.surface, win.d, win._holder, win._forward = Mock(), Mock(), Mock(), Mock()
        win._pins, win._pointer, win._pin = Mock(), Mock(handlers={}), None
        self.asked = win._holder.inhibit_shortcuts.return_value = Mock(handlers={})
        self.pin = win._pins.lock_pointer.return_value = Mock(handlers={})
        return win, window

    def test_it_asks_once_when_the_keyboard_first_comes_and_the_desktop_grants_and_takes_back(self):
        win, window = self.window()
        seat = Mock()
        win._holder.inhibit_shortcuts.assert_not_called()               # no window on the screen yet: nothing to ask about
        win._focus(seat, True)
        win._holder.inhibit_shortcuts.assert_called_once_with(win.surface, seat)
        self.assertEqual(win.hold, 'asked')
        win._focus(seat, False)                                         # the desktop's own question takes the keyboard
        self.asked.handlers['active']()                                 # ... and the owner said Allow
        win._focus(seat, True)
        self.assertEqual((win.hold, win.focused), (window.HELD, True))
        win._holder.inhibit_shortcuts.assert_called_once()              # a second asking is a protocol error
        self.asked.handlers['inactive']()                               # Super+Esc: the desktop's own way out
        self.assertEqual(win.hold, 'released')

    def test_the_pointer_is_pinned_while_the_window_holds_and_freed_with_the_keys(self):
        """A hold on the keyboard alone lets a mouse that moves undo the picture, so the pointer is
        pinned while the window holds, and freed with the keys."""
        win, window = self.window()
        win._focus(Mock(), True)
        win._pins.lock_pointer.assert_not_called()                      # asked, not granted: the mouse is free for the question
        self.asked.handlers['active']()
        win._pins.lock_pointer.assert_called_once_with(win.surface, win._pointer, None, window.PERSISTENT)
        self.assertFalse(win.pointer_held)                              # asked for; the desktop has not said so yet
        self.pin.handlers['locked']()
        self.assertTrue(win.pointer_held)
        self.pin.handlers['unlocked']()                                 # the keyboard is on something else for a moment
        self.assertFalse(win.pointer_held)
        self.pin.handlers['locked']()                                   # ... and back: the desktop sets it again by itself
        win._pin_pointer()
        win._pins.lock_pointer.assert_called_once()                     # a second pin for the same window is a protocol error
        self.asked.handlers['inactive']()                               # Super+Esc: keys and mouse come back together
        self.pin.destroy.assert_called_once_with()
        self.assertEqual((win.hold, win.pointer_held, win._pin), ('released', False, None))

    def test_a_pointer_that_turns_up_after_the_hold_is_pinned_then(self):
        win, window = self.window()
        del win._pointer                                                # a seat with no mouse yet
        win._focus(Mock(), True)
        self.asked.handlers['active']()
        win._pins.lock_pointer.assert_not_called()
        seat = Mock()
        seat.get_pointer.return_value = Mock(handlers={})
        win._inputs(seat, 1)                                            # the mouse is plugged in
        win._pins.lock_pointer.assert_called_once_with(win.surface, seat.get_pointer.return_value, None, window.PERSISTENT)

    def test_esc_closes_a_window_only_while_it_does_not_hold(self):
        win, window = self.window("held")
        win._key(1, 0, window.KEY_ESC, 1)
        self.assertFalse(win.closed)
        for hold in ('released', 'asked', 'waiting', 'absent', 'off'):
            win, window = self.window(hold)
            win._key(1, 0, window.KEY_ESC, 1)
            self.assertTrue(win.closed, hold)

    def test_a_window_that_is_not_to_hold_asks_the_desktop_nothing(self):
        win, window = self.window('off')
        win._focus(Mock(), True)
        win._pin_pointer()
        win._holder.inhibit_shortcuts.assert_not_called()
        win._pins.lock_pointer.assert_not_called()
        self.assertEqual(win.hold, 'off')
        self.assertEqual((window.Window.hold, window.Window.pointer_held), ('off', False))   # a window is made not holding

    def test_it_can_ask_to_be_brought_forward_when_the_desktop_has_such_a_door(self):
        win, window = self.window()
        self.assertTrue(win.come_forward())
        win._forward.present.assert_called_once_with(0)
        win._forward = None
        self.assertFalse(win.come_forward())

    def test_the_three_requests_go_out_as_the_desktop_reads_them(self):
        """The numbers are Mutter 50.1's own (protocols.py): asking for the hold is the manager's second
        request and names a new object, the surface and the seat; coming forward is the fourth request
        of the window's GTK object, with the moment 0; the pin is the constraints' second request and
        names a new object, the surface, the pointer, no region (the whole window) and how long it lasts."""
        from ledlab.screensaver.protocols import INTERFACES
        sent = []
        display = Mock()
        display._send.side_effect = lambda ident, opcode, body, fds: sent.append((ident, opcode, body))
        display._new.side_effect = lambda interface, version: wl.Proxy(display, 40, interface, version)
        manager = wl.Proxy(display, 7, 'zwp_keyboard_shortcuts_inhibit_manager_v1', 1)
        surface, seat = wl.Proxy(display, 8, 'wl_surface', 6), wl.Proxy(display, 9, 'wl_seat', 7)
        made = manager.inhibit_shortcuts(surface, seat)
        self.assertEqual(made.interface, 'zwp_keyboard_shortcuts_inhibitor_v1')
        self.assertEqual([name for name, _ in INTERFACES[made.interface]['events']], ['active', 'inactive'])
        wl.Proxy(display, 10, 'gtk_surface1', 1).present(0)
        pointer = wl.Proxy(display, 11, 'wl_pointer', 7)
        pin = wl.Proxy(display, 12, 'zwp_pointer_constraints_v1', 1).lock_pointer(surface, pointer, None, 2)
        self.assertEqual(pin.interface, 'zwp_locked_pointer_v1')
        self.assertEqual([name for name, _ in INTERFACES[pin.interface]['events']], ['locked', 'unlocked'])
        self.assertEqual(sent, [(7, 1, struct.pack('<III', 40, 8, 9)), (10, 3, struct.pack('<I', 0)),
                                (12, 1, struct.pack('<IIIII', 40, 8, 11, 0, 2))])

    def test_the_journal_has_words_for_every_way_the_hold_can_stand(self):
        from ledlab.screensaver import window
        self.assertEqual(set(show.HOLD_SAYS), {window.HELD, 'released'})
        self.assertEqual(set(show.HOLD_WHY), {'absent', 'waiting', 'asked'})
        self.assertEqual(set(show.POINTER_SAYS), {True, False})

    def test_the_desktop_knows_the_window_by_the_name_its_answer_is_kept_under(self):
        """The desktop remembers the owner's Allow only for a window it knows as an app: a desktop entry
        named after the window's own app id. Without it the question comes back at every showing."""
        from ledlab.screensaver import window
        app_id = inspect.signature(window.Window.__init__).parameters['app_id'].default
        entry = os.path.join(control.REPO, 'deploy', app_id + '.desktop')
        with open(entry) as text:
            lines = text.read().splitlines()
        self.assertIn('[Desktop Entry]', lines)
        self.assertIn('NoDisplay=true', lines)                          # nothing starts it from the desktop's own lists
        self.assertEqual(app_id, control.UNIT)


class CompareTests(unittest.TestCase):
    """show --compare: the scene as it runs against its reworked version, on the keys 1 and 2."""

    def test_the_window_keeps_key_presses_for_the_show_and_esc_still_closes_it(self):
        from ledlab.screensaver import window
        win = window.Window.__new__(window.Window)                     # made not holding: Esc is its way out
        win.keys, win.closed, win.reason = [], False, ''
        win._key(1, 0, 2, 1)                                           # the key 1 goes down
        win._key(2, 0, 2, 0)                                           # ... and up: not a press
        win._key(3, 0, 3, 1)
        self.assertEqual(win.keys, [2, 3])
        self.assertEqual([show.COMPARE_KEYS[key] for key in win.keys], [0, 1])
        win._key(4, 0, window.KEY_ESC, 1)
        self.assertTrue(win.closed)

    def test_a_left_click_is_kept_like_a_key_so_the_flip_needs_no_keyboard_focus(self):
        """A show started from a session, not by a person's own key press, may get no key at all
        (once no key 1, 2 or Esc in four minutes): a left click is kept like a key."""
        from ledlab.screensaver import window
        win = window.Window.__new__(window.Window)
        win.keys = []
        seat, pointer = Mock(), Mock(handlers={})
        seat.get_pointer.return_value = pointer
        win._inputs(seat, 1)                                           # the seat has a pointer
        pointer.handlers['button'](7, 0, window.BTN_LEFT, 1)           # pressed
        pointer.handlers['button'](8, 0, window.BTN_LEFT, 0)           # let go: not a press
        self.assertEqual(win.keys, [window.BTN_LEFT])
        self.assertIn(window.BTN_LEFT, show.COMPARE_TOGGLE)

    def test_the_reworked_scene_stands_beside_the_one_that_runs_and_the_keys_choose(self):
        from ledlab.screensaver.window import BTN_LEFT
        made = []

        def make():
            made.append(Mock(name=f'renderer{len(made)}'))
            return made[-1]
        with patch.object(show, 'reworked', side_effect=lambda name: name == 'beads'), patch('builtins.print'):
            stage = show.Stage(make, compare=True)
            self.assertEqual(stage.start('beads'), 'beads')
            made[0].start.assert_called_once_with('beads', showing=stage.moment)
            made[1].start.assert_called_once_with('beads_next', showing=stage.moment)
            self.assertIs(stage.renderer, made[1])                     # the reworked one shows first
            stage.flip(0)
            self.assertIs(stage.renderer, made[0])
            stage.flip(1)
            self.assertIs(stage.renderer, made[1])
            self.assertTrue(stage.press(2))                            # the key 1
            self.assertIs(stage.renderer, made[0])
            self.assertTrue(stage.press(BTN_LEFT))                     # a click: the other one, either way
            self.assertIs(stage.renderer, made[1])
            self.assertTrue(stage.press(BTN_LEFT))
            self.assertIs(stage.renderer, made[0])
            self.assertFalse(stage.press(30))                          # any other key is not the flip's
            self.assertIs(stage.renderer, made[0])
            stage.start('ember')                                       # nothing reworked beside ember
            made[1].clear.assert_called()
            stage.flip(1)
            self.assertIs(stage.renderer, made[0])
            stage.press(BTN_LEFT)
            self.assertIs(stage.renderer, made[0])

    def test_a_reworked_scene_that_will_not_build_leaves_the_one_that_runs(self):
        old, new = Mock(), Mock()
        new.start.side_effect = RuntimeError('a shader would not compile')
        renderers = iter((old, new))
        with patch.object(show, 'reworked', return_value=True), patch('builtins.print'):
            stage = show.Stage(lambda: next(renderers), compare=True)
            stage.start('beads')
            self.assertIs(stage.renderer, old)

    def test_without_compare_there_is_one_renderer_and_no_second_scene(self):
        with patch.object(show, 'reworked', return_value=True), patch('builtins.print'):
            stage = show.Stage(Mock, compare=False)
            stage.start('beads')
            self.assertIsNone(stage.next)
            self.assertIs(stage.renderer, stage.as_it_runs)


if __name__ == '__main__':
    unittest.main()
