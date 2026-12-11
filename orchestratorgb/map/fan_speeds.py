"""How fast a fan turns at a percent, by its kind and size: what a PC that hears nothing
back from another's fans can still say of them.

The fans' dial tells a slave a percent and is told nothing in return (the line
goes one way: beat.py). So the speed the deck shows for that PC's fans is worked out
here, from speeds measured on real fans that came by git (a 140 and a 120 turn at
different speeds for the same percent, so each kind and size has figures of its own).

MEASURED holds what was read on one PC's fans (docs/windows/keeper.md,
"A slave's fans on the master's dial"): its keeper stopped, both its hubs taken
by tools/windows/fan_speeds_measure.py, the pump at 70 %, every fan told 20, 30, ... 100 %
in turn, half a minute at each, each hub asked its speeds once a second. A fan's speed at
a percent is the mean of its last ten readings there, and a row is the mean over the fans
of that kind and size: four QX 120, one QX 140, three RX 120, seven LX 120. Fans of one
kind were within 20 rpm of each other at every percent. One hub's fans at 20 % were measured
again, for a minute and a half: they come down about 50 rpm a second, and from the speed
that hub runs them at by itself half a minute was not enough.

Between two measured percents the speed is taken along the line between them. Every
percent a fan there can be told (20 to 100: it runs none under 20) is inside the table,
so nothing is drawn on past it in use; outside it the speed is scaled from the nearest
row. The QX turn in step with their percent (24.1 and 20.1 rpm a percent, bottom to top);
the LX and the RX do not (an LX 20.2 rpm a percent at 20 % and 24.1 at 100 %, an RX 15.1
and 21.1), which is why each kind has rows of its own and none is worked out from
another's. A kind and size nobody measured has no speed here: it is left out, never
guessed.

What it cannot know: a fan that PC has sped up by itself (its coolant hot, a reading
missing) turns faster than this says. Nothing comes back to say so.
"""
import json

# {(kind, size in mm): ((percent, rpm), ...) in rising percent}
MEASURED = {
    ('qx', 120): ((20, 482), (30, 729), (40, 966), (50, 1210), (60, 1456), (70, 1696), (80, 1950), (90, 2185), (100, 2417)),
    ('qx', 140): ((20, 402), (30, 608), (40, 808), (50, 1009), (60, 1214), (70, 1420), (80, 1620), (90, 1815), (100, 2013)),
    ('rx', 120): ((20, 303), (30, 532), (40, 758), (50, 983), (60, 1209), (70, 1432), (80, 1658), (90, 1886), (100, 2110)),
    ('lx', 120): ((20, 403), (30, 658), (40, 903), (50, 1154), (60, 1406), (70, 1658), (80, 1909), (90, 2156), (100, 2406)),
}
SIZE = 120                  # a fan nobody gave a size is a 120 (map_order.SIZES)
SIZES = (120, 140, 200)     # the sizes its owner can say it is, in mm; one nobody measured has no speed here
# A graphics card's own fans at their most, by the card's kind in the map: (how many fans, the speed
# of each). No dial moves them, so they are in no speed the dial's gauge shows; only Tornado Mode
# puts them there, and only its total counts them. The aorus figure was read from one such card's
# own sensors (docs/windows/keeper.md, "The master's Tornado Mode: a slave's graphics card's fans"):
# its three fans at 3,510 to 3,536 rpm, one speed for the card.
CARD_MOST = {'aorus': (3, 3525)}


def rpm_of(kind, size, percent, measured=MEASURED):
    """The speed of one fan of that kind and size at `percent`, or None when nobody
    measured such a fan."""
    points = measured.get((kind, size))
    if not points or percent <= 0:
        return None
    if percent <= points[0][0]:
        return points[0][1] * percent / points[0][0]
    if percent >= points[-1][0]:
        return points[-1][1] * percent / points[-1][0]
    for (low, slow), (high, fast) in zip(points, points[1:]):
        if low <= percent <= high:
            return slow + (fast - slow) * (percent - low) / (high - low)


def mean_rpm(fans, percent, measured=MEASURED):
    """The speed to show for a PC whose fans are all told `percent`: the mean over its
    fans, [(kind, size), ...], of those that have a measured speed, to the nearest ten;
    None when none of them has."""
    speeds = [speed for speed in (rpm_of(kind, size, percent, measured) for kind, size in fans) if speed is not None]
    return round(sum(speeds) / len(speeds) / 10) * 10 if speeds else None


class Second:
    """The speed to show for a slave's fans at a percent, as the deck's gauge asks
    for it (controls.Controls.second_rpm): its fans' kinds from this master's copy of
    its map (leading.Slaves.report), their sizes from the viewer's file (`sizes_path`),
    both looked at again every `hold` seconds. None when this PC knows of no fan there
    that was measured."""

    def __init__(self, slaves, sizes_path, hold=2.0, clock=None):
        import time
        self.slaves, self.sizes_path, self.hold, self.clock = slaves, sizes_path, hold, clock or time.monotonic
        self.fans, self.at = [], None

    def __call__(self, percent):
        return mean_rpm(self.known(), percent)

    def known(self):
        """That PC's fans as this PC knows them, [(kind, size), ...], looked at again
        every `hold` seconds."""
        now = self.clock()
        if self.at is None or now - self.at >= self.hold:
            said = sizes(self.sizes_path)
            told = [one['map'] for one in self.slaves.report()[:1] if one['map'] is not None]
            self.fans = [(device['kind'], said.get(device['name'], SIZE)) for held in told for device in held['devices']]
            self.at = now
        return self.fans

    def total(self, percent):
        """(how many of that PC's fans have a measured speed, their speeds at `percent`
        added up): what Tornado Mode's screen adds to this PC's own (controls.Controls.wind).
        With them, its graphics card's own fans at their most (CARD_MOST), while that PC
        is told that Tornado Mode blows (leading.Slaves.storm): nothing comes back to
        say they turn, so they are counted as told, like the rest."""
        known = self.known()
        speeds = [speed for speed in (rpm_of(kind, size, percent) for kind, size in known) if speed is not None]
        count, total = len(speeds), sum(speeds)
        try:
            told = bool(self.slaves.storm())
        except Exception:               # no such word of the slaves' (a test's, a tool's): the card is not counted
            told = False
        if told:
            for kind, _ in known:
                fans, speed = CARD_MOST.get(kind, (0, 0))
                count, total = count + fans, total + fans * speed
        return count, total


def sizes(path):
    """The fans' sizes the owner said on the mapper's page, {a device's name: one of
    SIZES}, as the viewer keeps them (fan_map.Sizes). Read only; {} when there is no such
    file or it is not one."""
    try:
        with open(path, encoding='utf-8') as kept:
            value = json.loads(kept.read())
        return {str(name): size for name, size in value['sizes'].items() if size in SIZES}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return {}           # RecursionError: a file nested too deep to read is not one either
