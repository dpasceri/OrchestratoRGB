"""A graphics card's lights, on Windows: one colour for each of its lit parts.

The card this is written for is a Gigabyte AORUS Radeon RX 9070 XT ELITE (docs/windows/card.md). Its lights are
not a row of lights: a small controller on the card's own I2C line holds one colour for
each lit part (a "zone"), and takes words of eight bytes that set a zone's way of
lighting and its colour. AMD's own library, which the card's driver brings, carries the
words to that line.

- words(colours) is what sets every zone to a still colour of ours: two words a zone,
  the first naming the zone and the still way of lighting at full brightness, the second
  its colour. The first two zones' colours travel in one word together, the third's in
  one of its own, any further zone's in a plain one with the zone's number.
- Before anything is set, the controller is asked whether it is there: one word, and
  four bytes read back (PROBE, answers()). It is looked for at the addresses it is known
  to be at on this model, and at no other.
- **Nothing here ever tells the card to keep what it was sent.** The colour the owner
  saved in the card's own memory stays there; what is set from here is gone with the
  card's power.

words(), answers() and Lights are plain and tested on any PC, with a made-up line. Line is
the Windows way: AMD's library loaded by its whole path under System32 (never by its name
alone, so a file of that name lying beside a program is not picked up), the card found
among its adapters, and its call for one I2C transfer. Nothing is started by importing
this file.
"""
ADDRESSES = (0x73, 0x75)            # where this model's controller is known to answer; no other is tried
# The card's lit parts, in the controller's order, as seen by eye on a real card (docs/windows/card.md, "Its lights,
# tried"). Each is one colour of ours: a fan is not a row of lights that can be lit one by one.
PARTS = ('the fan nearest the HDMI port', 'the middle fan', 'the far fan', 'the logo on the top edge', 'the logo on the backside')
ZONES = len(PARTS)
# The card in a machine's map, as one more row of lights beside the hubs' rows: a name of the map's kind (the four
# letters of the card's PCI device id, and 1), its kind, and a light for each part.
MAP_ROW = ('7550-1', 'aorus', ZONES)
PROBE = bytes((0xAB, 0, 0, 0, 0, 0, 0, 0))
MODE, COLOUR, FIRST_TWO, THIRD = 0x88, 0x40, 0xB0, 0xB1
STILL, FULL = 0x01, 0x63
LIBRARY = r'C:\Windows\System32\atiadlxx.dll'
READ, WRITE = 1, 2                  # the library's two kinds of transfer (ADL_DL_I2C_ACTIONREAD, ADL_DL_I2C_ACTIONWRITE)
I2C_LINE, I2C_SPEED = 1, 100        # the card's line the controller is on, and the line's speed in kHz
LATER = (0.0, 0.005, 0.02, 0.05)    # Line.write: when a word is offered, and offered again if it was refused (seconds' wait before each)


def answers(read):
    """Whether four bytes read back after PROBE are the controller's answer: its first
    byte the probe's, and not a line that only says back what it was told."""
    read = bytes(read)
    return len(read) == 4 and read[0] == 0xAB and read[1:] != b'\xab\xab\xab'


def words(colours):
    """The words that set every zone to a still colour: `colours` is one (r, g, b) for
    each zone, at least three and at most eight."""
    colours = [tuple(colour) for colour in colours]
    if not 3 <= len(colours) <= 8 or any(len(colour) != 3 or any(type(part) is not int or not 0 <= part <= 255 for part in colour)
                                           for colour in colours):
        raise ValueError('a colour for each zone, three to eight of them, each (r, g, b) from 0 to 255')
    out = []
    for zone, colour in enumerate(colours):
        out.append(bytes((MODE, STILL, 0x00, FULL, 0x00, zone + 1, 0x00, 0x00)))
        if zone < 2:
            out.append(bytes((FIRST_TWO, STILL, *colours[0], *colours[1])))
        elif zone == 2:
            out.append(bytes((THIRD, STILL, *colour, 0x00, 0x00, 0x00)))
        else:
            out.append(bytes((COLOUR, *colour, zone + 1, 0x00, 0x00, 0x00)))
    return out


def colour_words(colours):
    """The words that change the colours alone, for zones that already stand on the
    still way of lighting (words() put them there): the first two zones' in one word,
    the third's in one, each further zone's in its own. Measured on a real card:
    all five parts change 160 times a second this way, against 66 with
    every word of words()."""
    words(colours)              # the same check of what it is handed
    colours = [tuple(colour) for colour in colours]
    return ([bytes((FIRST_TWO, STILL, *colours[0], *colours[1])), bytes((THIRD, STILL, *colours[2], 0x00, 0x00, 0x00))]
            + [bytes((COLOUR, *colour, zone + 1, 0x00, 0x00, 0x00)) for zone, colour in enumerate(colours) if zone > 2])


class Lights:
    """The card's lights over a line: anything with write(address, bytes) and
    read(address, count). Lights(line) looks for the controller (OSError when it does
    not answer at a known address); set() gives every zone the still way of lighting
    and its colour; colour() changes the colours alone, and is what a moving picture
    calls."""

    def __init__(self, line, addresses=ADDRESSES, zones=ZONES):
        self.line, self.zones, self.address = line, zones, None
        for address in addresses:
            try:
                line.write(address, PROBE)
                if answers(line.read(address, 4)):
                    self.address = address
                    break
            except OSError:
                continue
        if self.address is None:
            raise OSError("the card's light controller did not answer at " + ' or '.join(f'0x{address:02X}' for address in addresses))

    def set(self, colours):
        """Every zone a still colour: one (r, g, b) for all of them, or one for each."""
        colours = list(colours)
        if len(colours) == 3 and all(type(part) is int for part in colours):
            colours = [tuple(colours)] * self.zones
        if len(colours) != self.zones:
            raise ValueError(f'{self.zones} zones: one colour for all, or one for each')
        for word in words(colours):
            self.line.write(self.address, word)
        self._still = True

    def colour(self, colours):
        """Every zone's colour, the zones standing still as set() left them: the colour
        words alone. The first call sets the still way of lighting as well."""
        if not getattr(self, '_still', False):
            return self.set(colours)
        colours = list(colours)
        if len(colours) == 3 and all(type(part) is int for part in colours):
            colours = [tuple(colours)] * self.zones
        if len(colours) != self.zones:
            raise ValueError(f'{self.zones} zones: one colour for all, or one for each')
        for word in colour_words(colours):
            self.line.write(self.address, word)


class Line:
    """The Windows way to the card's I2C line, through AMD's library. Line() finds the
    card (OSError when the library or an AMD card is not there)."""

    def __init__(self, library=LIBRARY):
        import ctypes

        class Adapter(ctypes.Structure):
            _fields_ = [('size', ctypes.c_int), ('index', ctypes.c_int), ('udid', ctypes.c_char * 256),
                        ('bus', ctypes.c_int), ('device', ctypes.c_int), ('function', ctypes.c_int), ('vendor', ctypes.c_int),
                        ('name', ctypes.c_char * 256), ('display', ctypes.c_char * 256), ('present', ctypes.c_int),
                        ('exist', ctypes.c_int), ('driver', ctypes.c_char * 256), ('driver_more', ctypes.c_char * 256),
                        ('pnp', ctypes.c_char * 256), ('os_display', ctypes.c_int)]

        class Transfer(ctypes.Structure):
            _fields_ = [('size', ctypes.c_int), ('line', ctypes.c_int), ('address', ctypes.c_int), ('offset', ctypes.c_int),
                        ('action', ctypes.c_int), ('speed', ctypes.c_int), ('count', ctypes.c_int), ('data', ctypes.c_void_p)]

        self._ctypes, self._Transfer = ctypes, Transfer
        self._dll = ctypes.WinDLL(library)
        self._kept = []
        self._alloc = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_int)(self._give)
        self._context = ctypes.c_void_p()
        self._ask('ADL2_Main_Control_Create', self._alloc, 1, ctypes.byref(self._context), context=False)
        count = ctypes.c_int()
        self._ask('ADL2_Adapter_NumberOfAdapters_Get', ctypes.byref(count))
        adapters = (Adapter * count.value)()
        self._ask('ADL2_Adapter_AdapterInfo_Get', adapters, ctypes.sizeof(adapters))
        cards = [adapter.index for adapter in adapters if adapter.present and b'VEN_1002' in adapter.udid]
        if not cards:
            raise OSError('no AMD card is among the adapters')
        self.index = cards[0]               # the library lists a card once for each of its outputs; any of them is the card

    def _give(self, size):
        self._kept.append(self._ctypes.create_string_buffer(size))
        return self._ctypes.addressof(self._kept[-1])

    def _ask(self, name, *args, context=True):
        answer = getattr(self._dll, name)(*((self._context,) if context else ()), *args)
        if answer not in (0, 1):            # the library's "ok" and "ok, with a word of warning"
            raise OSError(f'{name} said {answer}')

    def _transfer(self, address, action, buffer, count):
        ctypes = self._ctypes
        asked = self._Transfer(ctypes.sizeof(self._Transfer), I2C_LINE, address << 1, 0, action, I2C_SPEED, count,
                               ctypes.cast(buffer, ctypes.c_void_p))
        self._ask('ADL2_Display_WriteAndReadI2C', self.index, ctypes.byref(asked))

    def write(self, address, data):
        """One word to the line. A refused word is offered again, a little later each time: on a real card
        the first word straight after the probe's answer was read was refused once
        (the library said -1) and taken 20 ms later, every time; words that follow a word were never refused.
        The word itself is not changed, and it goes nowhere but the address named."""
        import time
        data = bytes(data)
        for wait in LATER:
            time.sleep(wait)
            try:
                self._transfer(address, WRITE, self._ctypes.create_string_buffer(data, len(data)), len(data))
                return
            except OSError as error:
                refused = error
        raise refused

    def read(self, address, count):
        buffer = self._ctypes.create_string_buffer(count)
        self._transfer(address, READ, buffer, count)
        return buffer.raw
