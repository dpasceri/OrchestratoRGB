"""Small, versioned JSON API. Handlers validate and store commands; workers do I/O."""
import base64
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import logging
import socket
import threading
import time
from urllib.parse import parse_qs, urlsplit

from .. import __version__
from ..devices.deck import deck_press
from ..link import map_order
from ..themes.anims import SCENES
from .state import fan_setting

MAX_BODY = 65536
LOG = logging.getLogger(__name__)


def _length(text):
    """A Content-Length as HTTP writes it: plain digits, nothing else (int() would
    also take '+26' or '2_6', which docs/API.md counts as malformed framing; spaces
    around the value are the header's own). None for anything else."""
    text = text.strip(' \t')
    return int(text) if text.isascii() and text.isdigit() and len(text) <= 12 else None


class APIError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class AppAPI:
    def __init__(self, state, telemetry, hardware=True, presses=None, slaves=None, own=None):
        """presses: where a press on the case viewer's drawn deck goes, on its way
        to the deck's input thread (deck_press.Presses), or None. slaves: this
        master's paired slaves, for the mapper (leading.Slaves), or None. own: this
        PC's own mapped devices where the app lights them itself (ownshow.Shown), or None."""
        self.state, self.telemetry, self.hardware = state, telemetry, hardware
        self.presses, self.slaves, self.own = presses, slaves, own
        self.started = time.monotonic()
        # the show's clock, once the app has made it (beat.ShowClock: app.py sets it), or None: what GET /v1/show says
        self.show = None

    def snapshot(self):
        desired = self.state.snapshot()
        observed = self.telemetry.snapshot()
        sent = self.state.fans_wanted()     # what the hub is sent: the settings, or every fan at its most (Tornado Mode)
        command = {key: sent[key] for key in ('fan_percent', 'fans')}
        fan_control = observed['fan_control']
        if fan_control.get('status') == 'ok' and fan_control.get('acknowledged') != command:
            fan_control['status'] = 'pending'
        return {'api_version': 1, 'hardware_enabled': self.hardware, 'updated_unix': time.time(),
                'parts': list(self.state.parts), 'desired': desired, 'observed': observed}

    def dispatch(self, method, path, body=None):
        parts = path.strip('/').split('/')
        if method == 'GET':
            if path == '/health':
                observed = self.telemetry.snapshot()
                return 200, {'status': 'ok', 'version': __version__, 'hardware_enabled': self.hardware,
                             'uptime_seconds': round(time.monotonic() - self.started, 1),
                             'engine': observed['engine'], 'fan_control': observed['fan_control']['status']}
            if path in ('/', '/v1'):
                return 200, {'name': 'RGB hardware API', 'version': __version__,
                             'endpoints': list(openapi()['paths'])}
            if path == '/openapi.json':
                return 200, openapi(self.state.lights)
            if path == '/v1/state':
                return 200, self.snapshot()
            if path == '/v1/controls':
                return 200, self.state.snapshot()
            if path == '/v1/scenes':
                return 200, {'scenes': sorted(SCENES)}
            if path == '/v1/psu':
                return 200, self.telemetry.snapshot()['psu']
            if path == '/v1/sensors':
                return 200, {'sensors': self.telemetry.snapshot()['sensors']}
            if path == '/v1/fan-profiles':
                return 200, {'profiles': []}        # the app keeps no fan curves
            if path in ('/v1/devices', '/v1/fans'):
                devices = self.telemetry.devices(self.state.snapshot())
                return 200, {'devices': [d for d in devices if path != '/v1/fans' or 'rpm' in d['capabilities']]}
            if len(parts) == 3 and parts[:2] == ['v1', 'devices']:
                for device in self.telemetry.devices(self.state.snapshot()):
                    if device['id'] == parts[2]:
                        return 200, device
                raise KeyError(parts[2])
            # The lights need only the recorded outputs (Telemetry.outputs), not a whole
            # snapshot: the viewer reads this about eight times a second.
            if path == '/v1/lighting':
                desired, observed = self.state.snapshot(), {'outputs': self.telemetry.outputs()}
                return 200, {device: self.light(device, desired, observed) for device in self.state.lights}
            if len(parts) == 3 and parts[:2] == ['v1', 'lighting']:
                return 200, self.light(parts[2], self.state.snapshot(), {'outputs': self.telemetry.outputs()})
            # The deck's own key pictures and screen as small stills (deck_view.py): only what
            # the app drew for it, nothing read back from the deck, nothing about presses.
            if path == '/v1/deck':
                return 200, self.telemetry.deck.answer()
            if path == '/v1/deck/screen':
                return 200, self.telemetry.deck.screen()
            # The paired slaves as the mapper sees them: each one's number, whether its
            # line is up, and this PC's own copy of its map (a slave tells nothing). Never an address or a key.
            if path == '/v1/machines':
                return 200, {'machines': self.slaves.report() if self.slaves is not None else []}
            # This PC's own mapped devices where the app lights them itself (a part of parts.MAPPED: on its hubs, on a
            # plug of the board's light chip): where its map puts each and what their lights stand on, in the shapes a
            # slave is told of in; null on a PC that has none. Never a serial.
            if path == '/v1/own':
                return 200, {'own': self.own.report() if self.own is not None else None}
            # The show's clock, for a program on this PC that draws with the lights (the screen saver's picture): the
            # show time, the clock every light of the show goes by (beat.ShowClock), as it was at `stopwatch`, a
            # reading of this PC's time.monotonic(), which every program on the PC reads the same. So the show
            # time at any later reading is `show` + (that reading - `stopwatch`). null where the app has no show
            # clock (its wall clock is not set, or its workers are not running).
            if path == '/v1/show':
                clock, at = self.show, time.monotonic()
                return 200, {'show': None} if clock is None else {'show': clock.now(at), 'stopwatch': at}
        elif method == 'PUT':
            if path == '/v1/controls':
                desired = self.state.controls(body)
            elif path == '/v1/fans' or (len(parts) == 3 and parts[:2] == ['v1', 'fans']):
                setting = fan_setting(body)
                if 'profile' in setting:
                    # A profile names a fan curve. The app sets each fan's speed on
                    # the hub itself and keeps no curves, so there is none to name (/v1/fan-profiles).
                    raise ValueError('Unknown fan profile: there are none; use percent')
                desired = self.state.fan(parts[2] if len(parts) == 3 else None, setting)
            elif path == '/v1/lighting':
                desired = self.state.lighting(body)
            elif len(parts) == 3 and parts[:2] == ['v1', 'lighting']:
                desired = self.state.lighting({parts[2]: body})
            else:
                raise APIError(404, 'Unknown endpoint')
            return 202, {'status': 'accepted', 'desired': desired,
                         'message': 'Saved; hardware workers apply asynchronously. Read /v1/state for observations.'}
        elif method == 'POST' and path == '/v1/deck/press':
            return self.press(body)
        elif method == 'POST' and path == '/v1/machines/order':
            return self.order(body)
        else:
            raise APIError(405, 'Method not allowed')
        raise APIError(404, 'Unknown endpoint')

    def press(self, body):
        """POST /v1/deck/press: a press on the case viewer's drawn deck, exactly
        one of deck_press's shapes, handed to the deck's input thread, which
        does with it what the same press on the real deck does. Answers at once:
        200 {ok: true} (accepted; the lights follow on the stream), else
        {ok: false, error: refused (422) | busy (429) | unavailable (503: no
        deck, or no hardware)}. Nothing about a press is kept or shown anywhere:
        the deck's pictures change because the state did."""
        try:
            press = deck_press.check(body)
        except ValueError:
            return 422, deck_press.answer('refused')
        said = self.presses.put(press) if self.hardware and self.presses is not None else 'closed'
        if said == 'ok':
            return 200, {'ok': True}
        code = 'busy' if said == 'busy' else 'unavailable'
        return deck_press.CODES[code], deck_press.answer(code)

    def order(self, body):
        """POST /v1/machines/order: one order from the mapper to one slave, exactly
        one of map_order's shapes, handed to that slave's line. Answers at once: 200
        {ok: true} (it waits for the line; what the slave made of it shows in
        /v1/machines), else {ok: false, error: refused (422) | busy (429) |
        unavailable (503: no such slave, no line to it, or it needs an update)}.
        An order for this PC itself (`machine` map_order.THIS_PC) is handed to no line:
        it is done on this PC's own map (ownshow.Shown.order; unavailable while the app
        lights none of its own mapped devices). On a PC that has none it is no order:
        refused."""
        try:
            order = map_order.check(body)
        except ValueError:
            return 422, map_order.answer('refused')
        if order['machine'] == map_order.THIS_PC:
            said = self.own.order(order) if self.own is not None else 'refused'
        else:
            said = self.slaves.order(order) if self.slaves is not None else 'unavailable'
        if said == 'ok':
            return 200, {'ok': True}
        return map_order.CODES[said], map_order.answer(said)

    def light(self, device, desired, observed):
        """One light of this PC's; KeyError for one of a part it has not, as for one nobody knows."""
        lights = self.state.lights
        if device not in lights:
            raise KeyError(device)
        return {'id': device, 'led_count': lights[device],
                'desired': desired['lighting'].get(device, {'mode': 'scene', 'brightness_percent': 100}),
                'observed': observed['outputs'].get(device, {'status': 'unavailable', 'rendered_colors': None})}


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, api, token=None):
        host, port = address
        bind_address = ipaddress.ip_address(host)
        if bind_address.version == 6:
            self.address_family = socket.AF_INET6
        if not bind_address.is_loopback and not token:
            raise ValueError('A token file is required when listening beyond loopback')
        if token and len(token) < 32:
            raise ValueError('API token must be at least 32 characters')
        self.api, self.token = api, token
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(address, Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    server_version = 'RGB/' + __version__

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def log_message(self, fmt, *args):
        LOG.debug(fmt, *args)

    def reply(self, status, value):
        data = json.dumps(value, allow_nan=False, separators=(',', ':')).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(data)

    def handle_api(self):
        try:
            host = urlsplit('//' + self.headers.get('Host', '')).hostname
            if not self.server.token and host not in ('localhost', '127.0.0.1', '::1'):
                raise APIError(403, 'Untrusted Host header')
            # No browser cross-origin writes or DNS-rebinding access to local hardware.
            if self.headers.get('Origin'):
                raise APIError(403, 'Browser cross-origin requests are not enabled')
            if self.server.token:
                auth = self.headers.get('Authorization', '')
                if not hmac.compare_digest(auth.encode(), ('Bearer ' + self.server.token).encode()):
                    raise APIError(401, 'Bearer token required')
            path = urlsplit(self.path).path.rstrip('/') or '/'
            if self.command == 'GET' and path == '/v1/lighting/frames':
                self.stream_frames()
                return
            if self.command == 'POST' and path in ('/v1/deck/press', '/v1/machines/order'):
                # a press on the drawn deck, or an order from the mapper: its own small body,
                # its own answers (deck_press.py, map_order.py)
                contract = deck_press if path == '/v1/deck/press' else map_order
                asked = self.small_body(contract)
                status, value = (422, contract.answer('refused')) if asked is None else \
                    self.server.api.dispatch('POST', path, asked)
                try:
                    self.reply(status, value)
                except (OSError, TimeoutError):
                    pass
                return
            body = None
            if self.command == 'PUT':
                if self.headers.get('Transfer-Encoding'):
                    raise APIError(400, 'Transfer-Encoding is not supported; send Content-Length')
                lengths = self.headers.get_all('Content-Length', [])
                if len(lengths) != 1:
                    raise APIError(411, 'One Content-Length header is required')
                length = _length(lengths[0])
                if length is None:
                    raise APIError(400, 'Invalid Content-Length')
                if not 0 < length <= MAX_BODY:
                    raise APIError(413, f'Body must be between 1 and {MAX_BODY} bytes')
                if self.headers.get_content_type() != 'application/json':
                    raise APIError(415, 'Content-Type must be application/json')
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise APIError(400, 'Incomplete request body')
                body = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Non-finite number')))
            status, value = self.server.api.dispatch(self.command, path, body)
        except APIError as error:
            status, value = error.status, {'error': error.message}
        except KeyError as error:
            status, value = 404, {'error': f'Unknown device: {error.args[0]}'}
        except (ValueError, TypeError, UnicodeError, RecursionError) as error:
            status, value = 422, {'error': str(error)}
        except TimeoutError:
            status, value = 408, {'error': 'Request body timed out'}
        except Exception:
            LOG.exception('API request failed')
            status, value = 500, {'error': 'Internal error; see the app journal'}
        try:
            self.reply(status, value)
        except (OSError, TimeoutError):
            pass

    def small_body(self, contract):
        """The press or the order in this request (the contract's parse: deck_press
        or map_order), or None when its body breaks the contract's rules: a declared
        length (one Content-Length), at most the contract's MAX_BODY bytes (refused
        unread otherwise), UTF-8 JSON, no name twice, exactly its shapes. Never
        refused for its content type alone."""
        lengths = self.headers.get_all('Content-Length', [])
        if self.headers.get('Transfer-Encoding') or len(lengths) != 1:
            return None
        length = _length(lengths[0])
        if length is None or not 0 < length <= contract.MAX_BODY:
            return None
        raw = self.rfile.read(length)
        try:
            return contract.parse(raw) if len(raw) == length else None
        except (ValueError, RecursionError):
            return None

    def stream_frames(self):
        """Every `every`-th engine frame as it is made, newest first, never queued:
        `event: frame`, `data: <frame number> <engine monotonic ms> <base64 mask+RGB>`
        in the order of the opening `event: lights` list, and `event: deck` with the
        revision of the deck's stills (/v1/deck) at the start and whenever it changes.
        On a PC that may lead slaves, also `event: beat` at the start and whenever it
        changes: what a slave makes of the beat as it stands (leading.Slaves.standing),
        or `null`, so the viewer can draw a slave's lights with the code the slave runs.
        On a PC whose own mapped devices the app lights (a part of parts.MAPPED), also `event: own`
        at the start and whenever it changes: what their lights stand on
        (ownshow.Shown.standing), or `null`; a PC without them is never sent it.
        Read-only; for the viewer."""
        from .engine import light_frame
        try:
            every = int(parse_qs(urlsplit(self.path).query).get('every', ['3'])[0])
        except ValueError:
            every = 0
        if not 1 <= every <= 120:
            raise APIError(422, 'every must be an integer from 1 to 120')
        telemetry, lights = self.server.api.telemetry, tuple(self.server.api.state.lights.items())
        slaves, beat_told = self.server.api.slaves, None
        own, own_told = self.server.api.own, None
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(b'event: lights\ndata: ' + json.dumps(lights, separators=(',', ':')).encode() + b'\n\n')
        sent, stills = -every, None
        try:
            while True:
                frame = telemetry.next_frame(sent + every - 1, timeout=1.0)
                # The deck's stills changed (deck_view.py): their new revision, so the viewer
                # fetches /v1/deck now and not at its next look a second later. Only the
                # revision /v1/state names anyway; nothing about a press.
                revision = telemetry.deck.summary()['revision']
                if revision != stills:
                    stills = revision
                    self.wfile.write(b'event: deck\ndata: %s\n\n' % revision.encode())
                if slaves is not None:
                    number = slaves.standing_number()
                    if number != beat_told:
                        beat_told = number
                        self.wfile.write(b'event: beat\ndata: %s\n\n' % json.dumps(slaves.standing(), separators=(',', ':'), allow_nan=False).encode())
                if own is not None:
                    number = own.standing_number()
                    if number != own_told:
                        own_told = number
                        self.wfile.write(b'event: own\ndata: %s\n\n' % json.dumps(own.standing(), separators=(',', ':'), allow_nan=False).encode())
                if frame is None:
                    self.wfile.write(b': no frames\n\n')      # finds a closed reader
                    continue
                sent, t, payloads = frame
                mask, pixels = light_frame(lights, payloads, telemetry)
                self.wfile.write(b'event: frame\ndata: %d %.3f %s\n\n' % (sent, t * 1000, base64.b64encode(mask + pixels)))
        except OSError:      # the reader went away
            pass

    do_GET = do_PUT = do_POST = do_DELETE = do_PATCH = do_OPTIONS = handle_api


def openapi(lights=None):
    from .schema import document
    return document(lights)
