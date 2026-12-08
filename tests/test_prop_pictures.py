"""What the deck's keys show, and the stills the 3D page is given of them, tried on many
made-up inputs (tests/props.py).

The deck takes a key's picture as a JPEG of 160 by 160 (deck.py: KEY_PX, Deck.key_jpeg),
made from an RGB picture (Deck.jpeg): every key picture here is held to that size and
mode, for any time and any value its maker takes, and building it never raises. What a
module says of its pictures is held too: a loop is a pure function of its time
(key_icons), a picture holds no state and is the caller's own (warp_keys, pad_keys), the
Time Warp page's state keeps to its own rules (warp_page), and the page's stills are
whole and named by their content (deck_view). Nothing here opens the deck, a cache folder
or the state folder: the players draw from a bank made by hand (IconBank(start=False)
keeps nothing on disk). Each property's number of tries is set low where a try draws
pictures, so the file stays near five seconds; PROPS_RUNS asks for more.
"""
import base64
import io
import json
import math
import unittest
import zlib

from PIL import Image, ImageDraw

from ledlab import deck_icons, deck_view, key_icons, pad_keys, warp_keys, warp_menu, warp_page
from ledlab.deck import KEY_PX, KEYS
from ledlab.stretch import nearest
from tests.props import (Gen, booleans, colours, floats, forall, ints, just, lists, one_of, sampled, text,
                         times, tuples)
from tests.test_stretch import MODES, noise, reference

KEY = (KEY_PX, KEY_PX)
SCENES = ('ember', 'beads', 'firefly', 'theme', 'lavalamp', 'a-theme-from-next-year', '')


def opened(jpeg):
    """A JPEG as the deck would show it: (size, mode)."""
    with Image.open(io.BytesIO(jpeg)) as img:
        img.load()
        return img.size, img.mode


def scribbled(img):
    """Draw over a picture, as a caller that owns it may (the deck scales and squeezes them)."""
    ImageDraw.Draw(img).rectangle((0, 0, img.width // 2, img.height // 2), fill=(255, 0, 255))


# -- the loops on the keys (key_icons) ------------------------------------------------------

ICONS = key_icons.THEMES + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,)


class KeyLoopProps(unittest.TestCase):
    """key_icons: each module's render(t) is "a 160x160 RGB image for loop time t in [0,
    LOOP_S): a pure function of t". tests/test_themes.py holds the three theme keys at two
    times each; this holds every loop on the deck at any time in it. Two tries a loop: a
    picture takes 15 to 40 ms and each try draws two."""


def _loop_property(name):
    @forall(floats(0.0, 1.0), runs=2)
    def test(self, part):
        source = key_icons.load(name)
        self.assertIsNotNone(source, name)
        loop, render = source
        t = (part * loop) % loop                    # anywhere in [0, LOOP_S)
        first = render(t)
        self.assertEqual((first.size, first.mode), (KEY, 'RGB'), (name, t))
        self.assertEqual(render(t).tobytes(), first.tobytes(), (name, t))
    test.__name__ = f'test_the_{name}_loop_is_a_key_picture_of_its_time_alone'
    return test


for _name in ICONS:
    _test = _loop_property(_name)
    setattr(KeyLoopProps, _test.__name__, _test)


# -- the players: theme keys, shortcuts, toggles (deck_icons) --------------------------------

def bank():
    """An IconBank made by hand, as tests/test_themes.py makes one: a few frames for every
    loop, ready; it draws nothing and keeps nothing on disk."""
    made = deck_icons.IconBank(start=False)
    for n, name in enumerate(ICONS):
        made.frames[name] = [zlib.compress(Image.new('RGB', KEY, (40 * n % 256, 9 * i, 200)).tobytes())
                             for i in range(1 + n % 5)]
    made.ready.set()
    return made


def passes():
    """The deck's passes: (s since the last, the lights' scene, the engine's time, the keys'
    brightness, keys pressed this pass, the screen saver on)."""
    return lists(tuples(floats(0.0, 1.0), sampled(SCENES), times(), floats(0.0, 1.0),
                        lists(ints(0, KEYS - 1), max_size=2), booleans()), min_size=1, max_size=12)


class PlayerProps(unittest.TestCase):
    """deck_icons' players over any run of passes: every picture they hand out is a key's
    JPEG; a theme key "sleeps while another theme is chosen" (its steady picture asleep,
    the chosen one's awake), on the deck as on the page: each standing picture sent is the
    look its key stands for (standing_looks); a key whose picture stands is said once, not
    every pass. Twelve tries: a pass makes up to a few JPEGs of the bank's small frames."""

    def standing_looks(self, player, out, made):
        """Each standing picture a theme-key player hands out (its `shown` tag set) is the frame
        its tag names, asleep (dimmed and greyed: deck_icons._asleep) when its `steady` says
        the key sleeps, at the tag's brightness. The bank's frames are flat colours, so the
        middle pixel says it, within a JPEG's rounding."""
        for key, jpeg in out.items():
            tag = player.shown.get(key)
            if tag is None:                         # composed live: a wake-up, a fall asleep, a squeeze
                continue
            name, i, level, _ = tag
            look = made.image(name, i)
            if player.steady[key][2]:
                look = deck_icons._asleep(look)
            want = deck_icons._scaled(look, level / 100).getpixel((KEY_PX // 2, KEY_PX // 2))
            with Image.open(io.BytesIO(jpeg)) as img:
                got = img.convert('RGB').getpixel((KEY_PX // 2, KEY_PX // 2))
            self.assertTrue(all(abs(a - b) <= 3 for a, b in zip(got, want)), (key, tag, got, want))
    THEME_KEYS = {9: 'ember', 10: 'beads', 11: 'firefly'}
    SHORTCUTS = {3: 'claude', 4: 'terminal', 5: 'chatgpt'}

    @forall(passes(), times(), runs=12)
    def test_the_keys_hand_out_key_pictures_and_only_the_chosen_theme_is_awake(self, run, now):
        made = bank()
        themes = deck_icons.ThemeKeys(made, self.THEME_KEYS)
        shortcuts = deck_icons.ShortcutKeys(made, self.SHORTCUTS)
        toggle = deck_icons.ToggleKey(made, 7)
        pressed = {}
        for gap, scene, t, k, keys, on in run:
            now += gap
            pressed.update({key: now for key in keys})
            screen = 'screen_' + scene if 'screen_' + scene in ICONS else 'screen_beads'
            pictures = [themes.pictures(scene, t, k, now, pressed), shortcuts.pictures(t, k, now, pressed),
                        toggle.pictures(screen, on, t, k, now, pressed)]
            for out in pictures:
                for key, jpeg in out.items():
                    self.assertEqual(opened(jpeg), (KEY, 'RGB'), key)
            self.standing_looks(themes, pictures[0], made)
            self.standing_looks(toggle.players[screen], pictures[2], made)
            for key, name in self.THEME_KEYS.items():
                self.assertEqual(themes.steady[key], ('icon', name, name != scene), (key, scene))
            again = themes.pictures(scene, t, k, now, pressed)
            for key, name in self.THEME_KEYS.items():
                if name == scene and now - themes.changed_at >= deck_icons.IGNITE_S \
                        and now - pressed.get(key, -10.0) >= deck_icons.PRESS_S:
                    self.assertNotIn(key, again, 'a standing picture is sent once')


# -- the number pad's pictures (pad_keys) ---------------------------------------------------

class PadKeyProps(unittest.TestCase):
    """pad_keys.picture(scene, label): "label's picture in the scene's family: a new 160 x
    160 RGB image", for any scene ("A scene with no family of its own gets DEFAULT's") and a
    label the pad has; one it does not have is a KeyError. Ten tries: a picture first drawn
    takes about 45 ms (each is kept after)."""

    @forall(one_of(sampled(SCENES), text(max_size=12)), sampled(pad_keys.LABELS), runs=10)
    def test_every_label_is_a_new_key_picture_in_any_scene(self, scene, label):
        first = pad_keys.picture(scene, label)
        self.assertEqual((first.size, first.mode), (KEY, 'RGB'))
        kept = first.tobytes()
        scribbled(first)                            # the caller's own: drawing on it changes nothing kept
        self.assertEqual(pad_keys.picture(scene, label).tobytes(), kept)

    @forall(text(max_size=6).filter(lambda label: label not in pad_keys.LABELS), runs=20)
    def test_a_label_the_pad_has_not_is_refused(self, label):
        with self.assertRaises(KeyError):
            pad_keys.picture('ember', label)


# -- the Time Warp keys (warp_keys) ----------------------------------------------------------

def warp_calls():
    """One call of warp_keys' five: (its name, its arguments)."""
    light = one_of(just(None), colours(), sampled(SCENES), text(max_size=8))
    frozen = floats(-2.0, 3.0, nan=True, inf=True)
    return one_of(tuples(just('door'), tuples(light, frozen)),
                  tuples(just('swatch'), tuples(colours(), booleans())),
                  tuples(just('off'), tuples(booleans())),
                  tuples(just('back'), just(())),
                  tuples(just('theme'), tuples(one_of(sampled(SCENES), text(max_size=8)), booleans())))


class WarpKeyProps(unittest.TestCase):
    """warp_keys: "Every function returns a 160x160 RGB picture at full brightness and holds
    no state: the same arguments give the same picture, and each call hands out a picture of
    the caller's own, so the caller may keep it or draw on it"; door()'s frozen is "any
    number". Forty tries: after the blades are made once (about 0.3 s) a picture takes a
    millisecond or two."""

    @forall(warp_calls(), runs=40)
    def test_every_key_is_a_new_key_picture_of_its_arguments_alone(self, call):
        name, args = call
        draw = getattr(warp_keys, name)
        first = draw(*args)
        self.assertEqual((first.size, first.mode), (KEY, 'RGB'), call)
        kept = first.tobytes()
        scribbled(first)
        self.assertEqual(draw(*args).tobytes(), kept, call)


# -- the Time Warp page's state (warp_page.Warp) ---------------------------------------------

def warp_events():
    """What the deck's input thread does to the page's state: presses of any key, turns of
    the left dial by any clicks, its press, the page opened; each some time after the last."""
    return lists(one_of(tuples(just('press'), ints(0, KEYS - 1), floats(0.0, 2.0)),
                        tuples(just('turn'), ints(-60, 60), floats(0.0, 0.5)),
                        tuples(just('stood'), just(0), floats(0.0, 0.5)),
                        tuples(just('opened'), just(0), floats(0.0, 0.5))), min_size=1, max_size=25)


def run_warp(events, now):
    """Each Warp the events make, with the time it was made at: [(now, Warp)]."""
    warp, out = warp_page.Warp(), []
    for what, value, gap in events:
        now += gap
        if what == 'press':
            warp = warp.press(value, now)
        elif what == 'turn':
            warp = warp.turned(value)
        elif what == 'stood':
            warp = warp.stood()
        else:
            warp = warp.opened()
        out.append((now, warp))
    return out


class WarpStateProps(unittest.TestCase):
    """warp_page.Warp, over any run of presses and turns. Its rules, from warp_page.py: seven
    places of the left dial, "STEP_CLICKS clicks make a place; those left over wait for the
    next", "A turn past either end is lost"; Back "leaves the page and nothing else"; "on or
    off: the door's blades go from where they are" (0 a spinning blur, 1 standing still); and
    the brightness is full while Time Warp is on and comes back with the fans "so no light
    steps by itself". Two hundred tries: a Warp is a small value and nothing is drawn."""

    @forall(warp_events(), times(), runs=200)
    def test_the_dials_place_stays_one_of_the_seven_and_counts_every_click(self, events, now):
        warp = warp_page.Warp()
        for what, value, gap in events:
            before = warp
            if what == 'turn':
                warp = warp.turned(value)
                step, most = warp_page.STEP_CLICKS, warp_page.MOST
                sent = before.clicks + value                # the clicks short of a place, and the new ones
                # every click counts but those past an end
                self.assertEqual(warp.turn * step + warp.clicks,
                                 max(-most * step, min(most * step, before.turn * step + sent)), (before, value))
                # those short of a place wait, the way they were turned: none makes a place before its time
                self.assertTrue(warp.clicks == 0 or warp.clicks * sent > 0, (before, value, warp))
                if abs(warp.turn) == most:                  # from an end, one place's clicks back step one place
                    way = 1 if warp.turn > 0 else -1
                    self.assertEqual(warp.turned(-way * step).turn, warp.turn - way, warp)
            elif what == 'stood':
                warp = warp.stood()
                self.assertEqual((warp.turn, warp.clicks), (0, 0))
            self.assertTrue(-warp_page.MOST <= warp.turn <= warp_page.MOST, warp)
            self.assertLess(abs(warp.clicks), warp_page.STEP_CLICKS, warp)
            self.assertIn(warp.setting, warp_page.TURNS)

    @forall(warp_events(), times(), runs=200)
    def test_back_leaves_the_page_and_nothing_else(self, events, now):
        for at, warp in run_warp(events, now):
            left = warp.press(warp_menu.BACK, at)
            self.assertFalse(left.page)
            self.assertEqual(left._replace(page=warp.page, pressed=warp.pressed), warp)
            self.assertEqual(left.pressed[warp_menu.BACK], at)

    @forall(warp_events(), times(), ints(0, KEYS - 1), floats(0.0, 3.0), runs=200)
    def test_the_doors_blades_go_on_from_where_they_are(self, events, now, key, later):
        for at, warp in run_warp(events, now):
            for when in (at, at + later):
                self.assertTrue(0.0 <= warp.frozen(when) <= 1.0, (warp, when))
                self.assertEqual(warp.press(key, when).frozen(when), warp.frozen(when), (warp, key, when))

    @forall(warp_events(), times(), floats(0.0, 1.0), lists(floats(0.0, 0.2), min_size=1, max_size=30), runs=200)
    def test_the_brightness_never_steps_by_itself(self, events, now, k, gaps):
        """While Time Warp is on every light is at full; once it goes off the brightness eases
        back to the dial's k: smoothstep rises at most 1.5 times as fast as its argument, which
        runs over fanhold.FADE_OUT_S, so between two moments it moves at most 1.5 * dt /
        FADE_OUT_S of the way from full to k (dt the clock's own step, not the gap drawn: near
        a large show time the two differ by the clock's rounding). And a press or a turn that
        leaves Time Warp off, Off above all, moves no light at the moment it comes: the fade
        back starts from full. (A press that puts Time Warp on goes to full at once.)"""
        made, before = run_warp(events, now), warp_page.Warp()
        for at, after in made:
            if after.choice is None:
                self.assertEqual(after.brightness(k, at), before.brightness(k, at), (before, after, at))
            before = after
        at, warp = made[-1]
        when = at
        last = warp.brightness(k, when)
        for gap in gaps:
            previous, when = when, when + gap
            got = warp.brightness(k, when)
            self.assertTrue(0.0 <= got <= 1.0, got)
            if warp.choice is not None:
                self.assertEqual(got, 1.0)
            most = 1.5 * (when - previous) / warp_page.fanhold.FADE_OUT_S * abs(1.0 - k) + 1e-12
            self.assertLessEqual(abs(got - last), most, (warp, when))
            last = got


class WarpKeysProps(unittest.TestCase):
    """warp_page's players: the door and the page's twelve keys are key pictures for any state,
    scene and brightness; and on the page "Exactly one of Off, the theme key and the colours is
    chosen: what the fans were last told". Twelve tries: a try makes up to thirteen JPEGs."""

    @forall(warp_events(), times(), sampled(SCENES), floats(0.0, 1.0), runs=12)
    def test_the_page_and_its_door_are_key_pictures_with_one_choice_shown(self, events, now, scene, k):
        door, page = warp_page.DoorKey(), warp_page.PageKeys()
        at, warp = run_warp(events, now)[-1]
        for key, jpeg in {**page.pictures(warp, scene, k, at), **door.pictures(warp, scene, k, at, {})}.items():
            self.assertEqual(opened(jpeg), (KEY, 'RGB'), key)
        chosen = [tag for key, tag in page.steady.items() if key != warp_menu.BACK and tag[-1] is True]
        self.assertEqual(len(chosen), 1, (warp.choice, page.steady))


# -- the 3D page's stills of the deck (deck_view) --------------------------------------------

class Player:
    """A player as deck_view sees one: its still() of an identity, a picture of any size."""

    def __init__(self, sizes):
        self.sizes = sizes

    def still(self, identity):
        w, h = self.sizes[identity[1] % len(self.sizes)]
        return Image.new('RGB', (w, h), (identity[1] % 256, 80, 160))


def notes():
    """engine.Deck.send's passes as deck_view.note takes them: (s since the last pass, the
    twelve identities, the keys' brightness, the page, the dials)."""
    identity = one_of(just(None), tuples(just('icon'), ints(0, 6)))
    # the left dial as engine.Deck says it: the brightness in percent, or the blades' place
    left = one_of(tuples(just('brightness'), ints(0, 100)), tuples(just('blades'), ints(-warp_page.MOST, warp_page.MOST)))
    dials = one_of(just(None), tuples(left, tuples(just('fans'), ints(0, 100))))
    return lists(tuples(floats(0.0, 0.8), lists(identity, min_size=KEYS, max_size=KEYS), floats(0.0, 1.0),
                        sampled(('main', 'time-warp', 'number-pad')), dials), min_size=1, max_size=12)


class DeckViewProps(unittest.TestCase):
    """deck_view.DeckView over any run of passes: its answer is always twelve keys, each none or
    a still of STILL_PX (a key halved); "the same pictures give the same revision, so a reader
    holding one never needs to fetch it again": across every answer of a run, one revision is
    one body and one body one revision; "A look must stand STAND_S before it is published"; and
    the screen's still is SCREEN_W by SCREEN_H whatever the deck's screen picture is. Each run
    ends with its last look standing, then the same look with other pictures only, so a change
    of pictures alone is always published. Twenty-five tries."""

    @forall(notes(), times(), lists(tuples(ints(1, 400), ints(1, 400)), min_size=1, max_size=3), runs=25)
    def test_the_page_is_given_whole_stills_of_a_look_that_stood(self, passes, now, sizes):
        view, owners = deck_view.DeckView(), [Player(sizes)] * KEYS
        view.opened()
        state = {'since': now, 'shown': None, 'answer': view.answer(), 'bodies': {}}
        self.seen(state, state['answer'])
        for gap, identities, level, page, dials in passes:
            now += gap
            self.note(view, owners, state, now, tuple(identities), level, page, dials)
        _, identities, level, page, dials = passes[-1]
        other = tuple(None if one is None else ('icon', (one[1] + 1) % 7) for one in identities)
        if other == tuple(identities):              # no key with a picture: give one a picture
            other = (('icon', 0),) + tuple(identities[1:])
        for look in (tuple(identities), other):     # it stands, then only its pictures change
            for _ in range(6):
                now += deck_view.STAND_S
                self.note(view, owners, state, now, look, level, page, dials)

    def note(self, view, owners, state, now, identities, level, page, dials):
        look = (identities, level, page, dials)
        if look != state['shown']:
            state['since'], state['shown'] = now, look
        view.note(now, identities, owners, level, page, None, dials)
        got = view.answer()
        if got['revision'] != state['answer']['revision']:     # published only once the look stood
            self.assertGreaterEqual(now - state['since'], deck_view.STAND_S)
        state['answer'] = got
        self.seen(state, got)
        self.assertEqual(len(got['keys']), KEYS)
        for still in got['keys']:
            if still is not None:
                self.assertEqual(opened(base64.b64decode(still)), ((deck_view.STILL_PX,) * 2, 'RGB'))

    def seen(self, state, got):
        """One revision is one body, and one body one revision, over every answer of the run."""
        body = json.dumps({key: value for key, value in got.items() if key != 'revision'}, sort_keys=True)
        bodies = state['bodies']
        self.assertEqual(bodies.setdefault(got['revision'], body), body, 'one revision, two bodies')
        self.assertEqual(len(set(bodies.values())), len(bodies), 'one body, two revisions')

    @forall(tuples(ints(1, 1500), ints(1, 800)), times(), lists(floats(0.0, 2.0), min_size=1, max_size=6), runs=25)
    def test_the_screens_still_is_its_size_whatever_the_screen_is(self, size, now, gaps):
        view = deck_view.DeckView()
        view.opened()
        self.assertIs(view.screen(now), deck_view.NO_SCREEN)
        view.lcd = Image.new('RGB', size, (10, 200, 90))
        for gap in gaps:
            now += gap
            got = view.screen(now)
            self.assertEqual((got['width'], got['height']), (deck_view.SCREEN_W, deck_view.SCREEN_H))
            self.assertEqual(opened(base64.b64decode(got['jpeg'])), ((deck_view.SCREEN_W, deck_view.SCREEN_H), 'RGB'))


# -- the deck pictures' nearest stretch (stretch.py) -------------------------------------------

# the key-sized shapes the app stretches (tests/test_stretch.py has the screen-wide ones, whose
# plain stepping takes a third of a second each)
STRETCHED = (((1, 64), (160, 160)), ((64, 64), (160, 160)), ((7, 5), (21, 35)))


def stretch_sizes():
    side = ints(1, 64)
    return one_of(tuples(tuples(side, side), tuples(side, side)), sampled(STRETCHED))


class StretchProps(unittest.TestCase):
    """stretch.nearest gives "exactly what img.resize(size, Image.NEAREST) gave": its module
    says 3,006 random sizes in eight modes matched once, by hand, and tests/test_stretch.py
    holds nine shapes against the plain stepping (reference). This holds random sizes and
    modes against the same plain stepping. Forty tries: the plain stepping is a Python loop
    over every pixel, so the sizes stay under 64 a side, with the app's key-sized shapes now
    and then."""

    @forall(stretch_sizes(), sampled(MODES), ints(0, 2**31), runs=40)
    def test_nearest_is_the_plain_stepping_at_any_size(self, shape, mode, seed):
        src, dst = shape
        img = noise(mode, src, seed)
        got, want = nearest(img, dst), reference(img, dst)
        self.assertEqual((got.mode, got.size), (mode, dst))
        self.assertEqual(got.tobytes(), want.tobytes(), (src, dst, mode))


if __name__ == '__main__':
    unittest.main()
