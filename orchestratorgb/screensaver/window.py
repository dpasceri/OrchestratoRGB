"""The full-screen surface: the monitor's own pixels, HDR when the desktop offers it.

The window asks the desktop three things a toolkit would hide: which card it
draws on (so the picture is made on that card and never copied between cards),
what the monitor can show (its colour signal and brightest light), and when each
frame really reached the screen. Frames are buffers this program drew, handed
over as they are.
"""
import mmap
import os
import struct
import time

from . import wl

# wp_color_manager_v1 names (the staging protocol's enums)
PRIMARIES = {1: 'srgb', 6: 'bt2020', 8: 'dci_p3', 9: 'display_p3'}
TRANSFERS = {2: 'gamma22', 5: 'ext_linear', 9: 'srgb', 10: 'ext_srgb', 11: 'st2084_pq', 13: 'hlg'}
BT2020, PQ, PERCEPTUAL, FEATURE_PARAMETRIC = 6, 11, 0, 1
KEY_ESC, FULLSCREEN = 1, 2
BTN_LEFT = 0x110                   # the left mouse button, as the kernel numbers it (the keys list carries it too)
ZERO_COPY = 8                                    # presentation flag: shown without a compositor copy
STALE_S = 3.0                                    # a frame the desktop has not asked after for this long
REST_AFTER_S = 1.0                               # no frame has reached the screen for this long: nobody sees the picture
REST_EVERY_S = 1.0                               # ... so only one frame goes out in this long, to notice the screen coming back
# The hold (`Window.hold`): 'off' not wanted; 'absent' the desktop has no such door; 'waiting' wanted, and the
# window has not been given the keyboard yet; 'asked' the desktop has not said yes (its question to the owner
# may be on the screen, or was once answered Deny: it says nothing of a Deny, the window just never holds);
# 'held'; 'released' the desktop took it back (Super+Esc).
HELD = 'held'
PERSISTENT = 2                                   # a pin on the pointer that the desktop sets again whenever the window has the keyboard back


class NoScreen(Exception):
    """The desktop has no monitor right now: a sleeping monitor drops off its socket
    and the compositor then offers no output at all."""


class Slot:
    def __init__(self, target, buffer):
        self.target, self.buffer, self.busy = target, buffer, False


class Window:
    """With `hold` the window asks the desktop for its shortcuts: while it has the keyboard, the window
    switcher, the overview and every other shortcut of the desktop come here as plain keys, and are
    dropped, so no key leads out of the picture and none reaches a window under it. Esc does not
    close a window that holds. The desktop asks its owner once whether this window may (Allow or
    Deny) and keeps one way out that no window can take: Super+Esc gives the shortcuts back.

    While it holds, the pointer is pinned as well (`_pin_pointer`): the mouse moves nothing, and the
    pointer is where it was left when the picture ends."""
    focused, hold = False, 'off'           # the keyboard is on this window; how the hold stands (the words above HELD)
    pointer_held = False                   # the desktop is keeping the pointer where it was

    def __init__(self, title='RGB screen saver', app_id='rgb-screensaver', want_hdr=True, hold=False):
        self.closed, self.reason = False, ''
        self.keys = []                     # keys and mouse buttons pressed since they were last read (Linux codes): show.py's compare
        d = self.d = wl.Display()
        if not d.globals.get('wl_output'):
            d.close()
            raise NoScreen("no monitor is awake")
        self.compositor = d.bind('wl_compositor', 6)
        self.shell = d.bind('xdg_wm_base', 6)
        self.dmabuf = d.bind('zwp_linux_dmabuf_v1', 4)
        self.viewporter = d.bind('wp_viewporter', 1)
        self.presentation = d.bind('wp_presentation', 2)
        self.colors = d.bind('wp_color_manager_v1', 2) if want_hdr else None
        scales = d.bind('wp_fractional_scale_manager_v1', 1)
        self._holder = d.bind('zwp_keyboard_shortcuts_inhibit_manager_v1', 1) if hold else None
        self.hold = 'off' if not hold else 'waiting' if self._holder else 'absent'
        forward = d.bind('gtk_shell1', 1) if self._holder else None     # the desktop's door for a window that asks to come forward
        self._pins = d.bind('zwp_pointer_constraints_v1', 1) if self._holder else None
        self._pin = None                   # the pin on the pointer, while the window holds
        if not (self.compositor and self.shell and self.dmabuf and self.viewporter):
            raise RuntimeError("this desktop lacks a protocol the screen saver needs "
                               "(wl_compositor, xdg_wm_base, linux-dmabuf, viewporter)")
        self.shell.handlers['ping'] = self.shell.pong

        self.outputs = []                        # [{'proxy', 'mode': (w, h, mHz)}]
        index = 0
        while (output := d.bind('wl_output', 4, index)) is not None:
            entry = {'proxy': output, 'mode': None}
            output.handlers['mode'] = lambda flags, w, h, refresh, e=entry: \
                e.update(mode=(w, h, refresh)) if flags & 1 else None
            self.outputs.append(entry)
            index += 1

        self.supported = {'features': set(), 'transfers': set(), 'primaries': set()}
        if self.colors:
            self.colors.handlers.update(supported_feature=self.supported['features'].add,
                                        supported_tf_named=self.supported['transfers'].add,
                                        supported_primaries_named=self.supported['primaries'].add)

        self.formats, self.card = {}, None       # fourcc -> modifiers; the compositor's card
        self._feedback()

        seat = d.bind('wl_seat', 7)
        if seat:
            seat.handlers['capabilities'] = lambda caps, s=seat: self._inputs(s, caps)

        self.surface = self.compositor.create_surface()
        self._forward = forward.get_gtk_surface(self.surface) if forward else None
        self.xdg = self.shell.get_xdg_surface(self.surface)
        self.top = self.xdg.get_toplevel()
        self.top.set_title(title)
        self.top.set_app_id(app_id)
        self.top.set_fullscreen(None)
        self._logical, self._configured = (0, 0), False
        self.top.handlers['configure'] = self._configure
        self.top.handlers['close'] = lambda: self.close("the desktop closed the window")
        self.xdg.handlers['configure'] = self._acknowledge
        self.scale = None
        if scales:
            scales.get_fractional_scale(self.surface).handlers['preferred_scale'] = \
                lambda n: setattr(self, 'scale', n / 120)
        self.surface.commit()
        d.roundtrip()
        deadline = time.monotonic() + 3
        while not (self._configured and self._logical[0]) and time.monotonic() < deadline:
            d.dispatch(0.1)
        d.roundtrip()

        modes = [o['mode'] for o in self.outputs if o['mode']]
        lw, lh = self._logical
        if self.scale and lw:
            self.width, self.height = round(lw * self.scale), round(lh * self.scale)
            near = [m for m in modes if abs(m[0] - self.width) <= 2 and abs(m[1] - self.height) <= 2]
            if near:                              # snap to the real mode: one buffer pixel per screen pixel
                self.width, self.height = near[0][:2]
        elif modes:
            self.width, self.height = modes[0][:2]
        else:
            self.width, self.height = lw, lh
        if not lw:
            self._logical = (self.width, self.height)
        if not (self.width and self.height):
            d.close()
            raise NoScreen("the desktop gave the window no size")
        self._fixed = self._logical               # a later change of size ends the show
        self.refresh_hz = next((m[2] / 1000 for m in modes if m[:2] == (self.width, self.height)), 60.0)

        self.viewport = self.viewporter.get_viewport(self.surface)
        self.viewport.set_destination(*self._logical)
        region = self.compositor.create_region()
        region.add(0, 0, *self._logical)
        self.surface.set_opaque_region(region)
        region.destroy()

        self.hdr, self.monitor = False, {}
        if self.colors:
            self._describe_colors()
        self.slots, self._callback_due, self._asked = [], False, 0.0
        self.shown = []                           # (seconds, refresh seconds, flags) of presented frames
        self.discarded = 0
        self._unseen_since = None                 # when the oldest frame not known to have reached the screen was handed over

    # --- setup pieces ---------------------------------------------------------
    def _feedback(self):
        table, state = [], {'device': None, 'formats': [], 'flags': 0}
        feedback = self.dmabuf.get_default_feedback()
        done = []

        def format_table(fd, size):
            with mmap.mmap(fd, size, mmap.MAP_PRIVATE, mmap.PROT_READ) as shared:
                table[:] = [struct.unpack_from('<IxxxxQ', shared, i) for i in range(0, size, 16)]
            os.close(fd)

        def tranche_formats(indices):
            state['formats'] = struct.unpack(f'<{len(indices) // 2}H', indices)

        def tranche_done():
            for i in state['formats']:
                code, modifier = table[i]
                found = self.formats.setdefault(code, [])
                if modifier not in found:
                    found.append(modifier)
            state['formats'] = []

        feedback.handlers.update(
            format_table=format_table, tranche_formats=tranche_formats, tranche_done=tranche_done,
            main_device=lambda dev: setattr(self, 'card', struct.unpack('<Q', dev[:8])[0]),
            done=lambda: done.append(1))
        while not done:
            self.d.dispatch()
        feedback.destroy()

    def card_node(self):
        """The render node of the card the desktop draws on, or None."""
        if self.card is None:
            return None
        try:
            base = os.path.realpath(f'/sys/dev/char/{os.major(self.card)}:{os.minor(self.card)}/device')
            for entry in os.listdir(os.path.join(base, 'drm')):
                if entry.startswith('renderD'):
                    return '/dev/dri/' + entry
        except OSError:
            pass
        return None

    def _key(self, serial, when, key, state):
        if state != 1:
            return
        if key == KEY_ESC and self.hold != HELD:
            self.close("Esc")
        else:
            self.keys.append(key)

    def _inputs(self, seat, caps):
        if caps & 2 and not hasattr(self, '_keyboard'):
            self._keyboard = seat.get_keyboard()
            self._keyboard.handlers['keymap'] = lambda fmt, fd, size: os.close(fd)
            self._keyboard.handlers['key'] = self._key
            self._keyboard.handlers['enter'] = lambda serial, surface, keys: self._focus(seat, True)
            self._keyboard.handlers['leave'] = lambda serial, surface: self._focus(seat, False)
        if caps & 1 and not hasattr(self, '_pointer'):
            self._pointer = seat.get_pointer()
            # no picture for the pointer while it is over the screen saver
            self._pointer.handlers['enter'] = lambda serial, surface, x, y: \
                self._pointer.set_cursor(serial, None, 0, 0)
            # A click reaches the picture under the pointer even when the desktop gave the keyboard
            # to another window (a show started from a terminal or by another program).
            self._pointer.handlers['button'] = lambda serial, when, button, state: \
                self.keys.append(button) if state == 1 else None
            self._pin_pointer()                   # a pointer that turns up after the hold was granted

    def _focus(self, seat, has):
        """The keyboard came to this window or left it. The hold is asked for the first time it comes, and
        only once: the desktop puts its question about a window, so there must be one on the screen, and a
        second asking for the same window is a protocol error. What was granted stays the window's while
        the keyboard is away (the desktop's question itself takes it for a moment)."""
        self.focused = has
        if has and self.hold == 'waiting':
            asked = self._holder.inhibit_shortcuts(self.surface, seat)
            asked.handlers['active'] = lambda: self._held(True)
            asked.handlers['inactive'] = lambda: self._held(False)
            self.hold = 'asked'

    def _held(self, held):
        """The desktop granted the hold, or took it back (Super+Esc). The pointer goes with the keyboard."""
        self.hold = HELD if held else 'released'
        self._pin_pointer()

    def _pin_pointer(self):
        """While the window holds, the pointer is pinned: the desktop keeps it where it was, so the mouse
        moves nothing under the picture and the pointer is found where it was left when the picture ends.
        The pin is asked for once per hold, since a second for the same window is a protocol error; the
        desktop lifts it by itself while the keyboard is on something else
        (its own question, a window opened over the picture) and sets it again after. It goes when the
        hold goes, so Super+Esc frees the mouse with the keys."""
        pins, pointer = getattr(self, '_pins', None), getattr(self, '_pointer', None)
        pin = getattr(self, '_pin', None)
        if self.hold == HELD and pin is None and pins is not None and pointer is not None:
            pin = self._pin = pins.lock_pointer(self.surface, pointer, None, PERSISTENT)
            pin.handlers['locked'] = lambda: setattr(self, 'pointer_held', True)
            pin.handlers['unlocked'] = lambda: setattr(self, 'pointer_held', False)
        elif self.hold != HELD and pin is not None:
            pin.destroy()
            self._pin, self.pointer_held = None, False

    def come_forward(self):
        """Ask the desktop to bring this window to the front and give it the keyboard. A window that
        holds needs the keyboard first, and the desktop does not always hand it to a window nobody
        clicked on (seen once: a show that got no key in four minutes). True when it was asked."""
        if getattr(self, '_forward', None) is None:
            return False
        self._forward.present(0)                  # 0: no moment of the owner's to measure against, so it is not refused as stale
        self.d.flush()
        return True

    def _configure(self, w, h, states):
        if w and h:
            self._logical = (w, h)
            if getattr(self, '_fixed', (w, h)) != (w, h):
                self.close("the screen changed size")

    def _acknowledge(self, serial):
        self.xdg.ack_configure(serial)
        self._configured = True

    def _information(self, description):
        """What an image description says, once the compositor has it ready."""
        state, info = [], {}
        description.handlers['ready'] = lambda *identity: state.append('ready')
        description.handlers['ready2'] = lambda *identity: state.append('ready')
        description.handlers['failed'] = lambda cause, message: state.append(message or 'failed')
        while not state:
            self.d.dispatch()
        if state[0] != 'ready':
            return None
        done = []
        reader = description.get_information()
        reader.handlers.update(
            primaries_named=lambda v: info.update(primaries=v), tf_named=lambda v: info.update(transfer=v),
            luminances=lambda low, high, reference: info.update(min=low / 10000, max=high, reference=reference),
            target_luminance=lambda low, high: info.update(target_min=low / 10000, target_max=high),
            target_max_cll=lambda v: info.update(max_cll=v), target_max_fall=lambda v: info.update(max_fall=v),
            icc_file=lambda fd, size: os.close(fd), done=lambda: done.append(1))
        while not done:
            self.d.dispatch()
        return info

    def _describe_colors(self):
        """Read what the monitor's signal is, and if it is HDR, declare our frames as
        BT.2020 primaries with the PQ curve: the signal HDR monitors take as it is."""
        self.d.roundtrip()                        # the manager's lists of what it supports
        if self.outputs:
            output = self.colors.get_output(self.outputs[0]['proxy'])
            self.monitor = self._information(output.get_image_description()) or {}
        ok = (FEATURE_PARAMETRIC in self.supported['features'] and BT2020 in self.supported['primaries']
              and PQ in self.supported['transfers'])
        # HDR only when the monitor's own signal is PQ: on an SDR signal the desktop
        # would have to squeeze our highlights, and a plain sRGB frame is the honest picture
        if not ok or self.monitor.get('transfer') != PQ:
            return
        creator = self.colors.create_parametric_creator()
        creator.set_primaries_named(BT2020)
        creator.set_tf_named(PQ)
        description = creator.create()
        state = []
        description.handlers['ready'] = lambda *identity: state.append(True)
        description.handlers['ready2'] = lambda *identity: state.append(True)
        description.handlers['failed'] = lambda cause, message: state.append(False)
        while not state:
            self.d.dispatch()
        if state[0]:
            self.colors.get_surface(self.surface).set_image_description(description, PERCEPTUAL)
            self.hdr = True

    @property
    def headroom(self):
        """How many times brighter than the desktop's white the monitor can go."""
        reference = self.monitor.get('reference') or 203
        peak = self.monitor.get('target_max') or self.monitor.get('max') or reference
        return max(1.0, min(peak, 10000) / reference) if self.hdr else 1.0

    # --- frames ---------------------------------------------------------------
    def buffers(self, ctx, count=3):
        """Make the buffers frames are drawn into: 10 bits a channel for HDR."""
        for code in (('XR30', 'XB30') if self.hdr else ('XR24',)):
            if wl_fourcc(code) in self.formats or not self.formats:
                break
        else:
            raise RuntimeError("the desktop takes none of the buffer formats the screen saver draws")
        self.format = code
        for _ in range(count):
            target, info = ctx.dmabuf_target(self.width, self.height, code)
            params = self.dmabuf.create_params()
            params.add(info['fd'], 0, info['offset'], info['stride'],
                       info['modifier'] >> 32, info['modifier'] & 0xffffffff)
            buffer = params.create_immed(self.width, self.height, info['format'], 0)
            params.destroy()
            slot = Slot(target, buffer)
            buffer.handlers['release'] = lambda s=slot: setattr(s, 'busy', False)
            self.slots.append(slot)
        self.d.roundtrip()                        # a refused buffer is a protocol error here
        return self.slots

    @property
    def resting(self):
        """True while no frame is reaching the screen: the monitor sleeps, or the picture is
        covered. The desktop says of every frame whether it was shown (`_presented`); it goes
        on asking for frames all the same, as fast as they come, so without this the card
        paints at full speed for nobody. Seen once: with the monitor put to sleep by the
        deck's key, 255 to 273 frames a second for ten minutes and 164 for ten more, none of
        them shown."""
        return (self.presentation is not None and self._unseen_since is not None
                and time.monotonic() - self._unseen_since > REST_AFTER_S)

    def acquire(self, timeout=1.0):
        """Wait until the desktop wants the next frame and a buffer is free; returns
        the buffer to draw into (None if the window closed or nothing came in time,
        as when the monitor is asleep). While no frame is reaching the screen
        (`resting`) a buffer is given only once in REST_EVERY_S: that one frame is how
        the screen coming back is noticed, and the show then picks up at once."""
        deadline = time.monotonic() + timeout
        self.d.dispatch(0)                        # what the desktop said meanwhile (a scene may have been building)
        while not self.closed:
            now = time.monotonic()
            if self._callback_due and now - self._asked > STALE_S:
                # the desktop never answered (the monitor slept and its output went
                # away): stop waiting for that answer, so one frame goes out now and
                # then, and the show picks up by itself when the monitor wakes
                self._callback_due = False
            wait = REST_EVERY_S - (now - self._asked) if self.resting else 0.0
            if not self._callback_due and wait <= 0:
                slot = next((s for s in self.slots if not s.busy), None)
                if slot:
                    return slot
            left = deadline - now
            if left <= 0:
                return None
            self.d.dispatch(min(left, wait) if wait > 0 else left)
        return None

    def present(self, slot):
        slot.busy = True
        self.surface.attach(slot.buffer, 0, 0)
        self.surface.damage_buffer(0, 0, self.width, self.height)
        self._callback_due, self._asked = True, time.monotonic()
        if self._unseen_since is None:
            self._unseen_since = self._asked
        self.surface.frame().handlers['done'] = lambda when: setattr(self, '_callback_due', False)
        if self.presentation:
            report = self.presentation.feedback(self.surface)
            report.handlers['presented'] = self._presented
            report.handlers['discarded'] = self._discarded
        self.surface.commit()
        self.d.flush()

    def _presented(self, sec_hi, sec_lo, nsec, refresh, seq_hi, seq_lo, flags):
        self._unseen_since = None                 # a frame reached the screen: the picture is being shown
        self.shown.append(((sec_hi << 32 | sec_lo) + nsec / 1e9, refresh / 1e9, flags))
        if len(self.shown) > 4096:
            del self.shown[:2048]

    def _discarded(self):
        self.discarded += 1

    def close(self, reason=''):
        self.closed, self.reason = True, reason or self.reason

    def destroy(self):
        try:
            self.surface.attach(None, 0, 0)
            self.surface.commit()
            self.top.destroy()
            self.xdg.destroy()
            self.surface.destroy()
            self.d.roundtrip()
        except (OSError, wl.ProtocolError, ConnectionError):
            pass
        self.d.close()


def wl_fourcc(code):
    a, b, c, d = code.encode()
    return a | b << 8 | c << 16 | d << 24
