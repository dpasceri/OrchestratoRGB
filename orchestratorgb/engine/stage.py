"""The twelve fans' hub, between the engine that paints it and the keeper that holds it.

The stage is linkmap.py: twelve iCUE LINK fans on one hub, 328 lights, which the three
kept themes were written for (the part `twelve-fans`, parts.py). The engine draws every
frame of it (engine.run). The hub itself is the keeper's (keeper.py), as every hub this
project drives is: it takes the hub, hands it back on every way out, takes it again
after a fault and keeps the fans safe. A Stage is where the two meet, one object the app
makes and hands to both (app.py):

    the engine      poll(now): whether the hub is held, and so whether a frame is worth
                    packing. send(payload): this frame's 328 lights, three bytes each in
                    the hub's own order, left for the keeper with the Time Warp the frame
                    asks (the engine's timewarp.Link, `warp`). The newest frame wins and
                    none waits in a queue. `connections` counts the times the hub was
                    taken, `client` is the hub's name while it is held, `reason` says in
                    words why it is not. close(): the engine has stopped.
    the keeper      fits(found): whether what a hub lists is this stage. taken(...) once
                    it has the hub, lost(why) whenever it has not. take(seconds): the
                    newest frame, as (the colours, the Time Warp asked with them, when
                    the engine left it). lit(...): the hub's answer to a frame. due() and
                    answered(): the Time Warp to set behind that frame, and what the hub
                    said. fans(...): the speeds the hub took. read(...): its readings.
    the readings    `heard`, when the app has put one there (psu.Heard), is told what was
                    taken and lost and every reading, for the API. `watts` says whether a
                    power supply behind the hub is to be asked too. `timed`, when given,
                    is told when the engine left a frame and when the hub had all of it
                    (sync_probe.HubLatency.answered). frames() gives how many frames the
                    hub acknowledged since it was last asked.

The order of the lights is the hub's own: its lit devices by rising channel, each
device's lights as the hub counts them (linkhub.layout). linkmap's strand is that order
(LIGHTS below; tests/test_stage.py holds the two together), so a frame goes to the hub
as the engine packed it, byte for byte.

Loads anywhere: Python's own library and linkmap.py.
"""
import logging
import threading
import time

from ..devices import linkhub
from ..map.linkmap import FAN_LEDS, STRAND_LEN, STRAND_ORDER

LOG = logging.getLogger(__name__)
# The stage's lit devices as a hub lists them: (channel, how many lights), by rising channel.
LIGHTS = tuple((ch, len(FAN_LEDS[ch])) for ch in STRAND_ORDER)
assert list(STRAND_ORDER) == sorted(STRAND_ORDER) and sum(count for _, count in LIGHTS) == STRAND_LEN
NOT_YET = "the app's keeper has not taken the fans' hub yet"


class Stage:
    def __init__(self, lights=LIGHTS, clock=time.monotonic, timed=None):
        self.lights = tuple(lights)
        self.clock, self.timed = clock, timed
        self.heard = None               # psu.Heard, where the app keeps the hub's readings for the API
        self.watts = False              # whether a power supply behind the hub is asked for its volts and amps
        self.warp = None                # the engine's timewarp.Link, put here by engine.run
        self.opening = None             # engine.run joins a device's opener before it closes it: this has none
        self.client = None              # the hub by its serial's two ends while it is held, else None
        self.connections = 0            # how often the hub was taken
        self.reason = NOT_YET           # why the hub is not held, in words; None while it is
        self.firmware = None            # what the hub said of itself as it was taken
        self.devices = ()               # ... and of what is plugged in (linkhub.Device)
        self.sent = None                # {channel: percent}: the speeds the hub last took, None before any
        self.loud = None                # why those are not this PC's own numbers, in words, or None
        self.closed = False             # the engine has stopped
        self._newest = linkhub.Newest()
        self._lock = threading.Lock()
        self._acknowledged = 0
        self._said = None

    # The engine's side.

    def poll(self, now=None):
        return self.client is not None

    def send(self, payload):
        warp = self.warp
        self._newest.put((payload, warp.wanted if warp is not None else {}, self.clock()))

    def close(self, restore=True):
        """The engine has stopped: no frame comes any more. The hub is handed back by
        the keeper, which stops with the app."""
        self.closed = True

    # The keeper's side.

    def fits(self, found):
        """None when what a hub lists (linkhub.Device) is this stage, lit device for
        lit device; else what differs, in words."""
        listed = {device.channel: device.lights for device in found if device.lights}
        wanted = dict(self.lights)
        if listed == wanted:
            return None
        differs = [f'channel {ch} has ' + (f'{listed[ch]} lights where the stage has {wanted[ch]}' if ch in listed and ch in wanted
                                           else f'{listed[ch]} lights and the stage has none there' if ch in listed
                                           else f'nothing lit where the stage has {wanted[ch]} lights')
                   for ch in sorted(set(listed) | set(wanted)) if listed.get(ch) != wanted.get(ch)]
        return '; '.join(differs[:3]) + (f'; and {len(differs) - 3} more' if len(differs) > 3 else '')

    def taken(self, serial, found, firmware=None, warp_out=False):
        """The keeper holds the stage's hub. `warp_out`: it took every fan out of Time
        Warp as it did, and the hub answered."""
        with self._lock:
            self.firmware, self.devices = firmware, tuple(found)
            self.sent = self.loud = None
            self._acknowledged = 0
            while self._newest.take(0) is not None:     # a frame left for a hub that went is not this one's
                pass
            self.connections += 1
            if warp_out and self.warp is not None:
                self.warp.known(self.connections)
            self.reason, self.client = None, linkhub.short(serial)
        if self.heard is not None:
            self.heard.taken(self.client, found)
        self._say(None)

    def lost(self, why):
        """The keeper does not hold the stage's hub (any more), and why, in words."""
        with self._lock:
            self.client, self.reason = None, str(why)
        if self.heard is not None:
            self.heard.lost(self.reason)
        self._say(self.reason)

    def _say(self, why):
        """Into the app's own log: once that the fans are lit, and once each reason they are not."""
        if why != self._said:
            self._said = why
            if why is None:
                LOG.info("the twelve fans' hub %s is held by the app: %d lights, lit by the engine", self.client, STRAND_LEN)
            else:
                LOG.warning('the twelve fans are not lit: %s', why)

    def take(self, seconds):
        """The engine's newest frame: (its colours, the Time Warp asked with it, when
        the engine left it), or None when none came in `seconds`."""
        return self._newest.take(seconds)

    def lit(self, left, acknowledged, now):
        """The hub's answer to the last packet of the frame the engine left at `left`."""
        if acknowledged:
            with self._lock:
                self._acknowledged += 1
            if self.timed is not None:
                self.timed(left, now)

    def due(self, asked, now):
        """The Time Warp to set on the hub behind a frame that asked `asked`:
        [(fan, setting or None for out)], empty when nothing is to be set."""
        return self.warp.due(asked, self.connections, now) if self.warp is not None else []

    def answered(self, due, problem, now):
        if self.warp is not None:
            self.warp.answered(due, self.connections, problem, now)

    def fans(self, sent, loud=None):
        """The speeds the hub took, {channel: percent}; `loud`: why they are not this
        PC's own numbers (a reading is missing), or None."""
        self.sent, self.loud = dict(sent), loud

    def read(self, tables, now):
        """A reading of the hub's, as linkhub.Reading gives its tables."""
        if self.heard is not None:
            self.heard.read(tables, now)

    # For whoever tells the API.

    def frames(self):
        """How many frames the hub acknowledged since this was last asked."""
        with self._lock:
            count, self._acknowledged = self._acknowledged, 0
        return count

    @property
    def overtaken(self):
        """Frames a newer one took the place of before the hub could be sent them."""
        return self._newest.overtaken
