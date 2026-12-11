"""The deck's Time Warp page on the fans (warp_page.py): every fan the scene
lights, held still in one colour or on the picture the theme showed, and let go
again. Seen on real fans: in a picked colour, all of them freeze.

engine.run() hands Hold the owner's choice every frame, after the scene and a
theme switch have painted the fans and before a fan the owner lit some other
way through the API gets its own colours. Hold paints only the fans in scene
mode (own_fans) and asks Time Warp for them in frame.warp, so the engine sends
it as it would a scene's (warp_asked, warp_still, warp_made_up, warp_boost,
warp_pack, timewarp.Link). With nothing chosen it does nothing at all.

What they are asked for is the left dial's place while Time Warp is on
(warp_page.TURNS: standing still, or turning either way slow, medium or fast;
tried on real fans). A new place
changes only that, never a colour: a fan in Time Warp keeps its numbers, and
the hub needs no colour to take a new setting. They are asked the dial's place
from the frame they are first asked, and a new place no sooner than
timewarp.MIN_STATE_S after their last change (a fan given back counts as one),
so a fan keeps each setting that long. The newest place wins and none waits in
a queue: a quick turn across several places is one change at once and one
MIN_STATE_S later. Off is never held back: it lets them go (docs/TIMEWARP.md,
"The left dial while Time Warp is on").

A fan in Time Warp must be sent exactly the same numbers every frame, from the
frame it is asked for until timewarp.RELEASE_S after it is let go: any change
shows as one bright flash, and a slow fade as a violent strobe (docs/TIMEWARP.md,
"The limits, as seen on the fans"; each seen by eye on real fans). So:

- a colour chosen while the fans move with the theme: they fade into it over
  FADE_IN_S with nothing asked, and are asked from the first frame it stands
  still;
- another colour, or the theme's picture, while they stand still (held, or let
  go less than RELEASE_S ago): one step on one frame, asked again at once. A
  fade would strobe; the one flash is the price;
- the theme's picture while they move: they keep exactly the colours they show
  on that frame (in a fade, the mix), asked from that frame. While a theme
  switch still fades, the picture waits for the first frame after it, and the
  fans go on as they were (moving, or standing still);
- off: nothing asked from that frame, the numbers kept as they are for
  RELEASE_S, then a fade back to the moving theme over FADE_OUT_S. A colour
  chosen in that fade fades from what the fans show;
- a theme switch: a held colour stays (the switch never shows on the fans, and
  their ask stands: engine.warp_asked keeps the fans apply() returns); the old
  theme's picture is let go as by Off, and the new theme's is taken on the
  first frame after the switch;
- a fan the owner takes over through the API is no longer painted or asked; one
  given back steps into the held colour, or into the held picture with what it
  shows on that frame.
"""
from . import timewarp
from ..themes.anims import smoothstep
from ..map.linkmap import FAN_LEDS, STRAND_LEN

FADE_IN_S = 0.5          # the fans fade into a chosen colour this long, nothing asked yet,
FADE_OUT_S = 0.6         # and back to the moving theme this long, once let go
FROZEN = timewarp.frozen()      # single blades: double ones look wispy (docs/TIMEWARP.md)

# each fan's LEDs are one run of the strand, in order (engine.warp_pack takes them so too)
SPANS = {ch: (leds[0].i, leds[0].i + len(leds)) for ch, leds in FAN_LEDS.items()}
assert all([led.i for led in leds] == list(range(*SPANS[ch])) for ch, leds in FAN_LEDS.items())


class _Still:
    """Light that does not move: colors is a whole strand, of which only the
    fans in `fans` are its own (any other fan shows the scene); color is the
    one colour of a colour, None for a picture."""
    __slots__ = ('colors', 'fans', 'color')

    def __init__(self, colors, fans, color=None):
        self.colors, self.fans, self.color = colors, fans, color

    @classmethod
    def of(cls, rgb):
        rgb = tuple(float(c) for c in rgb)
        return cls([rgb] * STRAND_LEN, frozenset(FAN_LEDS), rgb)


class _Fade:
    """From one look (a, which goes on moving while it fades out: the scene,
    a still or another fade) to another (b: a still, or None for the scene) by
    smoothstep over `length` from t0."""
    __slots__ = ('a', 'b', 't0', 'length')

    def __init__(self, a, b, t0, length):
        self.a, self.b, self.t0, self.length = a, b, t0, length

    def settle(self, now):
        """What it is at now: b once it has run its length; a fade under it
        that has run out gives way to what that one faded to."""
        if now - self.t0 >= self.length:
            return self.b
        if isinstance(self.a, _Fade):
            self.a = self.a.settle(now)
        return self


def _part(look, ch, live, now):
    """Fan ch's colours in `look`, over `live`, the strand as the scene left it."""
    a, b = SPANS[ch]
    if look is None:
        return live[a:b]
    if isinstance(look, _Still):
        return look.colors[a:b] if ch in look.fans else live[a:b]
    x = smoothstep((now - look.t0) / look.length)
    y = 1.0 - x
    return [(p[0] * y + q[0] * x, p[1] * y + q[1] * x, p[2] * y + q[2] * x)
            for p, q in zip(_part(look.a, ch, live, now), _part(look.b, ch, live, now))]


class Hold:
    """The fans' side of the deck's Time Warp page: what the scene's own fans
    show and whether Time Warp is asked for them, frame by frame (apply). It
    keeps no time of its own: everything follows the times it is handed."""

    def __init__(self):
        self.choice = None          # the choice as last acted on
        self.look = None            # what the scene's fans show: None (the scene itself), a _Still or a _Fade
        self.asking = False         # Time Warp asked for them; only ever while look is a _Still
        self.free_at = None         # let go: the numbers stay as they are until then
        self.waiting = False        # the theme's picture is taken on the first frame after the switch
        self.switching = False      # a theme switch was fading on the frame before
        self.fans = frozenset()     # the fans in scene mode on the frame before
        self.taken = None           # the `now` of the frame the theme's picture was last taken on
        self.asked = None           # (the setting asked on the frame before, since its change or a fan
                                    # given back); None: no fan was asked on it (_paced)

    @property
    def picture(self):
        """The `now` of the frame the theme's picture the fans are held on was taken
        on, or None: they are held on none (nothing is chosen, a colour is, or the
        picture is let go or still waited for). What the beat's line tells a slave
        (leading.settings_of): a slave holds its own fans on its own picture of
        that same moment."""
        return self.taken if self.asking and self.look.color is None else None

    @property
    def setting(self):
        """The Time Warp the held fans were asked on the last frame (the dial's
        place, as _paced spaces it), or None: none was asked. What the beat's line
        tells a slave for the blades' way (engine.run), so its fans turn with these."""
        return None if self.asked is None else self.asked[0]

    def apply(self, frame, choice, now, own_fans, switching, setting=FROZEN):
        """One frame, after scene.render and switch.fans. choice: None (Time
        Warp off), ('color', (r, g, b)) or ('theme', n) (n counts the presses,
        so pressing it again is a new choice); own_fans: the fans in scene mode
        (engine.scene_fans); switching: a theme switch is still fading;
        setting: the left dial's place (warp_page.Warp.setting, a timewarp.valid
        one), which moves no colour and is asked as _paced says. Paints those
        fans in frame.buf and puts their Time Warp in frame.warp; returns the
        fans it asks for, so engine.warp_asked keeps them through a switch."""
        if choice is None and self.look is None and not self.waiting:
            self.choice, self.switching = None, switching       # nothing chosen: nothing to do
            return ()
        buf = frame.buf
        if switching and not self.switching and self.asking and self.look.color is None:
            self._let_go(now)               # a new theme: the picture of the old one goes,
            self.waiting = True             # the new one's is taken once the switch is over
        ended, self.switching = self.switching and not switching, switching
        self._run(now)
        if choice != self.choice:
            self.choice = choice
            self._choose(choice, buf, now, own_fans, switching)
        if ended and self.waiting:
            self._take(buf, now, own_fans)
        if own_fans != self.fans:
            if self.asked is not None and own_fans - self.fans:     # given back: asked from this frame,
                self.asked = (self.asked[0], now)                   # so it keeps it MIN_STATE_S too
            self._fans(buf, own_fans)
        look = self.look
        if look is not None:
            for ch in own_fans:
                a, b = SPANS[ch]
                buf[a:b] = _part(look, ch, buf, now)
        warp = frame.warp
        if self.asking and own_fans:
            setting = self._paced(setting, now)
            for ch in own_fans:
                warp[ch] = setting
            return own_fans
        self.asked = None                                   # no fan asked on this frame: the next ask starts afresh
        if self.asking:
            return own_fans
        if warp and (look is not None or self.waiting):     # the scene's own asks wait while the
            for ch in own_fans:                             # hold still has the fans
                warp.pop(ch, None)
        return ()

    def _let_go(self, now):
        self.asking, self.free_at = False, now + timewarp.RELEASE_S

    def _paced(self, setting, now):
        """What the held fans are asked on this frame for the dial's `setting`. On
        the first frame that asks them after one that asked none, the dial's as
        it is; after that, a new place no sooner than timewarp.MIN_STATE_S after
        the last change. Each change is one request to the hub for every fan
        asked, which holds every fan's colours while it applies it (about a
        quarter of a second for twelve) and its other work waits, so a quick turn
        must not cost one a place. The newest place wins and none waits in a
        queue; a place the dial left again before its turn is never asked. Off is
        never held back: from that frame nothing is asked (apply). A let-go and a
        new ask on one frame (a theme switch beginning under the theme's picture
        as a colour is chosen) leave no frame unasked, so they are no fresh start."""
        asked = self.asked
        if asked is None or (setting != asked[0] and now - asked[1] >= timewarp.MIN_STATE_S):
            asked = self.asked = (setting, now)
        return asked[0]

    def _run(self, now):
        """Time: a fade that has run its length, a let-go that has rested its RELEASE_S."""
        look = self.look
        if isinstance(look, _Fade):
            look = self.look = look.settle(now)
            if isinstance(look, _Still):    # faded into a colour: it stands still from this frame
                self.asking = True
        elif self.free_at is not None and now >= self.free_at:
            self.free_at = None
            self.look = _Fade(look, None, now, FADE_OUT_S)

    def _choose(self, choice, buf, now, own_fans, switching):
        look = self.look
        still = self.asking or self.free_at is not None
        if choice is None:                  # off
            self.waiting = False
            if self.asking:
                self._let_go(now)
            elif isinstance(look, _Fade) and look.b is not None:    # still fading in: turn back
                self.look = _Fade(look, None, now, FADE_OUT_S)
        elif choice[0] == 'color':
            self.waiting = False
            color = _Still.of(choice[1])
            if still:                       # one step, asked (again) at once
                self.look, self.asking, self.free_at = color, True, None
            else:                           # from what the fans show, moving on under it
                self.look = _Fade(look, color, now, FADE_IN_S)
        elif not switching:                 # the theme's picture
            self._take(buf, now, own_fans)
        else:                               # it waits for the switch to be over
            self.waiting = True
            if self.free_at is not None:    # standing still: they stay so, asked again
                self.asking, self.free_at = True, None
                if look.color is None:      # a fan given back while they rested is asked too: it
                    for ch in own_fans - look.fans:     # stands on what it shows on this frame
                        a, b = SPANS[ch]
                        look.colors[a:b] = buf[a:b]
                    look.fans = frozenset(own_fans)     # and one that left loses its part, as in _fans
            elif isinstance(look, _Fade) and look.b is not None:    # fading into a colour: back to the theme
                self.look = _Fade(look, None, now, FADE_OUT_S)

    def _take(self, buf, now, own_fans):
        """The theme's picture: what the fans show on this frame, the mix of a
        fade included; while they stand still on something else, what the
        theme itself shows (the scene goes on drawing under the hold)."""
        colors = buf[:]
        look = self.look
        if isinstance(look, _Fade):
            for ch in own_fans:
                a, b = SPANS[ch]
                colors[a:b] = _part(look, ch, buf, now)
        self.look = _Still(colors, frozenset(own_fans))
        self.asking, self.free_at, self.waiting = True, None, False
        self.taken = now

    def _fans(self, buf, own_fans):
        """The fans in scene mode changed. While a picture is held, a fan that
        left loses its part of it and one that came (back) takes what it shows
        on this frame; a colour is every fan's alike."""
        look = self.look
        if self.asking and look.color is None:
            for ch in own_fans - look.fans:
                a, b = SPANS[ch]
                look.colors[a:b] = buf[a:b]
            look.fans = frozenset(own_fans)
        self.fans = own_fans
