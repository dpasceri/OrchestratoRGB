"""The cooler's round screen in beads: a soap film stretched across the cooler's ring.

The idea. The ring of lights round the screen is a bubble wand and the screen is its film:
the bands of colour a soap film shows, in the beads' candy fade, swirling and sliding slowly
down, thin and teal at the top and thick and pink at the bottom, as the lights' poured fade
stands. The screen takes part in the rain (rig_beads.py) at the very moments the lights do:
- When a drop of the main path strikes the top of the cooler, its colour (teal and pink by
  turns) comes into the film at the top: a drop of thicker liquid falls through it, the film's
  bands ringing round it in its colour, while two streams of it run down both sides of the rim
  with the lights' rivulets. The wet rim at the bottom swells into a bead of that colour as the
  lights' bead hangs there, and lets go when it lets go. Then the colour soaks away and the
  film is as it was.
- On a slot the main path rests, nothing comes: the film only swirls.
- The heavy drop: it comes in bigger, and then, while the machine holds its breath, the film
  holds still (its swirls all but stop) and dims from the top (dimmed, never black: the
  lights' rule) while its light runs down into the heavy bead at the bottom, which
  swells, glows and quivers. It lets go with the lights' heavy drop, taking its light with it;
  when it lands in the card the shock runs up through the screen as a glowing ridge of liquid,
  and a fresh, moving film is drawn up behind it at full light. It comes in every window, as
  it does in the lights: the main path rests on no heavy slot (rig_beads.Path). The two
  `hush` clips (the film only holding still and dimming, for a heavy slot that rests) are
  played by nothing; they keep their place in the table and the folder so that every other
  picture keeps its number.
- When beads is chosen, the screen cuts (it cannot fade: follow.Following.showing) straight
  into the rain where the rain is, as the lights fade into it where it is. So the picture
  depends on the show time alone; `chosen` is taken and not needed.

How. The pictures are drawn once (tools/cooler_screen_beads.py, which imports the table below)
and are 480 x 480 JPEGs in ledlab/cooler_screens/beads/. screen_frame() names the picture for
a show time: a pure function of its arguments (docs/MULTI_MACHINE.md, the timetable rule), so
every machine shows the same picture at the same moment, and it takes every moment from
rig_beads: which slot has a drop (rests, is_heavy, makes_way), its colour (bead_colour), when
it strikes the cooler (the main path's Journey), and the hush.

The timetable. The show is cut into screen slots of rig_beads.SLOT seconds, each starting
LEAD ticks (of 1 / RATE s) before its slot's drop lands in the card, so that a drop strikes
the cooler SPLASH ticks into its screen slot. The film has its own loop of two slots (BASE);
a teal drop's slot is always the loop's first half and a pink one's its second (a slot's
colour is its parity), so every clip below is drawn over the very film it replaces and starts
and ends on it. A heavy drop takes three screen slots (BLOCK): the two that make way for it
and its own. Every clip begins and ends on the film as the loop has it at that tick, or on the
dimmed film (the tails' first picture), so whatever picture follows whatever, it joins.
"""
from functools import lru_cache

from . import rig_beads as rb

RATE = 15                               # pictures a second, at the most (loop.json)
SLOT_TICKS = round(rb.SLOT * RATE)      # 54: a slot in ticks of 1 / RATE s
BASE_TICKS = 2 * SLOT_TICKS             # the film's own loop: a teal slot's half and a pink slot's half
LEAD = 39                               # ticks from a screen slot's start to its drop's landing in the card
MAIN_SALT = 0xC001                      # the main path's salt (rig_beads.Look: its main Path)

# When a main path's drop is where, in seconds before it lands in the card: the main path
# rig_beads.Look builds on a machine with a cooler (the radiator's fan over the cooler, the
# cooler, the card under it).
_FALLS = [0.0, rb.FALL_T, rb.FALL_T]
_DROP = rb.Journey(2, _FALLS, True)
_HEAVY = rb.Journey(2, _FALLS, True, heavy=True)
STRIKE = _DROP.land - _DROP.splashes[1]             # 2.31 s: it strikes the top of the cooler
HEAVY_STRIKE = _HEAVY.land - _HEAVY.splashes[1]      # 6.81 s
_HANG = [p for p in _HEAVY.phases if p[2] == 'form' and p[3] == 1][0]
HEAVY_HANG = (_HEAVY.land - _HANG[0], _HEAVY.land - _HANG[1])     # 5.88 to 0.28 s: it hangs at the cooler's bottom
SPLASH = LEAD - STRIKE * RATE           # 4.35: ticks into a screen slot its drop strikes the cooler

BLOCK = 3 * SLOT_TICKS                  # a heavy drop's three screen slots: the two that make way and its own
LAND = 2 * SLOT_TICKS + LEAD            # 147: ticks into the block the heavy drop lands in the card
HEAVY_FROM = 40                         # ticks into the block its clip starts (its fall from the radiator's fan, at 40.65)
HUSH_FROM = 54                          # ... and the `hush` clips': as the lights begin to hush (6.2 s before)
RUSH = 124                              # from here the film's last colour rushes down into the heavy bead
DROP_FROM = 2                           # ticks into a drop's screen slot its clip starts (its fall onto the cooler)

# The clips, in the order their pictures are kept: (name, steps), each step (first tick,
# end tick, ticks a picture stands). A clip's ticks are its own timeline: the loop's for
# 'base', a screen slot's for a drop, a heavy block's for the rest. Where a clip's steps do
# not reach, the film shows the loop.
CLIPS = (
    ('base', ((0, BASE_TICKS, 2),)),                                    # the film alone, two slots: 54
    ('teal', ((DROP_FROM, SLOT_TICKS, 1),)),                          # a teal drop's slot, from its fall
    ('pink', ((DROP_FROM, SLOT_TICKS, 1),)),                          # a pink drop's slot
    # a heavy drop, up to its landing: its fall, strike and colour at 15 a second while the film still moves; 5 a
    # second while the film holds its breath (it barely moves: only the bead swells and the dimming creeps); 15
    # again for the last rush into the bead, its quiver and its fall
    ('heavy-teal', ((HEAVY_FROM, 84, 1), (84, RUSH, 3), (RUSH, LAND, 1))),
    ('heavy-pink', ((HEAVY_FROM, 84, 1), (84, RUSH, 3), (RUSH, LAND, 1))),
    # the film only slowing and dimming, all of it at once, as the lights hush (7.5 a second as it slows,
    # as the film alone plays; 3 while it stands nearly still and fades): drawn for a heavy slot that
    # rests, which does not happen, so nothing plays these two (they keep the later pictures' numbers)
    ('hush-teal', ((HUSH_FROM, 72, 2), (72, LAND, 5))),
    ('hush-pink', ((HUSH_FROM, 72, 2), (72, LAND, 5))),
    ('tail-teal', ((LAND, BLOCK, 1),)),                                # from the landing: the shock and a fresh film
    ('tail-pink', ((LAND, BLOCK, 1),)),
)
# Where each clip's film is in the loop at its tick 0 (a teal drop's slot is the loop's first
# half; a heavy drop's block starts on a slot of its own colour).
PHASE = {'base': 0, 'teal': 0, 'pink': SLOT_TICKS, 'heavy-teal': 0, 'heavy-pink': SLOT_TICKS,
         'hush-teal': 0, 'hush-pink': SLOT_TICKS, 'tail-teal': 0, 'tail-pink': SLOT_TICKS}


def _table():
    first, n, table = {}, 0, []
    for name, steps in CLIPS:
        first[name] = n
        for start, end, hold in steps:
            for at in range(start, end, hold):
                table.append((name, (at + min(at + hold, end) - 1) / 2))      # each picture shows the middle of its stand
                n += 1
    return first, tuple(table)


FIRST, FRAMES = _table()
COUNT = len(FRAMES)
_STEPS = dict(CLIPS)


def clip_frame(name, tick):
    """The picture of clip `name` that stands at its tick `tick` (a whole number inside its steps)."""
    n = FIRST[name]
    for start, end, hold in _STEPS[name]:
        if start <= tick < end:
            return n + (tick - start) // hold
        n += (end - start + hold - 1) // hold
    raise ValueError(f'{name} has no picture at tick {tick}')


def film(phase, tick):
    """The loop's picture at a clip's tick `tick`, the clip's film starting at `phase`."""
    return FIRST['base'] + ((phase + tick) % BASE_TICKS) // 2


@lru_cache(maxsize=256)
def heavy_block(j):
    """(heavy slot h, the block's tick at the start of screen slot j) when screen slot j is one
    of a heavy drop's three, else None."""
    for m in (0, 1, 2):
        if rb.is_heavy(j + m):
            return j + m, (2 - m) * SLOT_TICKS
    return None


def regular(n):
    """The picture at tick n (the show time times RATE, whole), as the rain has it."""
    j, i = divmod(n + LEAD, SLOT_TICKS)
    block = heavy_block(j)
    if block is not None:
        h, b0 = block
        b = b0 + i
        colour = 'teal' if h % 2 == 0 else 'pink'
        phase = PHASE['heavy-' + colour]
        if b >= LAND:
            return clip_frame('tail-' + colour, b)
        return clip_frame('heavy-' + colour, b) if b >= HEAVY_FROM else film(phase, b)
    phase = (j % 2) * SLOT_TICKS
    if i < DROP_FROM or rb.rests(j, MAIN_SALT):
        return film(phase, i)
    return clip_frame('teal' if j % 2 == 0 else 'pink', i)


def screen_frame(t, chosen, count, rate):
    """The number, 0 to count - 1, of the picture the screen shows at show time t. `chosen`
    (when beads was chosen) is not needed: the screen cuts straight into the rain."""
    if count != COUNT or rate != RATE:
        return int(t * rate) % count            # not the pictures this was made for: the plain loop
    return regular(int(t * rate))


# -- what each picture is, for the drawing and the tests ---------------------------------------------

def moment(frame):
    """What picture `frame` shows: (clip, tick in the clip's timeline it shows, where its film
    is in the loop at that tick, in ticks)."""
    name, tick = FRAMES[frame]
    return name, tick, (PHASE[name] + tick) % BASE_TICKS
