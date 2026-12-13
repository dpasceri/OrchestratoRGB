"""Properties of the door between the PCs and of what may type or launch, tried on
many made-up inputs (tests/props.py).

What is held, from AGENTS.md ("What holds for every change") and docs/MULTI_MACHINE.md
("What may cross the network"), beat.py, beatlink.py, map_order.py, deck_press.py,
numpad.py and controls.py:

- whatever arrives on the line ends in a message docs/MULTI_MACHINE.md names, or in
  Refused; never in any other error, and never in a message with a field it does not
  name or a value out of its kind;
- no string a player believes can hold a file's name, a command, a path or an
  address: each is made only of its own short alphabet;
- every builder says back exactly what it was given, or refuses: nothing is ever
  sent that a player would refuse;
- a line is cut the same however the network hands its bytes over, and a line
  that runs past beat.MOST is refused before the rest of it comes;
- an order from the mapper and a press from the drawn deck are rebuilt from
  scratch into one of their few shapes, and rebuilding again changes nothing;
- only the real deck types, only on the number pad's page once the deck has
  drawn it, and only digits and a dot; nothing from the drawn deck types or
  launches, whatever came before it.

The checks here are written again from the docs, not copied from the code, so a
rule loosened in the code shows up as a property broken.
"""
import contextlib
import io
import json
import re
import unittest
from unittest import mock

from tests.props import (Gen, booleans, bytes_, floats, forall, ints, lists, one_of, sampled, text,
                         tuples)
from orchestratorgb.link import beat, beatlink, map_order
from orchestratorgb.devices.deck import controls as controlsmod, deck_press, gauges, numpad
from orchestratorgb.devices.deck.controls import Controls
from orchestratorgb.engine.state import State
from tests.sample import LAUNCHERS

# -- each kind of field, as the docs say it ------------------------------------------

ALPHABETS = {                      # field kind -> the whole of what it may be
    'theme': re.compile(r'[a-z][a-z0-9_-]{0,31}', re.ASCII),
    'version': re.compile(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,39}', re.ASCII),
    'device': re.compile(r'[0-9A-F]{4}-[0-9]{1,2}', re.ASCII),
    'device_or_none': re.compile(r'(?:[0-9A-F]{4}-[0-9]{1,2})?', re.ASCII),
    'picture': re.compile(r'all|one|split|off'),
    'place': re.compile(r'[a-z][a-z0-9-]{0,11}', re.ASCII),
    'facing': re.compile(r'out|in'),
    'layer': re.compile(r'outer|inner'),
    'air': re.compile(r'(?:intake|exhaust)?'),
}
STRING_FIELDS = {
    'beat': {'theme': 'theme', 'version': 'version'},
    'test': {'picture': 'picture', 'device': 'device_or_none'},
    'entry': {'device': 'device', 'place': 'place', 'facing': 'facing', 'layer': 'layer'},
    'forget': {'device': 'device'},
    'air': {'device': 'device', 'air': 'air'},
    'fans': {}, 'hold': {}, 'tornado': {},
}
NEVER = re.compile(r'[/\\\s;$`|&<>~*?!"\'(){}\[\]%=,:@#^]|\.\.|(\d{1,3}\.){3}\d{1,3}')
# A version ("1.0.0") is shown and logged by a player and nothing more (beatlink.py), so dots
# and digits in any order are allowed there; every other character of NEVER is not.
NEVER_IN_A_VERSION = re.compile(r'[/\\\s;$`|&<>~*?!"\'(){}\[\]%=,:@#^]')
HOSTILE = ('abcxyzAF09-_.+/\\;$`|&<> ~*?!"\'(){}[]%=,:@#^\n\r\t\x00'
           'é  Ａ０\U0001f600')
NEVER_HELD = ''.join(c for c in HOSTILE if c not in 'abcxyzAF09-_.+')     # no field may hold one of these


def _from(pattern_chars, first, most):
    return Gen(lambda rnd: rnd.choice(first) + ''.join(rnd.choice(pattern_chars)
                                                        for _ in range(rnd.randint(0, most))))


# The door's limits as the docs give them. A test that read its bound from beat.py would pass
# whatever beat.py moved it to (FAN_LEAST = 0, MINUTES_MOST = 10080 or MOST = 65536 would each
# pass); Limits.test_the_door_keeps_the_limits_the_docs_give holds beat.py to these.
MOST = 4096             # bytes in a line, its newline included (docs/MULTI_MACHINE.md, "A message")
FAN_LEAST = 10          # the least a fans message may say: the dial's own lowest (docs/API.md: 10 to 100)
MINUTES_MOST = 60       # a test picture is ordered for 1 to 60 minutes (docs/MULTI_MACHINE.md)
TURN_MOST = 3           # the blades' way: seven places, -3 .. 3 (docs/ENGINE.md, Time Warp)

LOWER, DIGITS = 'abcdefghijklmnopqrstuvwxyz', '0123456789'
GOOD = {
    'theme': _from(LOWER + DIGITS + '_-', LOWER, 31),
    'version': _from(LOWER + LOWER.upper() + DIGITS + '._+-', LOWER + LOWER.upper() + DIGITS, 39),
    'device': Gen(lambda rnd: ''.join(rnd.choice('0123456789ABCDEF') for _ in range(4)) + '-'
                  + str(rnd.randint(0, 99 if rnd.random() < 0.5 else 9))),
    'place': _from(LOWER + DIGITS + '-', LOWER, 11),
}
GOOD['device_or_none'] = one_of(GOOD['device'], Gen(lambda rnd: ''))
SHOW = floats(0, beat.SHOW_MOST)
VALUES = {               # a builder's name -> a generator of a valid (values, what check gives back)
    'beat': tuples(ints(0, beat.COUNT_MOST), SHOW, floats(0, 1), GOOD['theme'], SHOW, floats(0, 1),
                   booleans(), tuples(ints(0, 255), ints(0, 255), ints(0, 255)),
                   ints(-TURN_MOST, TURN_MOST), GOOD['version']),
    'fans': tuples(ints(FAN_LEAST, 100)),
    'hold': tuples(booleans(), SHOW),
    'tornado': tuples(booleans()),
    'test': tuples(sampled(('all', 'one', 'split', 'off')), GOOD['device_or_none'], ints(1, MINUTES_MOST)),
    'entry': tuples(GOOD['device'], GOOD['place'], sampled(('out', 'in')), ints(0, 359), sampled(('outer', 'inner'))),
    'forget': tuples(GOOD['device']),
    'air': tuples(GOOD['device'], sampled(('intake', 'exhaust', ''))),
}
NUMBERS = {'number': (0, beat.COUNT_MOST, int), 'show': (0, beat.SHOW_MOST, float), 'trip': (0, 1, float),
           'theme_at': (0, beat.SHOW_MOST, float), 'brightness': (0, 1, float),
           'warp_turn': (-TURN_MOST, TURN_MOST, int), 'percent': (FAN_LEAST, 100, int),
           'at': (0, beat.SHOW_MOST, float), 'minutes': (1, MINUTES_MOST, int), 'turn': (0, 359, int)}


def expected(name, values):
    """What check() should give back for a builder's values, written from FIELDS' docs."""
    fields = [field for field, _ in beat.FIELDS[name]]
    if name == 'hold' and values[0] is not True:
        values = (values[0], 0.0)
    out = {'name': name}
    for field, value in zip(fields, values):
        if field in NUMBERS and NUMBERS[field][2] is float:
            value = float(value)
        if field == 'warp_colour':
            value = tuple(value)
        out[field] = value
    return out


def believable(test, message):
    """A message a player took, held against the plan as the docs write it."""
    name = message['name']
    test.assertIn(name, beat.LEADER)
    test.assertEqual(set(message), {'name', *(field for field, _ in beat.FIELDS[name])})
    for field, value in message.items():
        if field == 'name':
            continue
        if field in STRING_FIELDS[name]:
            test.assertIs(type(value), str)
            test.assertTrue(ALPHABETS[STRING_FIELDS[name][field]].fullmatch(value), (field, value))
            test.assertFalse((NEVER_IN_A_VERSION if field == 'version' else NEVER).search(value), (field, value))
        elif field in NUMBERS:
            low, high, kind = NUMBERS[field]
            test.assertIs(type(value), kind, (field, value))
            test.assertTrue(low <= value <= high, (field, value))
        elif field == 'warp_colour':
            test.assertEqual(len(value), 3)
            test.assertTrue(all(type(v) is int and 0 <= v <= 255 for v in value), value)
        else:
            test.assertIs(type(value), bool, (field, value))


def valid_line(rnd):
    name = rnd.choice(sorted(VALUES))
    return getattr(beat, name)(*VALUES[name](rnd))


def mutated(rnd):
    """A valid line, then one to three changes of the kinds a broken or hostile
    sender makes: a byte changed, put in, taken out; a field doubled, dropped or
    added; a value swapped for another kind; nesting; a name changed."""
    line = valid_line(rnd)
    message = json.loads(line)
    for _ in range(rnd.randint(1, 3)):
        what = rnd.randrange(9)
        if what == 0 and line:
            k = rnd.randrange(len(line))
            line = line[:k] + bytes([rnd.getrandbits(8)]) + line[k + 1:]
            continue
        if what == 1:
            k = rnd.randrange(len(line) + 1)
            line = line[:k] + bytes(rnd.getrandbits(8) for _ in range(rnd.randint(1, 4))) + line[k:]
            continue
        if what == 2 and len(line) > 1:
            k = rnd.randrange(len(line))
            line = line[:k] + line[k + 1:]
            continue
        if not message:                     # every field taken out already: nothing left to change
            break
        field = rnd.choice(sorted(message))
        if what == 3:
            message[field] = rnd.choice((None, True, 1.0, -1, 2**60, 'x', [], {}, [1, 2, 3], '../../etc/passwd',
                                         '$(reboot)', '192.0.2.20', 1e308, '\u0000'))
        elif what == 4:
            message.pop(field)
        elif what == 5:
            message[rnd.choice(('extra', 'key', 'path', 'cmd', 'url', 'press'))] = 'x'
        elif what == 6:
            message['name'] = rnd.choice(('hello', 'echo', 'map', 'ask', 'told', 'press', 'type', 'Beat', 'beat '))
        elif what == 7:
            message[field] = {'nested': [message.get(field)]}
        else:
            raw = json.dumps(message, separators=(',', ':'))
            line = (raw[:-1] + f',"{field}":{json.dumps(message[field])}' + '}\n').encode()     # a field twice
            continue
        line = (json.dumps(message, separators=(',', ':')) + '\n').encode()
    return line


class Line(unittest.TestCase):
    @forall(sampled(sorted(VALUES)), ints(0, 2 ** 31), runs=60)
    def test_every_builder_says_back_exactly_what_it_was_given(self, name, seed):
        import random
        rnd = random.Random(seed)
        for _ in range(40):
            values = VALUES[name](rnd)
            line = getattr(beat, name)(*values)
            self.assertLessEqual(len(line), MOST)
            self.assertEqual(line.count(b'\n'), 1)
            line.decode('ascii')
            told = beat.check(line)
            self.assertEqual(told, expected(name, values))
            believable(self, told)

    @forall(Gen(mutated), runs=1500)
    def test_whatever_arrives_ends_in_a_message_the_plan_names_or_refused(self, line):
        try:
            message = beat.from_leader(line)
        except beat.Refused as why:
            self.assertTrue(str(why))
            self.assertNotIn(line.decode('utf-8', 'replace').strip()[:30], str(why) if len(line) > 40 else '')
            return
        believable(self, message)

    @forall(bytes_(0, 300), runs=500)
    def test_noise_is_refused(self, noise):
        for line in (noise, noise + b'\n', b'{' + noise + b'}\n'):
            try:
                believable(self, beat.check(line))
            except beat.Refused:
                pass

    @forall(ints(0, 2 ** 31), runs=600)
    def test_no_string_a_player_believes_holds_a_path_a_command_or_an_address(self, seed):
        """Every string field of every message, each time a valid value with one character put in
        that no field may hold, and up to two more of any kind: so a field that came to let one
        through is met on every run. (A wholly hostile string is refused for its other characters
        first, so strings of that kind alone can miss a field that lets one character through,
        such as a version or a theme that let a '/' pass.)"""
        import random
        rnd = random.Random(seed)
        for name in sorted(n for n in STRING_FIELDS if STRING_FIELDS[n]):
            for field in sorted(STRING_FIELDS[name]):
                message = json.loads(getattr(beat, name)(*VALUES[name](rnd)))
                hostile = message[field]
                for n in range(1 + rnd.randint(0, 2)):
                    k = rnd.randint(0, len(hostile))
                    hostile = hostile[:k] + rnd.choice(NEVER_HELD if n == 0 else HOSTILE) + hostile[k:]
                message[field] = hostile
                line = (json.dumps(message, separators=(',', ':'), ensure_ascii=rnd.random() < 0.5) + '\n').encode()
                try:
                    told = beat.check(line)
                except beat.Refused:
                    continue
                self.assertTrue(ALPHABETS[STRING_FIELDS[name][field]].fullmatch(told[field]), (name, field, hostile))
                self.assertFalse((NEVER_IN_A_VERSION if field == 'version' else NEVER).search(told[field]),
                                 (name, field, hostile))

    @forall(sampled(sorted(VALUES)), lists(one_of(ints(-5, 2**54), floats(-1e9, 1e12, nan=True, inf=True), booleans(),
                                                  text(HOSTILE, 0, 45), lists(ints(-1, 300), max_size=4)),
                                           min_size=1, max_size=10), runs=1500)
    def test_a_builder_refuses_rather_than_write_what_a_player_would_refuse(self, name, values):
        count = len(beat.FIELDS[name])
        values = (values * count)[:count]
        try:
            line = getattr(beat, name)(*values)
        except beat.Refused:
            return
        self.assertLessEqual(len(line), MOST)
        believable(self, beat.check(line))

    @forall(lists(Gen(valid_line), min_size=1, max_size=12), lists(ints(1, 400), min_size=1, max_size=40), runs=400)
    def test_a_line_is_cut_the_same_however_its_bytes_arrive(self, lines, cuts):
        data = b''.join(lines)
        pieces, k = [], 0
        for size in cuts * (len(data) // max(1, sum(cuts)) + 1):
            if k >= len(data):
                break
            pieces.append(data[k:k + size])
            k += size
        if k < len(data):
            pieces.append(data[k:])
        cutter = beatlink._Lines()
        got = [line for piece in pieces for line in cutter.add(piece)]
        self.assertEqual(got, lines)
        self.assertEqual(bytes(cutter.held), b'')

    @forall(ints(1, 3000), bytes_(0, 40).filter(lambda b: b'\n' not in b), runs=200)
    def test_a_runaway_line_is_refused_before_the_rest_comes(self, step, start):
        cutter = beatlink._Lines()
        list(cutter.add(start))
        sent = len(start)
        with self.assertRaises(beat.Refused):
            while True:
                sent += step
                list(cutter.add(b'x' * step))
                self.assertLess(sent, MOST + 3000, 'kept taking a line past MOST')
        self.assertGreaterEqual(sent, MOST)             # not before MOST bytes had come
        self.assertLess(sent - step, MOST)              # and at the very piece that took it past

    @forall(sampled(sorted(VALUES)), ints(0, 2 ** 31), sampled(('extra', 'key', 'path', 'cmd', 'url', 'press', 'x')),
            runs=300)
    def test_a_field_too_many_is_refused(self, name, seed, extra):
        """believable() reads what check() rebuilt, so a check that dropped a field too many rather
        than refuse it would pass there."""
        import random
        message = json.loads(getattr(beat, name)(*VALUES[name](random.Random(seed))))
        message[extra] = 'x'
        with self.assertRaises(beat.Refused):
            beat.from_leader((json.dumps(message, separators=(',', ':')) + '\n').encode())


class Nesting(unittest.TestCase):
    def test_a_value_nested_too_deep_to_write_is_refused_by_the_builder(self):
        value = []
        for _ in range(100_000):
            value = [value]
        with self.assertRaises(beat.Refused):
            beat.fans(value)


class Limits(unittest.TestCase):
    def test_the_door_keeps_the_limits_the_docs_give(self):
        self.assertEqual((beat.MOST, beat.FAN_LEAST, beat.MINUTES_MOST, beat.TURN_MOST),
                         (MOST, FAN_LEAST, MINUTES_MOST, TURN_MOST))


ROW = re.compile(r'([0-9A-F]{4}-[0-9]{1,2}) ([a-z][a-z0-9]{0,7}) ([0-9]{1,3})'
                 r'(?: ([a-z][a-z0-9-]{0,11}) (out|in) ([0-9]{1,3}) (outer|inner)(?: (intake|exhaust))?)?', re.ASCII)


def row(rnd):
    parts = [GOOD['device'](rnd), _from(LOWER + DIGITS, LOWER, 7)(rnd), str(rnd.randint(0, 600))]
    if rnd.random() < 0.6:
        parts += [GOOD['place'](rnd), rnd.choice(('out', 'in')), str(rnd.randint(0, 400)), rnd.choice(('outer', 'inner'))]
        if rnd.random() < 0.5:
            parts.append(rnd.choice(('intake', 'exhaust')))
    out = ' '.join(parts)
    if rnd.random() < 0.3:
        k = rnd.randrange(len(out) + 1)
        out = out[:k] + rnd.choice(HOSTILE) + out[k:]
    return out


class Map(unittest.TestCase):
    @forall(Gen(row), runs=1500)
    def test_a_map_row_is_one_of_its_two_shapes(self, text_row):
        written = ROW.fullmatch(text_row)
        try:
            name, kind, lights, place, facing, turn, layer, air = beat.device(text_row)
        except beat.Refused:
            self.assertTrue(written is None or int(written.group(3)) > beat.LIGHTS_MOST
                            or (written.group(6) is not None and int(written.group(6)) > 359), text_row)
            return
        self.assertIsNotNone(written, text_row)
        self.assertLessEqual(lights, beat.LIGHTS_MOST)
        self.assertTrue(turn is None or 0 <= turn <= 359)
        for part in (name, kind, place or '', facing or '', layer or '', air or ''):
            self.assertFalse(NEVER.search(part), text_row)

    @forall(lists(Gen(row), max_size=70), runs=300)
    def test_a_written_map_is_taken_whole_or_not_at_all(self, rows):
        try:
            told = beat.told('', rows)
        except beat.Refused:
            return
        self.assertLessEqual(len(rows), beat.DEVICES_MOST)
        names = [d[0] for d in told['devices']]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(told['devices']), len(rows))


def order(rnd):
    name = rnd.choice(sorted(map_order.ORDERS))
    values = VALUES[name](rnd)
    # a slave's number, or this PC itself (map_order.THIS_PC)
    out = {'machine': rnd.choice((*map_order.MACHINES, map_order.THIS_PC)), 'order': name}
    out.update(zip(map_order.ORDERS[name], values))
    return out


def spoilt(rnd):
    value = order(rnd)
    for _ in range(rnd.randint(0, 2)):
        field = rnd.choice(sorted(value))
        what = rnd.randrange(4)
        if what == 0:
            value[field] = rnd.choice((None, 0, '9', '0', '192.0.2.5', '/etc', 'AB12-3; rm', [], {}, 1.5, True, 'own', 'Own', 'own ', ['own']))
        elif what == 1:
            value.pop(field)
        elif what == 2:
            value[rnd.choice(('address', 'colour', 'frame', 'file', 'key'))] = 'x'
        else:
            value['order'] = rnd.choice(('size', 'hello', 'beat', 'map', 'ask', 'press'))
    return value


class Orders(unittest.TestCase):
    @forall(Gen(order), runs=800)
    def test_an_order_is_rebuilt_from_scratch_and_once_is_enough(self, value):
        rebuilt = map_order.check(value)
        self.assertEqual(map_order.check(rebuilt), rebuilt)
        self.assertEqual(map_order.parse(json.dumps(rebuilt).encode()), rebuilt)
        self.assertEqual(set(rebuilt), {'machine', 'order', *map_order.ORDERS[rebuilt['order']]})
        self.assertEqual(map_order.values(rebuilt), tuple(rebuilt[f] for f in map_order.ORDERS[rebuilt['order']]))

    @forall(Gen(spoilt), runs=1500)
    def test_a_spoilt_order_is_refused_or_comes_out_clean(self, value):
        raw = json.dumps(value).encode()
        try:
            rebuilt = map_order.parse(raw)
        except ValueError:
            return
        self.assertIn(rebuilt['machine'], (*map_order.MACHINES, map_order.THIS_PC))       # a slave's number or this PC itself, and nothing near either
        self.assertIn(rebuilt['order'], map_order.ORDERS)          # the viewer's own 'size' only with own=True
        self.assertEqual(set(rebuilt), {'machine', 'order', *map_order.ORDERS[rebuilt['order']]})
        for field, item in rebuilt.items():
            if type(item) is str and field != 'machine':
                self.assertFalse(NEVER.search(item), (field, item))

    @forall(bytes_(0, 300), runs=600)
    def test_any_body_is_an_order_or_a_value_error(self, raw):
        for body in (raw, b'{' + raw + b'}'):
            try:
                rebuilt = map_order.parse(body)
            except ValueError:
                continue
            self.assertEqual(map_order.check(rebuilt), rebuilt)


PRESS = one_of(sampled(sorted(deck_press.KEYS)).map(lambda key: {'key': key}),
               tuples(sampled(deck_press.DIALS), ints(-deck_press.TURN, deck_press.TURN).filter(bool))
               .map(lambda pair: {'dial': pair[0], 'turn': pair[1]}),
               sampled(deck_press.DIALS).map(lambda dial: {'dial': dial, 'press': True}))
FOREIGN = one_of(sampled(('theme:ember', 'warp:open', 'pad:7', 'numpad:5', 'shortcut:terminal', 'app:claude',
                          'monitor', 'screen', 'key:4', '4', 'theme:../ember', 'THEME:EMBER')).map(lambda k: {'key': k}),
                 ints(-20, 20).map(lambda n: {'dial': 'left', 'turn': n}),
                 sampled((False, 1, 'true', None)).map(lambda p: {'dial': 'right', 'press': p}),
                 Gen(lambda rnd: {'key': 'theme:ember', 'extra': 1}),
                 Gen(lambda rnd: {'dial': 'middle', 'turn': 1}))


class DrawnDeck(unittest.TestCase):
    @forall(one_of(PRESS, FOREIGN), runs=1000)
    def test_a_drawn_press_is_one_of_three_shapes(self, press):
        try:
            checked = deck_press.parse(json.dumps(press).encode())
        except ValueError:
            return
        if 'key' in checked:
            self.assertEqual(set(checked), {'key'})
            self.assertIn(checked['key'], deck_press.KEYS)
            self.assertRegex(checked['key'], r'^(theme|themes|warp):[a-z]+$')
        elif 'press' in checked:
            self.assertEqual(checked, {'dial': checked['dial'], 'press': True})
            self.assertIn(checked['dial'], deck_press.DIALS)
        else:
            self.assertEqual(set(checked), {'dial', 'turn'})
            self.assertTrue(0 < abs(checked['turn']) <= deck_press.TURN)


class Typed:
    def __init__(self):
        self.taps, self.wakes = [], 0

    def tap(self, char):
        self.taps.append(char)
        return True

    def wake(self):
        self.wakes += 1
        return True

    def ready(self, now=None):
        return True


STEPS = one_of(
    tuples(sampled(('real',)), ints(0, 11), booleans()),                     # a real key, down or up
    tuples(sampled(('real-pad',)), ints(0, 0), booleans()),                  # the real number pad key, often
    tuples(sampled(('real-dial',)), ints(0, 1), ints(-3, 3)),
    tuples(sampled(('remote',)), PRESS, ints(0, 0)),
    tuples(sampled(('drawn',)), ints(0, 0), ints(0, 0)),                     # the deck has drawn what is on it
    tuples(sampled(('wait',)), floats(0, 1.2), ints(0, 0)))


class Typing(unittest.TestCase):
    """The deck's controls with every way out replaced by a recorder (no real
    launcher, monitor, screen saver or typist is ever reached), run through random
    mixes of the real deck's presses and the drawn deck's."""

    @forall(lists(STEPS, min_size=1, max_size=60), runs=400)
    def test_only_the_real_deck_types_only_digits_and_the_drawn_deck_never_launches(self, steps):
        now = [1000.0]
        # a Controls warms its gauges' pictures on a thread of its own (about 0.6 s of CPU);
        # hundreds of tries would leave hundreds of them loading the cores under the tests
        # that come after (the line's own timing tests failed so), so this one does not
        with mock.patch.object(controlsmod.time, 'monotonic', lambda: now[0]), \
                mock.patch.object(controlsmod, 'Dashboard', lambda telemetry: gauges.Dashboard(telemetry, warm=False)), \
                contextlib.redirect_stdout(io.StringIO()):
            ctl = Controls(State(None), mock.Mock(), launchers=LAUNCHERS)
            ctl.shortcuts, ctl.monitor, ctl.screensaver = mock.Mock(), mock.Mock(on=True), mock.Mock(on=False)
            ctl.typer = Typed()
            for kind, a, b in steps:
                before_page, before_warp, main = ctl.pad.page, ctl.warp.page, ctl.main_shown
                drawn = ctl.pad_shown == ctl.pad.since
                taps, launches = len(ctl.typer.taps), len(ctl.shortcuts.press.mock_calls)
                desk = len(ctl.monitor.press.mock_calls) + len(ctl.screensaver.press.mock_calls)
                if kind in ('real', 'real-pad'):
                    ctl.on_event(('key', a, b))
                elif kind == 'real-dial':
                    ctl.on_event(('rotate', a, b))
                elif kind == 'remote':
                    ctl.remote(a)
                elif kind == 'drawn':           # the deck has drawn the page that is on (engine.Deck.send)
                    if ctl.pad.page:
                        ctl.pad_shown = ctl.pad.since
                    elif not ctl.warp.page:
                        ctl.main_shown = True
                else:
                    now[0] += a
                typed = ctl.typer.taps[taps:]
                launched = ctl.shortcuts.press.mock_calls[launches:]
                if typed:
                    self.assertIn(kind, ('real', 'real-pad'), steps)
                    self.assertTrue(b and before_page and drawn, steps)
                    self.assertEqual(typed, [numpad.CHARS[a]])
                    self.assertIn(typed[0], numpad.TYPED)
                if launched:
                    self.assertEqual(kind, 'real', steps)
                    self.assertTrue(b and a in LAUNCHERS and not before_page and not before_warp and main, steps)
                if len(ctl.monitor.press.mock_calls) + len(ctl.screensaver.press.mock_calls) > desk:
                    self.assertEqual(kind, 'real', steps)       # the drawn deck has no monitor or screen saver key
                    self.assertTrue(b and a in (controlsmod.MONITOR_KEY, controlsmod.SCREEN_KEY)
                                    and not before_page and not before_warp and main, steps)
                if kind == 'remote':
                    self.assertFalse(ctl.pad.page and not before_page, 'the drawn deck opened the number pad')
            self.assertTrue(all(c in numpad.TYPED for c in ctl.typer.taps))


if __name__ == '__main__':
    unittest.main()
