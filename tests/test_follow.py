"""What a slave shows from the master's settings (ledlab/follow.py): the same picture for
the same show time, whatever happened before."""
import unittest

from ledlab import anims, beat, follow, looks, timewarp


def settings(theme='ember', theme_at=100.0, brightness=1.0, warp=False, colour=(0, 0, 0)):
    return {'theme': theme, 'theme_at': theme_at, 'brightness': brightness, 'warp': warp, 'warp_colour': colour,
            'warp_turn': 0, 'version': '1.0.0'}


class PictureTests(unittest.TestCase):
    def test_every_theme_the_master_has_lights_a_row_and_so_does_one_it_does_not(self):
        for theme in [*anims.SCENES, 'a-theme-from-next-year']:
            row = follow.picture(settings(theme), None, 12345.6, 50)
            self.assertEqual(len(row), 150, theme)
            self.assertGreater(max(row), 60, theme)                 # never dark
        self.assertEqual(follow.picture(settings(), None, 1.0, 0), b'')

    def test_the_settings_it_reads_are_the_ones_a_beat_carries(self):
        self.assertEqual(set(settings()), set(beat.SETTINGS))

    def test_the_same_show_time_gives_the_same_picture_and_time_moves_it(self):
        first = follow.picture(settings(), None, 5000.25, 180)
        self.assertEqual(first, follow.picture(settings(), None, 5000.25, 180))
        self.assertNotEqual(first, follow.picture(settings(), None, 5001.25, 180))
        self.assertNotEqual(first, follow.picture(settings('firefly'), None, 5000.25, 180))

    def test_the_themes_keep_their_own_colours(self):
        ember = follow.picture(settings('ember'), None, 777.0, 90)
        firefly = follow.picture(settings('firefly'), None, 777.0, 90)
        red, green, blue = (sum(ember[i::3]) for i in range(3))
        self.assertGreater(red, 3 * blue)                           # ember: coal to gold
        self.assertGreater(red, green)
        red, green, blue = (sum(firefly[i::3]) for i in range(3))
        self.assertGreater(green + blue, 2 * red)                   # firefly: night blue to green

    def test_the_brightness_is_the_masters(self):
        full = follow.picture(settings(), None, 42.0, 60)
        half = follow.picture(settings(brightness=0.5), None, 42.0, 60)
        self.assertEqual(follow.picture(settings(brightness=0.0), None, 42.0, 60), bytes(180))
        for a, b in zip(full, half):
            self.assertLessEqual(abs(b - a / 2), 1)

    def test_time_warp_holds_every_light_in_the_masters_colour_still_and_full(self):
        held = settings(warp=True, colour=(0, 110, 255), brightness=0.2)
        for show in (1.0, 2.5, 9999.0):
            self.assertEqual(follow.picture(held, None, show, 40), bytes((0, 110, 255)) * 40)

    def test_a_change_of_theme_begins_to_show_a_while_after_it_was_chosen_and_then_fades(self):
        old, new = settings('ember', 50.0), settings('firefly', 200.0)
        self.assertEqual(follow.picture(new, old, 199.0, 30), follow.picture(old, None, 199.0, 30))   # a beat that came early
        for show in (200.0, 200.3, 200.0 + follow.ROLL):                                # chosen, and not yet begun: still the old
            self.assertEqual(follow.picture(new, old, show, 30), follow.picture(old, None, show, 30))
        after = 200.0 + follow.ROLL + follow.FADE
        self.assertEqual(follow.picture(new, old, after, 30), follow.picture(new, None, after, 30))
        mid = 200.0 + follow.ROLL + follow.FADE / 2
        half = follow.picture(new, old, mid, 30)
        was, will = follow.picture(old, None, mid, 30), follow.picture(new, None, mid, 30)
        self.assertNotIn(half, (was, will))
        for a, b, c in zip(was, half, will):
            self.assertLessEqual(abs(b - (a + c) / 2), 1)
        self.assertEqual(follow.picture(new, settings('firefly', 10.0), mid, 30), follow.picture(new, None, mid, 30))

    def test_a_follower_turns_with_the_masters_own_fans(self):
        """The master's change of theme rolls out from its deck and reaches its fans after engine.FAN_DELAY,
        each fading for engine.FADE_S. A follower's whole machine begins in the middle of them and fades as
        long, so the two machines change together. And never before a beat can have brought the change: on
        a real pair of PCs the slave heard each change 0.02 to 0.50 s after it was chosen."""
        from ledlab import engine
        delays = sorted(engine.FAN_DELAY.values())
        self.assertEqual(follow.FADE, engine.FADE_S)
        self.assertLess(delays[0], follow.ROLL)
        self.assertLess(follow.ROLL, delays[-1])
        self.assertLess(abs(follow.ROLL - sum(delays) / len(delays)), 0.03)
        self.assertGreaterEqual(follow.ROLL, 0.5)

    def test_a_look_told_when_its_theme_was_chosen_fades_to_the_same_theme_chosen_anew(self):
        """A look of a machine's own may begin with its theme (the fourth value it is told). The same theme
        chosen again, after another was chosen and replaced at once, is that look from its new beginning:
        faded to, not jumped to."""
        told = lambda theme, show, count, chosen: [(chosen, chosen, chosen)] * count
        first, again = settings('ember', 50.0), settings('ember', 200.0)
        self.assertEqual(follow.picture(again, first, 200.0 + follow.ROLL, 4, 1.0, told), bytes([50]) * 12)
        self.assertEqual(follow.picture(again, first, 200.0 + follow.ROLL + follow.FADE / 2, 4, 1.0, told), bytes([125]) * 12)
        self.assertEqual(follow.picture(again, first, 200.0 + follow.ROLL + follow.FADE, 4, 1.0, told), bytes([200]) * 12)


class HeldPictureTests(unittest.TestCase):
    """Time Warp on the theme's picture (the settings' `warp_picture`): the fans a machine
    holds in Time Warp stand on its own picture of that show time, the rest goes on."""

    HELD = ((0, 34), (42, 18))                  # a QX and an LX of a row: 8 lights between them, 20 after

    def held(self, at=500.0, **more):
        return dict(settings('ember', **more), warp_picture=at)

    def test_the_held_fans_stand_on_the_picture_of_that_show_time_and_the_other_lights_go_on(self):
        on, off = self.held(), settings('ember')
        taken = follow.picture(off, None, 500.0, 80)                    # the theme at the moment the master took its picture
        frames = [follow.picture(on, None, show, 80, held=self.HELD) for show in (500.0, 500.4, 503.0, 9000.0)]
        for show, frame in zip((500.0, 500.4, 503.0, 9000.0), frames):
            live = follow.picture(off, None, show, 80)
            self.assertEqual(frame[:102], taken[:102])                  # byte for byte the same, however long it stands
            self.assertEqual(frame[126:180], taken[126:180])
            self.assertEqual(frame[102:126], live[102:126])             # what lies between and after is the theme, moving
            self.assertEqual(frame[180:], live[180:])
        self.assertNotEqual(frames[0][102:126], frames[2][102:126])
        self.assertEqual(frames[0], taken)                              # at the very moment it is taken nothing steps

    def test_the_picture_is_at_full_brightness_whatever_the_dial_says(self):
        full = follow.picture(settings('ember'), None, 500.0, 80)
        dim = follow.picture(self.held(brightness=0.3), None, 600.0, 80, held=self.HELD)
        self.assertEqual(dim[:102], full[:102])
        self.assertEqual(dim[102:126], follow.picture(settings('ember', brightness=0.3), None, 600.0, 80)[102:126])
        eased = follow.picture(self.held(), None, 600.0, 80, brightness=0.5, held=self.HELD)
        self.assertEqual(eased[:102], full[:102])

    def test_it_is_the_themes_own_picture_never_the_mix_of_a_fade(self):
        before = settings('beads', theme_at=0.0)
        now = self.held(at=100.0 + follow.ROLL + 0.3, theme_at=100.0)                           # taken in the middle of a follower's fade
        got = follow.picture(now, before, 101.0, 80, held=self.HELD)
        self.assertEqual(got[:102], follow.picture(settings('ember', theme_at=100.0), None, now['warp_picture'], 80)[:102])

    def test_without_fans_to_hold_and_without_a_picture_nothing_changes(self):
        on, off = self.held(), settings('ember')
        self.assertEqual(follow.picture(on, None, 620.0, 80), follow.picture(off, None, 620.0, 80))      # the card, the board: no fan to hold
        self.assertEqual(follow.picture(dict(off, warp_picture=None), None, 620.0, 80, held=self.HELD), follow.picture(off, None, 620.0, 80))
        self.assertEqual(follow.picture(off, None, 620.0, 80, held=self.HELD), follow.picture(off, None, 620.0, 80))    # settings from older code

    def test_a_held_colour_comes_first(self):
        both = dict(settings('ember', warp=True, colour=(0, 110, 255)), warp_picture=500.0)
        self.assertEqual(follow.picture(both, None, 620.0, 80, held=self.HELD), bytes((0, 110, 255)) * 80)

    def test_made_up_each_fan_is_lit_up_to_five_times_its_picture_as_far_as_its_brightest_light_leaves_room(self):
        self.assertEqual(follow.GAIN, timewarp.GAIN)
        rows = {'dim': [(10.0, 20.0, 5.0)] * 34 + [(1.0, 1.0, 1.0)] * 8 + [(80.0, 40.0, 0.0)] * 17 + [(200.0, 0.0, 0.0)] + [(9.0, 9.0, 9.0)] * 20}
        on = self.held()

        def row_of(theme, show, count, chosen):
            return rows['dim']
        plain = follow.picture(on, None, 620.0, 80, row_of=row_of, held=self.HELD)
        made_up = follow.picture(on, None, 620.0, 80, row_of=row_of, held=self.HELD, made_up=True)
        self.assertEqual(plain, bytes(_byte for colour in rows['dim'] for _byte in map(int, colour)))
        self.assertEqual(made_up[:102], bytes((50, 100, 25)) * 34)      # a dim fan: five times, its hue kept
        self.assertEqual(made_up[126:180], bytes((102, 51, 0)) * 17 + bytes((255, 0, 0)))      # its brightest light takes 255: 1.275 times
        self.assertEqual(made_up[102:126] + made_up[180:], plain[102:126] + plain[180:])        # no other light is made up
        rows['dim'] = [(0.0, 0.0, 0.0)] * 80                            # a fan the picture leaves dark stays dark
        self.assertEqual(follow.picture(dict(on, warp_picture=501.0), None, 620.0, 80, row_of=row_of, held=self.HELD, made_up=True), bytes(240))
        rows['dim'] = [(255.0, 255.0, 255.0)] * 80                      # and one at full is not turned down
        self.assertEqual(follow.picture(dict(on, warp_picture=502.0), None, 620.0, 80, row_of=row_of, held=self.HELD, made_up=True), b'\xff' * 240)

    def test_a_look_is_asked_for_the_pictures_own_show_time_and_told_when_its_theme_was_chosen(self):
        asked = []

        def row_of(theme, show, count, chosen):
            asked.append((theme, show, count, chosen))
            return [(show % 256, 0.0, 0.0)] * count
        got = follow.picture(self.held(at=77.0, theme_at=50.0), None, 90.0, 80, row_of=row_of, held=self.HELD)
        self.assertEqual(sorted(asked), [('ember', 77.0, 80, 50.0), ('ember', 90.0, 80, 50.0)])
        self.assertEqual((got[0], got[102], got[126], got[180]), (77, 90, 77, 90))

    def test_a_following_draws_a_held_picture_once_and_again_only_when_it_is_another(self):
        asked = []

        def row_of(theme, show, count, chosen):
            asked.append(show)
            return [(120.0, 60.0, 30.0)] * count
        slave = follow.Following()
        slave.take(self.held(at=500.0), 500.2)
        frames = {slave.frame(500.2 + n / 100, 80, row_of, self.HELD) for n in range(50)}
        self.assertEqual(len(frames), 1)
        self.assertEqual(asked.count(500.0), 1)                         # the picture was made once, the moving row fifty times
        self.assertEqual(len(asked), 51)
        slave.frame(501.0, 80, row_of, self.HELD, True)                 # the hub took the fans in: the made-up picture, once
        slave.frame(501.1, 80, row_of, self.HELD, True)
        self.assertEqual(asked.count(500.0), 2)
        slave.take(self.held(at=510.0), 510.1)                          # the theme key pressed again: a new picture
        slave.frame(510.2, 80, row_of, self.HELD, True)
        self.assertEqual(asked.count(510.0), 1)
        kept = {}                                                       # one who makes a Following anew for every frame keeps them itself
        for n in range(5):
            follow.Following(slave.held()).frame(511.0 + n, 80, row_of, self.HELD, kept=kept)
        self.assertEqual((asked.count(510.0), len(kept)), (2, 1))
        for at in range(40):                                            # and what is kept never grows without end
            follow.picture(self.held(at=float(at)), None, 600.0, 80, held=self.HELD, kept=kept)
        self.assertLessEqual(len(kept), follow.STILLS)

    def test_two_slaves_hold_the_same_picture_whenever_the_word_reached_them(self):
        early, late = follow.Following(), follow.Following()
        for slave, arrived in ((early, 500.05), (late, 500.4)):
            slave.take(settings('ember'), 400.0)
            slave.take(self.held(at=500.0), arrived)
        self.assertEqual(early.frame(520.0, 80, held=self.HELD), late.frame(520.0, 80, held=self.HELD))


class FollowingTests(unittest.TestCase):
    def test_before_any_beat_there_is_no_picture(self):
        following = follow.Following()
        self.assertIsNone(following.frame(1.0, 10))
        self.assertIsNone(following.settings)

    def test_the_first_settings_come_in_whole_and_a_new_theme_fades(self):
        following = follow.Following()
        following.take(settings('ember', 50.0), 300.0)
        self.assertEqual(following.frame(300.0, 20), follow.picture(settings('ember', 50.0), None, 300.0, 20))
        following.take(settings('firefly', 400.0), 400.1)
        self.assertEqual(following.frame(400.5, 20), follow.picture(settings('firefly', 400.0), settings('ember', 50.0), 400.5, 20))
        following.take(settings('firefly', 400.0), 400.35)          # the same settings again, as every beat brings them
        self.assertEqual(following.frame(400.5, 20), follow.picture(settings('firefly', 400.0), settings('ember', 50.0), 400.5, 20))
        self.assertEqual(following.settings['theme'], 'firefly')

    def test_a_theme_replaced_before_it_began_goes_on_under_the_next_as_on_the_masters_fans(self):
        """A theme key pressed again within ROLL: on the master every fan begins each change at its own delay
        after the press, so the first change still begins, for as long as the second waits, and the second
        fades from that. A slave does the same, by the times the two were chosen at: heard late, even after
        the first would have begun, nothing steps (were the first skipped, a slave that heard the second
        only after the first had begun would jump back to the theme before it)."""
        ember, beads, firefly = settings('ember', 50.0), settings('beads', 400.0), settings('firefly', 400.3)
        early, late = follow.Following(), follow.Following()
        for slave in (early, late):
            slave.take(ember, 300.0)
            slave.take(beads, 400.1)
        shows = [400.0 + n / 100 for n in range(0, 400)]            # a frame every 10 ms
        was = [late.frame(show, 20) for show in shows]              # beads fading in from ember, firefly not heard of
        early.take(firefly, 400.35)
        late.take(firefly, 400.9)                                   # heard late, after beads began (400.58)
        under = dict(beads, before=ember)
        self.assertEqual(early.held()[1], under)
        self.assertEqual(late.held()[1], under)
        seen = [was[n] if show < 400.9 else late.frame(show, 20) for n, show in enumerate(shows)]
        for n, show in enumerate(shows):
            if show >= 400.35:
                self.assertEqual(early.frame(show, 20), follow.picture(firefly, under, show, 20), show)
            if show >= 400.9:
                self.assertEqual(seen[n], early.frame(show, 20), show)  # the late slave shows what the early one does
        self.assertLess(max(abs(a - b) for one, two in zip(seen, seen[1:]) for a, b in zip(one, two)), 8)  # no step
        half = follow.ROLL + follow.FADE / 2
        self.assertEqual([late.showing(show) for show in (400.9, 400.0 + half, 400.3 + half - 0.01, 400.3 + half)],
                         ['ember', 'ember', 'ember', 'firefly'])    # beads, taken back before it began, never cuts in
        again = settings('beads', 400.3 + follow.ROLL)              # chosen once firefly had begun
        late.take(again, 401.0)
        self.assertEqual(late.held()[1], dict(firefly, before=under))

    def test_a_theme_chosen_while_the_one_before_still_fades_in_fades_on_from_what_shows(self):
        """Firefly chosen over ember at 200 s, then beads at 201 s while firefly still faded in, heard at once (a
        property test's find: done wrong, the slave shows firefly in full at once, one light's red from 189 to 69
        in a frame, and fades from there). Firefly fades on under beads, from ember, as on the master's own fans
        (engine.Switch): until beads begins, hearing of it changes nothing, and then beads fades from what each
        light shows. By the times they were chosen at, so a slave that heard it later shows the same."""
        ember, firefly, beads = settings('ember', 50.0), settings('firefly', 200.0), settings('beads', 201.0)
        early, late = follow.Following(), follow.Following()
        for slave in (early, late):
            slave.take(ember, 100.0)
            slave.take(firefly, 200.1)
        shows = [200.0 + n / 100 for n in range(-10, 440)]             # a frame every 10 ms
        was = [early.frame(show, 20) for show in shows]                 # firefly's fade, beads not heard of
        early.take(beads, 201.0)
        late.take(beads, 201.4)
        seen = [was[n] if show < 201.0 else early.frame(show, 20) for n, show in enumerate(shows)]
        for n, show in enumerate(shows):
            if show < beads['theme_at'] + follow.ROLL:
                self.assertEqual(seen[n], was[n], show)                 # beads not begun: nothing changed
            if show >= 201.4:
                self.assertEqual(late.frame(show, 20), seen[n], show)
        self.assertLess(max(abs(a - b) for one, two in zip(seen, seen[1:]) for a, b in zip(one, two)), 8)  # a fade's own steps: 3 in 10 ms

        def mixed(old, new, chosen, show):                              # by hand: `new` fading in over `old`
            p = looks.smoothstep((show - chosen - follow.ROLL) / follow.FADE)
            return [tuple(a + (b - a) * p for a, b in zip(one, two)) for one, two in zip(old, new)]
        for show in (201.6, 202.0, 202.5):
            row = mixed(mixed(follow.plain('ember', show, 20), follow.plain('firefly', show, 20), 200.0, show),
                        follow.plain('beads', show, 20), 201.0, show)
            for got, want in zip(early.frame(show, 20), (part for colour in row for part in colour)):
                self.assertLessEqual(abs(got - want), 1, show)

    def test_however_fast_the_keys_are_pressed_only_the_fades_that_still_show_are_kept(self):
        following, themes = follow.Following(), ('ember', 'firefly', 'beads')
        for n in range(1000):                                       # a key every 0.6 s for ten minutes
            following.take(settings(themes[n % 3], 1000.0 + 0.6 * n), 1000.1 + 0.6 * n)
        kept, under = 0, following.held()[1]
        while under is not None:
            kept, under = kept + 1, under.get('before')
        self.assertEqual(kept, 3)                                   # the one replaced, what it fades in from, and what that does

    def test_the_screen_cuts_on_and_never_back_however_late_each_change_is_heard(self):
        """What must cut (a screen's picture) takes each change as the lights half turn to it, by the show
        times alone: keys about a second apart, each heard 0 to 0.25 s late, cut the same and never back to
        an older picture. Were a change replaced before its half skipped, a slave that had cut to it before
        hearing so would cut back to the theme before it (in 594 of 3,000 random runs)."""
        keys = [('firefly', 1000.0), ('beads', 1001.1), ('ember', 1001.8), ('beads', 1003.0), ('firefly', 1003.3)]
        timelines = []
        for late in (0.0, 0.02, 0.1, 0.2, 0.25):
            following = follow.Following()
            following.take(settings('ember', 50.0), 900.0)
            heard, n, line = sorted((at + late, theme, at) for theme, at in keys), 0, []
            for step in range(-50, 500):                            # a look every 10 ms
                show = 1000.0 + step / 100
                while n < len(heard) and heard[n][0] <= show:
                    following.take(settings(heard[n][1], heard[n][2]), heard[n][0])
                    n += 1
                line.append(following.shown(show))
            chosen = [at for _, at in line]
            self.assertEqual(chosen, sorted(chosen), late)          # never back to an older picture
            timelines.append(line)
        for line in timelines[1:]:
            self.assertEqual(line, timelines[0])                    # however late each was heard
        self.assertEqual([theme for n, (theme, _) in enumerate(timelines[0]) if n == 0 or timelines[0][n - 1][0] != theme],
                         ['ember', 'firefly', 'beads', 'ember', 'firefly'])   # the beads taken back at 1003.3 never cuts in

    def test_a_change_taken_back_before_it_began_never_cuts_in_however_late_or_long_ago(self):
        """Beads, then ember 0.46 s later, then beads 0.42 s after that (each taken back before it
        began), then firefly: the screen never shows the first beads, though by firefly's key the first
        beads' own fade was over and what it faded from was let go."""
        keys = [('beads', 1000.528), ('ember', 1000.986), ('beads', 1001.41), ('firefly', 1002.427)]
        timelines = []
        for late in (0.0, 0.155):
            following = follow.Following()
            following.take(settings('ember', 50.0), 900.0)
            heard, n, line = sorted((at + late, theme, at) for theme, at in keys), 0, []
            for step in range(0, 400):
                show = 1000.0 + step / 100
                while n < len(heard) and heard[n][0] <= show:
                    following.take(settings(heard[n][1], heard[n][2]), heard[n][0])
                    n += 1
                line.append(following.shown(show))
            self.assertNotIn(('beads', 1000.528), line)
            self.assertNotIn(('ember', 1000.986), line)
            timelines.append(line)
        self.assertEqual(timelines[0], timelines[1])

    def test_keys_pressed_faster_than_a_change_begins_keep_only_a_few(self):
        following, themes = follow.Following(), ('ember', 'firefly', 'beads')
        for n in range(1000):                                       # a key every 0.3 s: each taken back by the next
            following.take(settings(themes[n % 3], 1000.0 + 0.3 * n), 1000.1 + 0.3 * n)
        kept, under = 0, following.held()[1]
        while under is not None:
            kept, under = kept + 1, under.get('before')
        self.assertLessEqual(kept, 8)

    def test_what_must_cut_takes_the_new_theme_when_the_lights_are_half_turned(self):
        following = follow.Following()
        self.assertIsNone(following.showing(1.0))
        following.take(settings('ember', 50.0), 300.0)
        self.assertEqual(following.showing(300.0), 'ember')
        following.take(settings('firefly', 400.0), 400.1)
        half = 400.0 + follow.ROLL + follow.FADE / 2
        self.assertEqual([following.showing(show) for show in (400.1, half - 0.01, half, 500.0)], ['ember', 'ember', 'firefly', 'firefly'])

    def test_a_new_brightness_arrives_over_a_quarter_of_a_second_not_in_a_step(self):
        following = follow.Following()
        following.take(settings(brightness=1.0), 10.0)
        following.take(settings(brightness=0.5), 20.0)
        self.assertEqual(following.brightness(20.0), 1.0)
        self.assertAlmostEqual(following.brightness(20.0 + follow.EASE / 2), 0.75)
        self.assertEqual(following.brightness(20.0 + follow.EASE), 0.5)
        following.take(settings(brightness=0.0), 20.0 + follow.EASE / 2)    # turned on while it was on its way
        self.assertAlmostEqual(following.brightness(20.0 + follow.EASE / 2), 0.75)
        self.assertEqual(following.brightness(30.0), 0.0)
        self.assertEqual(following.frame(30.0, 5), bytes(15))

    def test_two_slaves_show_the_same_moment_though_the_beats_reached_them_apart(self):
        one, two = follow.Following(), follow.Following()
        for following, late in ((one, 0.0), (two, 0.2)):
            following.take(settings('ember', 50.0, 0.8), 100.0 + late)
            following.take(settings('beads', 500.0, 0.8), 500.1 + late)
        for show in (500.6, 501.0, 502.0, 900.0):
            self.assertEqual(one.frame(show, 64), two.frame(show, 64))


if __name__ == '__main__':
    unittest.main()
