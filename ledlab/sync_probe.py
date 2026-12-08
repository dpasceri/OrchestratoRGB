"""How long a fan frame takes from being computed to the hub having all of it.

The engine notes when it computed each fan frame and when it left it for the hub's
holder (sent); the holder (keeper.Keeper.play, through stage.Stage) notes when the hub
answered the last packet of a frame, and which frame that was by when the engine left
it (answered). Both use time.monotonic(), so one subtraction gives the latency through
the app's own thread for the hub and USB, on the real hardware. The newest frame wins,
so a frame a newer one replaced has no answer and no sample.
"""
from bisect import bisect_left
from collections import deque
import threading


class HubLatency:
    def __init__(self, keep=1024):
        self.lock = threading.Lock()
        self.sends = deque(maxlen=keep)       # (sent, computed), in order
        self.samples = deque(maxlen=keep)     # computed -> last packet's reply, seconds

    def sent(self, computed, sent):
        with self.lock:
            self.sends.append((sent, computed))

    def answered(self, left, at):
        """The hub answered, at `at`, the last packet of the frame the engine left at
        `left`: the first frame noted as sent at or after that moment (the engine
        notes a frame just after it has left it)."""
        with self.lock:
            # bisect straight on the deque: a copy of all 1024 sends for every frame cost more
            i = bisect_left(self.sends, (left, float('-inf')))
            if i < len(self.sends):
                self.samples.append(at - self.sends[i][1])

    def summary(self):
        """{'n', 'p50', 'p90', 'max'} in ms over the kept samples, or None."""
        with self.lock:
            values = sorted(self.samples)
        if not values:
            return None
        pick = lambda p: round(values[min(len(values) - 1, int(p * len(values)))] * 1e3, 2)
        return {'n': len(values), 'p50': pick(0.5), 'p90': pick(0.9), 'max': round(values[-1] * 1e3, 2)}
