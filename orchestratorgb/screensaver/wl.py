"""A small Wayland client: the wire protocol itself, spoken over the desktop's socket.

No library is involved. A message is an object id, an opcode and a size, then the
arguments; `protocols.py` says which opcode each request and event has and what
its arguments are. That is all a full-screen surface needs, and it lets the
screen saver use what toolkits hide: buffers it drew itself, HDR colour
descriptions, and a report of when each frame really reached the screen.
"""
import os
import select
import socket
import struct

from .protocols import INTERFACES

# what kind of object a request creates (the wire signature only says "a new one")
CREATES = {
    ('wl_display', 'sync'): 'wl_callback', ('wl_display', 'get_registry'): 'wl_registry',
    ('wl_compositor', 'create_surface'): 'wl_surface', ('wl_compositor', 'create_region'): 'wl_region',
    ('wl_surface', 'frame'): 'wl_callback',
    ('wl_seat', 'get_pointer'): 'wl_pointer', ('wl_seat', 'get_keyboard'): 'wl_keyboard',
    ('xdg_wm_base', 'get_xdg_surface'): 'xdg_surface', ('xdg_surface', 'get_toplevel'): 'xdg_toplevel',
    ('zwp_linux_dmabuf_v1', 'create_params'): 'zwp_linux_buffer_params_v1',
    ('zwp_linux_dmabuf_v1', 'get_default_feedback'): 'zwp_linux_dmabuf_feedback_v1',
    ('zwp_linux_buffer_params_v1', 'create_immed'): 'wl_buffer',
    ('wp_viewporter', 'get_viewport'): 'wp_viewport',
    ('wp_presentation', 'feedback'): 'wp_presentation_feedback',
    ('wp_fractional_scale_manager_v1', 'get_fractional_scale'): 'wp_fractional_scale_v1',
    ('wp_color_manager_v1', 'get_output'): 'wp_color_management_output_v1',
    ('wp_color_manager_v1', 'get_surface'): 'wp_color_management_surface_v1',
    ('wp_color_manager_v1', 'get_surface_feedback'): 'wp_color_management_surface_feedback_v1',
    ('wp_color_manager_v1', 'create_parametric_creator'): 'wp_image_description_creator_params_v1',
    ('wp_image_description_creator_params_v1', 'create'): 'wp_image_description_v1',
    ('wp_color_management_output_v1', 'get_image_description'): 'wp_image_description_v1',
    ('wp_color_management_surface_feedback_v1', 'get_preferred'): 'wp_image_description_v1',
    ('wp_image_description_v1', 'get_information'): 'wp_image_description_info_v1',
    ('zwp_keyboard_shortcuts_inhibit_manager_v1', 'inhibit_shortcuts'): 'zwp_keyboard_shortcuts_inhibitor_v1',
    ('gtk_shell1', 'get_gtk_surface'): 'gtk_surface1',
    ('zwp_pointer_constraints_v1', 'lock_pointer'): 'zwp_locked_pointer_v1',
}


def _kinds(signature):
    return [c for c in signature if c in 'iufsonah']


class ProtocolError(Exception):
    pass


class Proxy:
    """One object on the wire. Requests are methods (`surface.commit()`); events call
    the functions put in `handlers` under the event's name."""

    def __init__(self, display, ident, interface, version):
        self.display, self.id, self.interface, self.version = display, ident, interface, version
        self.handlers = {}
        self._requests = {name: (opcode, _kinds(signature))
                          for opcode, (name, signature) in enumerate(INTERFACES[interface]['requests'])}

    def __getattr__(self, name):
        if name.startswith('_') or name not in self._requests:
            raise AttributeError(f"{self.interface} has no request {name}")
        return lambda *args, **kw: self._request(name, args, **kw)

    def _request(self, name, args, interface=None, version=None):
        opcode, kinds = self._requests[name]
        body, fds, made, values = bytearray(), [], None, iter(args)
        for kind in kinds:
            if kind == 'n':
                made = self.display._new(interface or CREATES[(self.interface, name)], version or self.version)
                body += struct.pack('<I', made.id)
                continue
            value = next(values)
            if kind == 'i':
                body += struct.pack('<i', value)
            elif kind == 'u':
                body += struct.pack('<I', value)
            elif kind == 'f':
                body += struct.pack('<i', round(value * 256))
            elif kind == 'o':
                body += struct.pack('<I', value.id if value is not None else 0)
            elif kind == 'h':
                fds.append(value)
            else:                                  # a string (with its NUL) or an array
                raw = value.encode() + b'\0' if kind == 's' else bytes(value)
                body += struct.pack('<I', len(raw)) + raw + b'\0' * (-len(raw) % 4)
        self.display._send(self.id, opcode, bytes(body), fds)
        return made


class Display:
    def __init__(self, name=None):
        name = name or os.environ.get('WAYLAND_DISPLAY', 'wayland-0')
        path = name if name.startswith('/') else os.path.join(os.environ['XDG_RUNTIME_DIR'], name)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        self.sock.connect(path)
        self.objects, self._free, self._next = {}, [], 2
        self._out, self._in, self._fds = bytearray(), bytearray(), []
        self.display = Proxy(self, 1, 'wl_display', 1)
        self.objects[1] = self.display
        self.display.handlers.update(error=self._error, delete_id=self._deleted)
        self.globals = {}                           # interface -> [(name, version)]
        self.registry = self.display.get_registry()
        self.registry.handlers['global'] = lambda name, interface, version: \
            self.globals.setdefault(interface, []).append((name, version))
        self.roundtrip()

    # --- objects ------------------------------------------------------------
    def _new(self, interface, version):
        if self._free:
            ident = self._free.pop()
        else:
            ident, self._next = self._next, self._next + 1
        proxy = self.objects[ident] = Proxy(self, ident, interface, version)
        return proxy

    def _deleted(self, ident):
        # the compositor has let go of this id: it may name a new object now
        if self.objects.pop(ident, None) is not None:
            self._free.append(ident)

    def _error(self, target, code, message):
        kind = target.interface if isinstance(target, Proxy) else f"object {target}"
        raise ProtocolError(f"the desktop refused a request on {kind}: {message} (code {code})")

    def bind(self, interface, at_most, index=0):
        """Bind a global at the newest version both sides know, or None if absent."""
        offered = self.globals.get(interface)
        if not offered or index >= len(offered):
            return None
        name, version = offered[index]
        version = min(version, at_most, INTERFACES[interface]['version'])
        return self.registry.bind(name, interface, version, interface=interface, version=version)

    # --- the wire -------------------------------------------------------------
    def _send(self, ident, opcode, body, fds):
        message = struct.pack('<IHH', ident, opcode, 8 + len(body)) + body
        if fds:                                    # descriptors travel beside their own message
            self.flush()
            socket.send_fds(self.sock, [message], fds)
        else:
            self._out += message

    def flush(self):
        if self._out:
            self.sock.sendall(self._out)
            self._out.clear()

    def dispatch(self, timeout=None):
        """Send what is queued, wait up to `timeout` seconds (None: until something
        arrives) and run the handlers of every complete event. Returns how many ran."""
        self.flush()
        if timeout is not None and not select.select([self.sock], [], [], timeout)[0]:
            return 0
        data, fds, _, _ = socket.recv_fds(self.sock, 262144, 32)
        if not data:
            raise ConnectionError("the desktop closed the connection")
        self._in += data
        self._fds += fds
        handled = 0
        while len(self._in) >= 8:
            ident, opcode, size = struct.unpack_from('<IHH', self._in)
            if len(self._in) < size:
                break
            body = bytes(self._in[8:size])
            del self._in[:size]
            proxy = self.objects.get(ident)
            if proxy is None:
                continue                            # an event for something already destroyed
            name, signature = INTERFACES[proxy.interface]['events'][opcode]
            args, at = [], 0
            for kind in _kinds(signature):
                if kind == 'h':
                    args.append(self._fds.pop(0))
                    continue
                value, = struct.unpack_from('<i' if kind in 'if' else '<I', body, at)
                at += 4
                if kind == 'f':
                    value /= 256
                elif kind == 'o':
                    value = self.objects.get(value, value)
                elif kind in 'sa':
                    raw = body[at:at + value]
                    at += value + (-value % 4)
                    value = raw[:-1].decode(errors='replace') if kind == 's' else raw
                args.append(value)
            handler = proxy.handlers.get(name)
            if handler:
                handler(*args)
            else:
                for arg, kind in zip(args, _kinds(signature)):
                    if kind == 'h':
                        os.close(arg)               # nobody wanted this descriptor
            handled += 1
        return handled

    def roundtrip(self):
        """Wait until the compositor has answered everything sent so far."""
        done = []
        self.display.sync().handlers['done'] = lambda serial: done.append(serial)
        while not done:
            self.dispatch()

    def close(self):
        try:
            self.flush()
        except OSError:
            pass
        self.sock.close()
