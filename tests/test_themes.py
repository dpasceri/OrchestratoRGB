"""The themes as any PC meets them: a theme carries its own palette and memory colours
(how a new theme plugs in); engine.run(), on a made-up clock with every device away and
timewarp.Link faked, still runs every hook each frame; and each theme key's picture is a
key-sized RGB picture, the same every time. The other names here are helpers a PC's own tests
import."""
import math
import random
import unittest
from unittest.mock import Mock, patch

from orchestratorgb.themes import anims
from orchestratorgb.devices import ram
from orchestratorgb.engine.engine import Frame
from orchestratorgb.map.linkmap import STRAND_LEN, palette
from orchestratorgb.engine.state import State

DT = 1 / 36
TWO_PI = 2 * math.pi


class NewThemeTests(unittest.TestCase):
    def render(self, name, seconds):
        random.seed(1)
        scene, frame = anims.SCENES[name](), Frame()
        for k in range(int(seconds / DT)):
            frame.clear()
            scene.render(frame, k * DT, DT)
            yield scene, frame

    def test_new_themes_carry_their_own_palette_and_ram_colors(self):
        self.assertIs(anims.scene_palette('beads'), palette)
        self.assertIs(anims.scene_palette('ember'), anims.EMBER_PALETTE)
        self.assertEqual(ram.standing_pair('beads'), ram.standing_pair())
        self.assertEqual(ram.standing_pair('firefly'), anims.Firefly.RAM)


RANDOM = random.Random


class Flat:
    """A scene that paints every light one colour, for watching a switch arrive."""

    def __init__(self, color):
        self.color = color

    def render(self, frame, t, dt):
        frame.buf[:] = [self.color] * STRAND_LEN

    def render_kb(self, frame, t, dt):
        frame.kb[:] = [self.color] * len(frame.kb)

    def render_mouse(self, frame, t, dt):
        frame.mouse[:] = [self.color] * len(frame.mouse)

    def render_stand(self, frame, t, dt):
        frame.stand[:] = [self.color] * len(frame.stand)

    def render_pad(self, frame, t, dt):
        frame.pad[:] = [self.color] * len(frame.pad)

    def render_towers(self, frame, t, dt):
        frame.towers[:] = [self.color] * len(frame.towers)

    def render_rings(self, frame, t, dt, dials):
        frame.rings[:] = [self.color] * len(frame.rings)

    def render_deck(self, frame, t, dt):
        for k in anims.DECK_KEYS:
            frame.deck_keys[k] = self.color


class Noted:
    """A scene that notes what it drew alone each frame, wherever the engine had
    it draw (its own lights or a switch's frame): drawn[n, light], 'fans' for
    render() and the free keys for 'deck'."""

    def __init__(self, scene, drawn, n):
        from orchestratorgb.engine.engine import desk_hooks
        self.scene, self.drawn, self.n, self.hooks = scene, drawn, n, desk_hooks(scene)

    def render(self, frame, t, dt):
        self.scene.render(frame, t, dt)
        self.drawn[self.n, 'fans'] = frame.buf[:]

    def _note(self, name, frame, t, dt, *args):
        self.hooks[name](frame, t, dt, *args)
        if name == 'deck':
            self.drawn[self.n, name] = [frame.deck_keys[k] for k in anims.DECK_KEYS]
        else:
            self.drawn[self.n, name] = getattr(frame, name)[:]

    def render_kb(self, frame, t, dt):
        self._note('kb', frame, t, dt)

    def render_mouse(self, frame, t, dt):
        self._note('mouse', frame, t, dt)

    def render_stand(self, frame, t, dt):
        self._note('stand', frame, t, dt)

    def render_pad(self, frame, t, dt):
        self._note('pad', frame, t, dt)

    def render_towers(self, frame, t, dt):
        self._note('towers', frame, t, dt)

    def render_rings(self, frame, t, dt, dials):
        self._note('rings', frame, t, dt, dials)

    def render_deck(self, frame, t, dt):
        self._note('deck', frame, t, dt)


class RunTests(unittest.TestCase):
    """engine.run() itself, on a virtual clock with every device faked. A Flat
    red theme from the start, Flat blue pressed PRESS s in."""
    PRESS = 0.3
    RED, BLUE = (200, 0, 0), (0, 0, 200)

    def run_engine(self, present=True, lighting=None, script=None):
        """Returns (sent, notes, steps, t0): sent[device] = [(s, its lights)],
        notes[frame] = [(scene, hook, the knobs it saw)] and (None, 'report',
        None) on a frame that reported to telemetry, steps[frame] = the knobs
        each step of ctl.dials returned, t0 = s the blue scene began. lighting:
        the devices' own settings (State.lighting) from the start. script:
        [(s, the scene chosen then)] in place of the one press of blue; the run
        ends a switch and a quarter of a second after the last. self.made is
        then the colour of each scene the engine made, in order, and self.told
        that of each scene told it was chosen again (chosen_again)."""
        import contextlib
        import io
        import types
        from orchestratorgb.devices.deck import controls
        from orchestratorgb.engine import engine
        clock, frame_no, began = [1000.0], [0], []
        sent, notes, steps = {}, {}, {}
        todo = list(script or [(self.PRESS, 'test-blue')])
        made, told = self.made, self.told = [], []
        end = todo[-1][0] + engine.SWITCH_S + 0.25
        heads = {'fans': (b'', 3), 'mouse': (b'', 3),
                 'mousepad': (b'', 3), 'headset-stand': (b'', 3), 'keyboard': (b'', 3)}

        def lights(device, payload):
            if device == 'deck':            # the keys that show the scene's own colours: its six but for the theme
                return [payload[0][k]       # key, whose own colour goes over the scene's, and the empty keys
                        for k in (*anims.DECK_KEYS, *controls.EMPTY_KEYS) if k != controls.THEMES_KEY]
            if device == 'deck-rings':
                return list(payload)
            head, stride = heads[device]
            body = payload[len(head):]
            return [tuple(body[i:i + 3]) for i in range(0, len(body), stride)]

        class Device:
            def __init__(self, name, opener=None):
                self.name, self.opening, self.reason = name, None, None
                self.client, self.connections = object(), 1

            def poll(self, now, wanted=True):
                return present

            def submit(self, payload):
                if self.name in heads or self.name == 'deck':
                    sent.setdefault(self.name, []).append((clock[0] - 1000.0, lights(self.name, payload)))
            send = submit

            def submit_lcd(self, payload):
                pass

            def submit_rings(self, payload):
                sent.setdefault('deck-rings', []).append((clock[0] - 1000.0, lights('deck-rings', payload)))

            def healthy(self):
                return present

            def close(self, restore):
                pass

        class Stop:
            def is_set(self):
                return clock[0] - 1000.0 >= end

            def wait(self, delay):
                clock[0] += delay
                return False

        def watched(color):
            class Watched(Flat):
                def __init__(self):
                    super().__init__(color)
                    made.append(color)
                    if color == self_.BLUE:
                        began.append(clock[0] - 1000.0)

                def chosen_again(self):
                    told.append(color)

                def note(self, hook, dials):
                    notes.setdefault(frame_no[0], []).append((self.color, hook, dials))

                def render(self, frame, t, dt):
                    super().render(frame, t, dt)
                    self.note('render', frame.dials)

                def render_rings(self, frame, t, dt, dials):
                    super().render_rings(frame, t, dt, dials)
                    self.note('rings', dials)
            for hook in ('kb', 'mouse', 'stand', 'pad', 'deck'):
                def draw(self, frame, t, dt, hook=hook):
                    getattr(Flat, 'render_' + hook)(self, frame, t, dt)
                    self.note(hook, None)
                setattr(Watched, 'render_' + hook, draw)
            return Watched
        self_ = self
        real_step = controls.Dials.step

        def step(dials, dt, levels):
            knobs = real_step(dials, dt, levels)
            steps.setdefault(frame_no[0], []).append(knobs)
            return knobs

        def published(n, now, payloads):
            frame_no[0] += 1
            while todo and now - 1000.0 >= todo[0][0]:
                state.controls({'scene': todo.pop(0)[1]})
        state = State(None)
        if lighting:
            state.lighting(lighting)
        telemetry = Mock()
        telemetry.publish_frame.side_effect = published
        # the report comes after the frame is published: it belongs to the frame before
        telemetry.engine.side_effect = lambda *_: notes.setdefault(frame_no[0] - 1, []).append((None, 'report', None))
        fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=lambda: clock[0],
                                          time=lambda: clock[0], sleep=lambda s: None)
        scenes = {'test-red': watched(self.RED), 'test-blue': watched(self.BLUE)}
        # timewarp.Link faked: with a hub there, a real one posts to the live
        # hub service's Time Warp door and takes every fan out of Time Warp
        with patch.dict(anims.SCENES, scenes), patch.object(engine, 'time', fake_time), \
                patch.object(engine, 'Peripheral', Device), \
                patch.object(engine, 'Hub', lambda: Device('fans')), \
                patch.object(engine.deck_icons, 'IconBank', lambda: None), \
                patch.object(engine.timewarp, 'Link'), \
                patch.object(controls.Dials, 'step', step), \
                contextlib.redirect_stdout(io.StringIO()):
            state.controls({'scene': 'test-red'})
            engine.run(state, telemetry, Stop(), fps=95)
        return sent, notes, steps, began[0]

    def test_a_theme_chosen_again_while_it_still_fades_out_comes_back_as_the_scene_it_was(self):
        """Red from the start, blue 0.3 s in, red again 0.3 s later, while it still fades out under
        the switch to blue: no second red is made, the red one is told it was chosen again, and
        no scene draws its fans twice in a frame. Blue once more when every fade is long over:
        that one is made new, and is told nothing."""
        from orchestratorgb.engine.engine import SWITCH_S
        _, notes, _, _ = self.run_engine(script=[(0.3, 'test-blue'), (0.6, 'test-red'), (0.9 + SWITCH_S, 'test-blue')])
        self.assertEqual(self.made, [self.RED, self.BLUE, self.BLUE])
        self.assertEqual(self.told, [self.RED])
        for f, seen in notes.items():
            drew = [color for color, hook, _ in seen if hook == 'render']
            self.assertEqual(len(drew), len(set(drew)), f)

    def test_with_every_device_away_every_hook_still_runs(self):
        sent, notes, _, t0 = self.run_engine(present=False)
        self.assertEqual(sent, {})
        hooks = {'render', 'mouse', 'stand', 'pad', 'rings', 'deck'}
        for f, seen in notes.items():
            self.assertTrue(hooks <= {hook for _, hook, _ in seen}, f)
        # all but the keyboard's: nothing reads it but the report every 0.25 s,
        # so it is drawn for that alone, and so is the old scene's under a switch
        reports = {f for f, seen in notes.items() if (None, 'report', None) in seen}
        drawn = {f for f, seen in notes.items() if any(hook == 'kb' for _, hook, _ in seen)}
        self.assertEqual(drawn, reports)
        self.assertLess(len(reports), len(notes) / 10)  # 4 a second of 95
        both = [f for f in reports if {c for c, hook, _ in notes[f] if hook == 'kb'} == {self.RED, self.BLUE}]
        self.assertTrue(both)                       # a report fell inside the keyboard's fade


class DeckIconTests(unittest.TestCase):
    PAGE = 1016                 # picture bytes in one USB page (deck.py)

    def loops(self):
        """(name, loop s, render) of each theme key's picture (key_icons.THEMES)."""
        from orchestratorgb.devices.deck import key_icons
        for name in key_icons.THEMES:
            with self.subTest(name=name):
                source = key_icons.load(name)
                self.assertIsNotNone(source, f'{key_icons.module_of(name)} is missing or broken')
                yield name, source[0], source[1]

    def test_a_frame_is_a_key_sized_rgb_picture_and_the_same_every_time(self):
        for name, loop, render in self.loops():
            for t in (0.0, loop / 3):
                a, b = render(t), render(t)
                self.assertEqual((a.size, a.mode), ((160, 160), 'RGB'))
                self.assertEqual(a.tobytes(), b.tobytes())

    def bank(self, extra=()):
        import zlib
        from PIL import Image
        from orchestratorgb.devices.deck import deck_icons, key_icons
        bank = deck_icons.IconBank(start=False)
        bank.frames = {name: [zlib.compress(Image.new('RGB', (160, 160), (200, i, 0)).tobytes())
                              for i in range(40)] for name in key_icons.THEMES + tuple(extra)}
        bank.ready.set()
        return bank


if __name__ == '__main__':
    unittest.main()
