"""What a slave shows from the master's beat, before it has a map and looks of its own.

docs/MULTI_MACHINE.md: a look for a machine is written once that machine's lights are
mapped, and "a plain default drawn from positions lights a new machine or device sensibly
until an agent has". This is that plain default, for a machine that has no positions yet
either: its lights are only a row, first to last. It takes the master's settings as they
ride on every beat (beat.SETTINGS) and the show time, and gives the row's colours.

Written the timetable way: a light's colour comes only from the show time, the settings
and where the light is in the row. No dice and no memory between frames, so two slaves
with the same show time show the same moment, and a slave that starts late drops in at
the right place.

- Each theme is its own colours (the palette its looks share, looks.py), as a slow tide
  along the row with a breath over it. A theme this file does not know is shown in the
  shared palette, so a new theme on the master never leaves a slave dark.
- A change of theme begins to show ROLL seconds after the show time it was chosen at,
  which the beat carries, and fades over FADE seconds, so every machine that follows
  fades at the same instant, and with the master's own fans: there a change rolls out
  from the deck that was pressed and reaches the fans 0.41 to 0.69 s later
  (engine.FAN_DELAY), each fading for the same 1.2 s. A beat brings a change
  within half a second, so a follower hears of it before it begins and does not
  drop into a fade part-way. A change replaced by the next, at whatever moment, goes
  on as it would have under the next one's fade, and so on down, as on the master's
  own fans (engine.Switch): there every fan begins each change at its own delay after
  the press, so a change replaced before it began still begins, for as long as the
  next one waits, and the next fades from that. So every fade is from what each light
  shows. A change dropped while it still faded in, or one skipped when replaced before
  it began, would make a slave jump: to the replaced theme in full, or, when it heard
  of the next change only after the one before had begun, back to the theme before
  that (keys pressed 0.3 to 1.4 s apart; the property tests hold this). What it keeps
  is decided by the times the changes were chosen at alone, so
  every machine makes the same of it.
- Time Warp on a colour: every light is the colour the master holds its fans in, still,
  at full brightness, as on the master.
- Time Warp on the theme's picture (the settings' `warp_picture`: the show time the
  master took its picture at, which its hold message carries, beat.hold): the fans this
  machine holds in Time Warp (`held`: where they are in the row) stand on this
  machine's own picture of that show time, the same bytes on every frame, at full
  brightness; every other light goes on with the theme, as the master's other lights
  do. The picture is the theme's own at that moment, never the mix of a fade: the
  master takes its picture only once a change of theme is over. A fan in Time Warp
  looks about a fifth as bright as it is lit (docs/TIMEWARP.md), so once its hub has
  taken it in (`made_up`) each whole fan is lit up to GAIN times the picture's numbers,
  as far as its brightest light leaves room, which keeps its pattern and its hues: the
  master's own fans get the same (engine.warp_boost).
- The brightness is the master's, eased over a quarter of a second so a turn of its dial
  does not arrive in steps.

Following keeps the settings that stand for one machine and, under them, each change
whose fade still shows (a few at most: the beat brings one change a quarter of a
second, and a fade is over within ROLL + FADE); picture() is the function itself.
Pure: no network, no device, no clock of its own.
"""
import math

from ..themes import looks

FADE = 1.2              # seconds a change of theme takes to show, once it begins
# Seconds after it was chosen that a change of theme begins to show: the middle of the
# master's own fans (engine.FAN_DELAY, 0.41 to 0.69 s; tests/test_follow.py holds it
# there), so the two machines turn together. By the roll-out's own rule (1.6 m a second
# from the deck) a slave some 1.3 m from the deck would turn at 0.8 s, behind the
# master's fans; it turns with them instead.
ROLL = 0.58
TIDE = 16.0             # seconds for a theme's colours to travel once along the row
BREATH = 5.0            # seconds one breath takes
EASE = 0.25             # seconds a new brightness takes to arrive: one beat
GAIN = 5.0              # a fan in Time Warp is lit up to this many times its picture (timewarp.GAIN; a test holds them alike)
STILLS = 16             # held pictures a Following keeps made: one for each of a machine's rows, with room to spare

# A theme's plain colours: its palette, the stretch of it the tide runs over (0 the
# palette's dark end, 1 its bright end), and how deep the breath goes.
PLAIN = {
    'ember': (looks.EMBER_PALETTE, 0.12, 0.86, 0.22),
    'firefly': (looks.FIREFLY_PALETTE, 0.05, 0.78, 0.18),
    'beads': (looks.palette, 0.0, 1.0, 0.12),
}
OTHER = (looks.palette, 0.0, 1.0, 0.12)


def plain(theme, show, count):
    """A theme's plain colours for a row of `count` lights at a show time: (r, g, b)
    floats, 0 to 255, at full brightness."""
    palette, low, high, depth = PLAIN.get(theme, OTHER)
    turn, breath = show / TIDE, show / BREATH
    row = []
    for i in range(count):
        along = i / count if count else 0.0
        tide = 0.5 - 0.5 * math.cos(2 * math.pi * (turn + along))
        r, g, b = palette(low + (high - low) * tide)
        level = 1.0 - depth * (0.5 - 0.5 * math.cos(2 * math.pi * (breath + 2 * along)))
        row.append((r * level, g * level, b * level))
    return row


def _byte(value):
    return 0 if value <= 0 else 255 if value >= 255 else int(value + 0.5)


def _row(settings, before, show, count, row_of):
    """The row's colours at a show time, (r, g, b) floats at full brightness: the theme of
    `settings` fading in from `before` (None: nothing to fade from), and `before` itself
    fading in from its own 'before' while that still shows, and so on down."""
    row = plain(settings['theme'], show, count) if row_of is plain else row_of(settings['theme'], show, count, settings['theme_at'])
    if before is not None and (before['theme'], before['theme_at']) != (settings['theme'], settings['theme_at']):
        p = (show - settings['theme_at'] - ROLL) / FADE
        if p < 1.0:
            p = looks.smoothstep(max(0.0, p))
            old = _row(before, before.get('before'), show, count, row_of)
            row = [(a + (x - a) * p, b + (y - b) * p, c + (z - c) * p) for (a, b, c), (x, y, z) in zip(old, row)]
    return row


def _under(settings, at, replaced_at=None):
    """`settings` as a change chosen at the show time `at` fades from them: with the ones
    they were fading in from under them (their 'before', each kept the same way) while
    that fade is not over at `at`, else alone. So only the fades that still show are kept,
    however fast the keys are pressed: a few settings, never one for every press.

    `replaced_at`: when the change that replaced `settings` was chosen (`at` for the one
    replaced now). One taken back before it began (within ROLL) never cuts a screen's
    picture in (Following.shown), so once its fade is over it keeps, in place of all it
    faded from, the one change a screen showed under it, alone: what must cut then never
    goes back to a picture it did not show, and still only a few are kept."""
    replaced_at = at if replaced_at is None else replaced_at
    before = settings.get('before')
    if before is not None and at < settings['theme_at'] + ROLL + FADE:
        return dict(settings, before=_under(before, at, settings['theme_at']))
    alone = {name: value for name, value in settings.items() if name != 'before'}
    if before is None or replaced_at >= settings['theme_at'] + ROLL:
        return alone
    below, replaced = before, settings['theme_at']           # taken back: what a screen showed under it
    while below.get('before') is not None and replaced < below['theme_at'] + ROLL:
        below, replaced = below['before'], below['theme_at']
    return dict(alone, before={name: value for name, value in below.items() if name != 'before'})


def still(settings, count, row_of=plain, held=(), made_up=False):
    """The theme's picture Time Warp holds (the settings' `warp_picture`, a show time),
    for the runs of the row that stand on it: [(a run's first light, its colours as
    bytes)], one for each of `held` ((first light, how many), ...). At full brightness;
    `made_up`: each run, a whole fan, times one gain of up to GAIN, as far as its
    brightest light leaves room. The same arguments give the same bytes, always."""
    theme, at = settings['theme'], settings['warp_picture']
    row = plain(theme, at, count) if row_of is plain else row_of(theme, at, count, settings['theme_at'])
    runs = []
    for first, lights in held:
        run, gain = row[first:first + lights], 1.0
        if made_up and run:
            top = max(max(colour) for colour in run)
            if top > 0.0:
                gain = max(1.0, min(GAIN, 255.0 / top))
        runs.append((first, bytes(_byte(part * gain) for colour in run for part in colour)))
    return runs


def picture(settings, before, show, count, brightness=None, row_of=plain, held=(), made_up=False, kept=None):
    """The row's colours as bytes, three a light: `settings` are the master's as they
    stand (beat.SETTINGS, and `warp_picture` when the line says it), `before` the ones
    they took the place of (None when there were none; with the ones those still faded
    in from as their own 'before', Following.take), `show` the show time.
    `brightness` in place of the settings' own, when it is being eased. `row_of` is what
    gives a theme's colours for the row, as plain() does: a machine with a map and a
    look of its own hands its own in (rig.row_of), and the fade, the brightness and Time
    Warp stay the same for every look. One that is not plain() is also told the show
    time its theme was chosen at (the beat's `theme_at`), as a fourth value, so a look
    can begin with the theme on every machine at once.

    `held`: the runs of the row that Time Warp holds when the master holds the theme's
    picture, ((first light, how many), ...): this machine's fans that can be put into it.
    They then stand on still(), and `made_up` is still()'s. `kept`, a dict, keeps the
    held pictures made, so one is drawn once and not on every frame."""
    if count <= 0:
        return b''
    if settings['warp']:
        return bytes(settings['warp_colour']) * count
    if held and settings.get('warp_picture') is not None:
        key = (settings['theme'], settings['theme_at'], settings['warp_picture'], count, row_of, held, made_up)
        runs = None if kept is None else kept.get(key)
        if runs is None:
            runs = still(settings, count, row_of, held, made_up)
            if kept is not None:
                if len(kept) >= STILLS:
                    kept.clear()
                kept[key] = runs
        out = bytearray(picture(settings, before, show, count, brightness, row_of))
        for first, colours in runs:
            out[3 * first:3 * first + len(colours)] = colours
        return bytes(out)
    k = settings['brightness'] if brightness is None else brightness
    row = _row(settings, before, show, count, row_of)
    out = bytearray(3 * count)
    for i, (r, g, b) in enumerate(row):
        out[3 * i], out[3 * i + 1], out[3 * i + 2] = _byte(r * k), _byte(g * k), _byte(b * k)
    return bytes(out)


class Following:
    """One machine's memory of the master's settings: the ones that stand and the ones
    before, and the brightness on its way. take() is handed each new set of settings
    with the show time it arrived at (beatlink.Listener's hand_on, on the line's
    thread); frame() is asked by whatever draws, on any thread."""

    def __init__(self, held=None):
        self._held = held               # (settings, before, the brightness it came from, the show time it arrived at)
        self._stills = {}               # the held pictures made (picture's `kept`)

    def held(self):
        """What it holds, to stand a copy of it up elsewhere (Following(held)): (the
        settings, the ones before or None (with what those still fade in from as their
        own 'before'), the brightness it came from, the show time they arrived at), or
        None before any beat."""
        return self._held

    def take(self, settings, show):
        held = self._held
        if held is None:
            self._held = (dict(settings), None, settings['brightness'], show)
            return
        standing, before, _, _ = held
        came_from = self.brightness(show)
        if settings['theme'] != standing['theme'] or settings['theme_at'] != standing['theme_at']:
            # The new one fades from what each light shows: the one that stood, going on as it
            # would have (begun or not yet), with what it still fades in from under it, as on
            # the master's own fans. By the times they were chosen at, never by when the beats
            # came, so every machine makes the same of it, and a change heard late steps nothing.
            before = _under(dict(standing, before=before), settings['theme_at'])
        self._held = (dict(settings), before, came_from, show)

    @property
    def settings(self):
        """The settings that stand, or None before any beat."""
        return None if self._held is None else self._held[0]

    def showing(self, show):
        """The theme that shows at a show time, for what cannot fade and must cut (a
        screen's picture): the newest change that is half shown, as the lights half turn
        to it (each change goes on under the next one's fade), leaving out one taken back
        before it began; before the first of them is, the one they fade from. None
        before any beat."""
        return self.shown(show)[0]

    def shown(self, show):
        """showing(), with the show time that theme was chosen at: (the theme, when it
        was chosen), for a picture that begins with its theme or is picked by the time
        (rig.screen_frame). (None, None) before any beat.

        The choosing time moves at the same moment a picture would cut, never before:
        also when the theme chosen is the one that shows already (its key pressed
        again, or another theme taken back within ROLL, which never showed). Until
        then a picture goes on from the older choosing, so nothing in it starts over
        at the moment a beat happens to arrive."""
        if self._held is None:
            return None, None
        settings, before = self._held[:2]
        # the newest change that is half shown, leaving out one the next change took back
        # before it began (ROLL: it never got far on the lights), by the show times alone.
        # A slave hears of the next change long before the first's half (ROLL + FADE / 2,
        # 0.6 s later), so one that heard it late cuts where one that heard it at once
        # does, and once a picture is in, an older one never comes back. Keys pressed
        # quickly step the picture through each theme they began, as the lights turn
        # through each. (Leaving out every change replaced before its own half would make
        # a slave that had cut to one before hearing so cut back to the theme before it.)
        level, replaced_at = dict(settings, before=before), None
        while level.get('before') is not None and (
                show < level['theme_at'] + ROLL + FADE / 2                         # not half shown yet
                or replaced_at is not None and replaced_at < level['theme_at'] + ROLL):  # taken back before it began
            level, replaced_at = level['before'], level['theme_at']
        return level['theme'], level['theme_at']

    def brightness(self, show):
        """The brightness at a show time: on its way from the old one to the new for EASE."""
        settings, _, came_from, since = self._held
        p = (show - since) / EASE if EASE else 1.0
        if p >= 1.0:
            return settings['brightness']
        return came_from + (settings['brightness'] - came_from) * max(0.0, p)

    def frame(self, show, count, row_of=plain, held=(), made_up=False, kept=None):
        """The row's colours at a show time, as bytes; None before any beat. `row_of`,
        `held` and `made_up`: picture()'s. `kept`: a dict of the caller's to keep the
        held pictures in, for one that makes a new Following for every frame; without
        it they are kept here."""
        standing = self._held
        if standing is None:
            return None
        settings, before, came_from, since = standing
        p = (show - since) / EASE if EASE else 1.0
        k = settings['brightness'] if p >= 1.0 else came_from + (settings['brightness'] - came_from) * max(0.0, p)
        return picture(settings, before, show, count, k, row_of, held, made_up, self._stills if kept is None else kept)
