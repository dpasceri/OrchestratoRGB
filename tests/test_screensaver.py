"""The screen saver as any PC meets it: the deck's key starts it in a user unit of its own
and stops it by stopping that unit, so its stop needs no key or mouse; the hold never locks a person
out; the off-screen tools draw only on the monitor's own card and stop drawing while the screen saver
shows; no bright thing lies on the same pixels showing after showing; and every scene builds and
lights the picture, drawn off-screen on the monitor's card (skipped where there is no card, or while
the screen saver shows). Nothing here opens a window or starts the real screen saver. The other names
here are helpers a PC's own tests import."""
import inspect
import math
import os
import struct
import threading
import unittest
from unittest.mock import Mock, patch


from orchestratorgb.devices.deck import controls as controlsmod, theme_menu
from orchestratorgb.screensaver import control, show, wl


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
        self.assertEqual(cmd[cmd.index('--') + 2:], ['-m', 'orchestratorgb.screensaver', 'show', '--hold'])   # the key's showing holds the keyboard
        folder = next(arg for arg in cmd if arg.startswith('WorkingDirectory=')).split('=', 1)[1]
        self.assertTrue(os.path.isdir(os.path.join(folder, 'orchestratorgb', 'screensaver')))

    def test_a_press_stops_it_when_it_is_on(self):
        switch, done, calls = self.switch(True)
        switch.press(now=10.0)
        self.assertTrue(done.wait(2))
        self.assertEqual(calls[0], ['systemctl', '--user', 'stop', 'rgb-screensaver.service'])


def spare_card():
    """True when there is a card to draw the scenes on (else those tests are skipped): the
    monitor's own, and only while the screen saver is not showing on it. Only what is not
    there skips: once a card is there, a fault in making its context fails the tests that
    draw."""
    try:
        from orchestratorgb.screensaver import gl                      # Linux's own drawing libraries
        from orchestratorgb.screensaver.tools import Showing, card_for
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
        from orchestratorgb.screensaver import gl as G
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
        from orchestratorgb.screensaver.engine import Frame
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
        from orchestratorgb.screensaver.engine import scene_place
        return [importlib.import_module(scene_place(name)[0]) for name in firefly_scenes()]

    @staticmethod
    def before(scene, t):
        """Where the moon is t seconds into a showing whose sky starts at the same point of the sine
        every time."""
        return scene.on_sky(scene.MOON_AT, scene.turn(scene.POLE, math.radians(2.5) * math.sin(2 * math.pi * t / 2400.0)))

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


@unittest.skipUnless(spare_card(), 'no graphics card to draw on, or the screen saver is showing on it')
class SceneTests(unittest.TestCase):
    """Every scene, drawn small and off-screen: it builds, lights the picture and stays
    within the screen's range."""
    SIZE = (640, 270)

    def rig(self, name, step_hz=165.0, options=None, size=None, showing=None):
        from orchestratorgb.screensaver.tools import Rig, Showing
        try:
            rig = Rig(name, size or self.SIZE, step_hz=step_hz, options=options, showing=showing)
        except Showing as why:                                         # the owner switched it on mid-run
            self.skipTest(str(why))
        rig.lookout.stop = self.skipTest                               # ... or switches it on while this one draws
        self.addCleanup(rig.close)
        return rig

    def scenes(self):
        """The themes' scenes, and beside each its reworked version while there is one."""
        from orchestratorgb.screensaver.engine import NAMES
        return NAMES + tuple(name + show.NEXT for name in NAMES if show.reworked(name))

    def test_the_crescent_keeps_its_shadow_off_even_through_haze_and_dither(self):
        import ctypes as C
        from orchestratorgb.screensaver import gl as G
        from orchestratorgb.themes.firefly import screensaver_next as sky
        rig = self.rig('firefly_next', size=(1280, 540), step_hz=12.)
        output = rig.ctx.target(rig.w, rig.h, 'rgb10a2')
        for t in (2., 130.):                 # clear, then the first bank of haze
            rig.advance_to(t)
            x, y = sky.moon_place(rig.renderer.t)
            dx, dy = (d * sky.MOON_RADIUS for d in sky.SUN_DIR)

            def patch(distance):
                px = round(rig.w / 2 + (x + distance * dx) * rig.h)
                py = round(rig.h / 2 - (y + distance * dy) * rig.h)
                return px - 3, py - 3, 7, 7

            rect = patch(-.5)
            self.assertEqual(rig.picture('sdr', rect).getextrema(), ((0, 0),) * 3)
            self.assertGreater(max(hi for _, hi in rig.picture('sdr', patch(.85)).getextrema()), 150)
            rig.renderer.encode(output, 'hdr')
            raw = (C.c_float * (7 * 7 * 4))()
            G.gl.glBindFramebuffer(G.FRAMEBUFFER, output.fbo)
            G.gl.glReadPixels(rect[0], rig.h - rect[1] - 7, 7, 7, G.RGBA, G.FLOAT, raw)
            self.assertEqual(rig.ctx.errors(), [])
            self.assertEqual(min(raw[3::4]), 1.)
            self.assertEqual(max(max(raw[c::4]) for c in range(3)), 0.)

    def test_every_scene_is_a_theme_of_the_decks_and_draws(self):
        from orchestratorgb.screensaver.engine import NAMES
        self.assertLessEqual(set(NAMES), set(theme_menu.NAMES))         # each is a theme the deck can choose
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


class ToolTests(unittest.TestCase):
    """The off-screen tools: which card they draw on."""

    def test_the_tools_draw_on_the_monitors_card_and_not_at_all_while_the_screen_saver_shows(self):
        """The tools draw on the monitor's card and never move to another by themselves (another
        card may be busy with other work), and draw nothing while the screen saver shows."""
        from orchestratorgb.screensaver import tools
        with patch.object(control, 'running', return_value=False):
            self.assertEqual(tools.card_for(), 'screen')               # the monitor's card, never another
        with patch.object(control, 'running', return_value=True):
            with self.assertRaises(tools.Showing):                     # no card: its picture must not stutter
                tools.card_for()
            self.assertEqual(tools.card_for('0000:0f:00.0'), '0000:0f:00.0')   # a card named outright is taken


class MadeUpCard:
    """The tools with no card and no screen saver: one made-up clock, which drawing moves on (every
    frame and picture drawn takes `cost` of it, and is written down with the moment it was drawn)
    and a wait moves on, and a screen saver that shows from `comes` to `ends` on it."""

    def __init__(self, test, comes, ends=math.inf, cost=0.01, turn=0.0):
        from orchestratorgb.screensaver import tools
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


class HoldTests(unittest.TestCase):
    """show --hold: the picture takes the desktop's shortcuts, so no key leads out of it or reaches a
    window under it. The real thing needs a desktop:
    `python3 tools/hold_trial.py` tries it on a hidden one."""

    def window(self, hold='waiting'):
        from orchestratorgb.screensaver import window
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
        from orchestratorgb.screensaver.protocols import INTERFACES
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
        from orchestratorgb.screensaver import window
        self.assertEqual(set(show.HOLD_SAYS), {window.HELD, 'released'})
        self.assertEqual(set(show.HOLD_WHY), {'absent', 'waiting', 'asked'})
        self.assertEqual(set(show.POINTER_SAYS), {True, False})

    def test_the_desktop_knows_the_window_by_the_name_its_answer_is_kept_under(self):
        """The desktop remembers the owner's Allow only for a window it knows as an app: a desktop entry
        named after the window's own app id. Without it the question comes back at every showing."""
        from orchestratorgb.screensaver import window
        app_id = inspect.signature(window.Window.__init__).parameters['app_id'].default
        entry = os.path.join(control.REPO, 'deploy', app_id + '.desktop')
        with open(entry) as text:
            lines = text.read().splitlines()
        self.assertIn('[Desktop Entry]', lines)
        self.assertIn('NoDisplay=true', lines)                          # nothing starts it from the desktop's own lists
        self.assertEqual(app_id, control.UNIT)


if __name__ == '__main__':
    unittest.main()
