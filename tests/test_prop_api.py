"""Property checks for what the API accepts from clients (orchestratorgb/engine/api.py), on a real
server on a port of its own (port 0) built from the app's own objects with the
hardware off, as tests/test_app.py builds one. Every request is made up: bodies
near the documented settings and far from them, broken JSON, wrong framing,
foreign hosts. The rules are docs/API.md's, "Command and connection behavior":
writes answer 202 after validation and atomic persistence, invalid input 422,
unknown ids 404; malformed framing, a missing JSON Content-Type and oversized
bodies are refused; a lighting batch validates in full before accepting any
member; nothing refused is kept, and nothing ever answers 500.

Requests go as raw bytes over a fresh connection each (the server speaks
HTTP/1.0), so the framing is exactly what the test wrote. The press and order
routes (POST /v1/deck/press, /v1/machines/order) are not tried here: their
contracts are deck_press.py's and map_order.py's."""
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import quote

from orchestratorgb.engine.api import MAX_BODY, AppAPI, Server
from orchestratorgb.engine.state import LIGHTS, State
from orchestratorgb.engine.telemetry import Telemetry

from tests.props import Gen, forall, sampled
from tests.test_prop_state import (DEVICES, FAN_IDS, NOT_LIGHTS, _controls, _fan_value, _light_body, controls_documented,
                                   documented, fan_documented, files_of, json_values, kept_shape)

ANYTHING = json_values()
TOKEN = 'k' * 40


def ask(port, method, path, body=b'', headers=None, length=True):
    """One request, as raw bytes, on a connection of its own: (status, answer). The
    answer is the reply's JSON, or None when it is not JSON; status None when no
    reply came at all (the line was dropped). headers: [(name, value)], sent as
    they are; length: send a Content-Length of the body's size."""
    lines = [f'{method} {path} HTTP/1.1']
    headers = list(headers if headers is not None else [('Host', '127.0.0.1'), ('Content-Type', 'application/json')])
    if length and body:
        headers.append(('Content-Length', str(len(body))))
    lines += [f'{name}: {value}' for name, value in headers]
    data = ('\r\n'.join(lines) + '\r\n\r\n').encode('latin-1') + body
    with socket.create_connection(('127.0.0.1', port), timeout=10) as line:
        try:
            line.sendall(data)
            line.shutdown(socket.SHUT_WR)         # all of it is sent: a body cut short ends here
        except OSError:
            # The server refused the request without reading its body and closed: its
            # unread bytes turn that close into a reset, and the send or the shutdown
            # then fails (EPIPE, ECONNRESET, ENOTCONN). Its answer came first and is read.
            pass
        reply = b''
        try:
            while chunk := line.recv(65536):
                reply += chunk
        except ConnectionResetError:
            pass
    head, _, rest = reply.partition(b'\r\n\r\n')
    if not head.startswith(b'HTTP/'):
        return None, None
    status = int(head.split(b' ', 2)[1])
    try:
        return status, json.loads(rest)
    except ValueError:
        return status, None


def parsed(raw):
    """What the API makes of a body (JSON, no NaN or infinities), or the error."""
    def refuse(_):
        raise ValueError('Non-finite number')
    try:
        return json.loads(raw, parse_constant=refuse), None
    except (ValueError, RecursionError) as error:
        return None, error


def _batch(rnd):
    changes = {}
    for _ in range(rnd.randint(1, 4)):
        device = rnd.choice(DEVICES) if rnd.random() < 0.9 else rnd.choice(NOT_LIGHTS)
        changes[device] = _light_body(rnd, device) if device in LIGHTS else _light_body(rnd, 'mouse')
    return changes if rnd.random() < 0.95 else rnd.choice(({}, [], 'keyboard', None))


def _encoded(rnd, value):
    """The body's bytes: mostly the value as JSON; now and then a body no JSON reader
    takes, or one a reader takes only one way (UTF-16, a byte order mark, a number
    too big to read, a nesting deeper than a reader goes)."""
    roll = rnd.random()
    if roll < 0.85:
        return json.dumps(value).encode()
    return rnd.choice((b'{', b'}', b'nul', b'NaN', b'{"brightness_percent": NaN}', b'{"fan_percent": Infinity}',
                       b'{"fan_percent": 1e400}', b'{"fan_percent": ' + b'9' * 5000 + b'}', b'\x80\x81\xfe',
                       b'\xef\xbb\xbf' + json.dumps(value).encode(), json.dumps(value).encode('utf-16'),
                       b'[' * 30000 + b']' * 30000, b'{"mouse":' * 6000 + b'1' + b'}' * 6000,
                       json.dumps(value).encode() + b' trailing', b'"\\ud800"', b'{"\\ud800": {"mode": "off"}}', b' ' * 100))


def _request(rnd):
    """(path, the value meant, its bytes) for one of the five write routes."""
    route = rnd.choice(('controls', 'fans', 'fan', 'light', 'light', 'lighting'))
    if route == 'controls':
        path, value = '/v1/controls', _controls(rnd)
    elif route == 'fans':
        path, value = '/v1/fans', _fan_value(rnd)
    elif route == 'fan':
        device = rnd.choice(FAN_IDS + FAN_IDS + NOT_LIGHTS + DEVICES)       # a light that is no fan is an unknown fan
        path, value = '/v1/fans/' + quote(device, safe=''), _fan_value(rnd)
    elif route == 'light':
        device = rnd.choice(DEVICES) if rnd.random() < 0.9 else rnd.choice(NOT_LIGHTS)
        path, value = '/v1/lighting/' + quote(device, safe=''), _light_body(rnd, device if device in LIGHTS else 'mouse')
    else:
        path, value = '/v1/lighting', _batch(rnd)
    return path, value, _encoded(rnd, value)


requests = Gen(_request)


def _plain_utf8(raw):
    """Whether a body is UTF-8 with no byte order mark (RFC 8259's JSON)."""
    try:
        return not raw.decode('utf-8').startswith('\ufeff')
    except UnicodeDecodeError:
        return False


def _some_light_takes(value):
    return any(documented(device, value) for device in LIGHTS)


def answers_for(path, raw):
    """The answers docs/API.md allows for a well framed PUT of `raw` to `path`, as a
    set: 202 for a setting it takes; "Invalid input returns 422, unknown IDs/routes
    404", and where both apply either one, since the doc puts neither first (an
    unknown fan with a bad duty, a batch with an unknown member and a bad one, in
    either order: a JSON object's members have none); 422 as well for a body that is
    JSON only to a reader that guesses its encoding (a byte order mark, UTF-16 or
    UTF-32: RFC 8259 asks for UTF-8, and docs/API.md names UTF-8 where it names one).
    So the property holds the doc, and api.py may choose within it."""
    value, error = parsed(raw)
    parts = path.strip('/').split('/')
    unknown = len(parts) == 3 and parts[2] not in (FAN_IDS if parts[1] == 'fans' else LIGHTS)
    if error is not None:
        return {422, 404} if unknown else {422}
    allowed = _answers(parts, value, unknown)
    return allowed if _plain_utf8(raw) else allowed | {422}


def _answers(parts, value, unknown):
    if parts[1] == 'controls':
        return {202} if controls_documented(value) else {422}
    if parts[1] == 'fans':
        bad = not fan_documented(value) or 'profile' in value      # "There are no fan profiles ... a profile is refused"
        if unknown:
            return {404, 422} if bad else {404}
        return {422} if bad else {202}
    if len(parts) == 3:                         # one light
        if unknown:
            return {404} if _some_light_takes(value) else {404, 422}
        return {202} if documented(parts[2], value) else {422}
    if not isinstance(value, dict) or not value:
        return {422}
    allowed = set()
    for device, body in value.items():          # a batch: every member counts, in no order
        if device not in LIGHTS:
            allowed |= {404} if _some_light_takes(body) else {404, 422}
        elif not documented(device, body):
            allowed.add(422)
    return allowed or {202}


class Served(unittest.TestCase):
    """A server of the app's own objects, hardware off, its settings in a folder of its own."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix='prop-api-')
        self.where = Path(self.folder.name)
        self.state, self.telemetry = State(self.where / 'settings.json'), Telemetry()
        self.server = Server(('127.0.0.1', 0), AppAPI(self.state, self.telemetry, hardware=False))
        self.port = self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.token = None
        self.assert_alive()                     # whatever was sent, the server still answers
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.folder.cleanup()

    def kept(self):
        return self.state.snapshot(), files_of(self.where)

    def assert_alive(self):
        self.assertEqual(ask(self.port, 'GET', '/health', headers=[('Host', '127.0.0.1')])[0], 200)


def _good_batch(rnd):
    """(a batch of good settings, with at most one bad member anywhere in it, whether it has one)."""
    batch = {rnd.choice(DEVICES): rnd.choice(({'mode': 'off'}, {'mode': 'solid', 'color': [9, 8, 7]},
                                              {'mode': 'scene', 'brightness_percent': 3}))
             for _ in range(rnd.randint(1, 5))}
    bad = rnd.random() < 0.5
    if bad:
        spoiled = rnd.choice(list(batch) + [rnd.choice(NOT_LIGHTS)])
        batch[spoiled] = {'mode': 'solid', 'color': [9, 8, 256]} if spoiled in LIGHTS else {'mode': 'off'}
        batch = dict(sorted(batch.items(), key=lambda item: rnd.random()))     # the bad one first, last or between
    return batch, bad


class WriteTests(Served):
    @forall(requests, runs=300)
    def test_every_write_gets_its_documented_answer_and_only_a_202_is_kept(self, made):
        """Never a 500 and never a dropped line: an answer docs/API.md allows
        (answers_for), the 202's `desired` the state as now kept, on disk too;
        anything else leaves the state and both files as they were."""
        path, value, raw = made
        before = self.kept()
        status, reply = ask(self.port, 'PUT', path, raw)
        self.assertIn(status, answers_for(path, raw), reply)
        self.assertIsInstance(reply, dict)
        if status == 202:
            self.assertEqual(reply['status'], 'accepted')
            now = self.state.snapshot()
            self.assertEqual(reply['desired'], now)
            self.assertEqual(json.loads((self.where / 'settings.json').read_text()), State.kept(now))
            self.assertEqual(json.loads((self.where / 'fan-dial.json').read_text()), now['fan_dial'])
            if path.startswith('/v1/lighting/'):
                self.assertEqual(now['lighting'][path.rsplit('/', 1)[1]], kept_shape(value))
        else:
            self.assertIsInstance(reply['error'], str)
            self.assertEqual(self.kept(), before)

    @forall(Gen(_good_batch), runs=200)
    def test_a_lighting_batch_is_all_or_nothing(self, made):
        """"A lighting batch validates in full before accepting any member": a batch
        of good settings with at most one bad member (anywhere in it, and a bad one
        may be a light that does not exist) is kept whole, every member in its kept
        shape and no other light touched, or not at all."""
        batch, bad = made
        before = self.kept()
        status, reply = ask(self.port, 'PUT', '/v1/lighting', json.dumps(batch).encode())
        if bad:
            self.assertIn(status, (404, 422), reply)
            self.assertEqual(self.kept(), before)
            return
        self.assertEqual(status, 202, reply)
        now = self.state.snapshot()
        for device in LIGHTS:
            self.assertEqual(now['lighting'].get(device),
                             kept_shape(batch[device]) if device in batch else before[0]['lighting'].get(device))

    @forall(Gen(lambda rnd: rnd.choice(NOT_LIGHTS + DEVICES + ('x' * rnd.randint(1, 80), str(rnd.random()), 'fan-%d' % rnd.randint(-5, 99)))),
            sampled(('get light', 'put light', 'put fan', 'get device')), runs=200)
    def test_an_id_that_is_not_one_is_404_and_changes_nothing(self, device, route):
        """docs/API.md: "unknown IDs ... 404": on the light routes an id that is no
        light; on a fan's route any id that is no fan, every light that is not one
        included (schema.py lists only the fans there); a device that is none."""
        if device in (FAN_IDS if route == 'put fan' else LIGHTS) or device == '':   # '': the route of them all
            return
        before = self.kept()
        if route == 'get device' and device in {item['id'] for item in self.telemetry.devices(before[0])}:
            return
        named = quote(device, safe='')
        status, reply = {
            'get light': lambda: ask(self.port, 'GET', '/v1/lighting/' + named, headers=[('Host', '127.0.0.1')]),
            'get device': lambda: ask(self.port, 'GET', '/v1/devices/' + named, headers=[('Host', '127.0.0.1')]),
            'put light': lambda: ask(self.port, 'PUT', '/v1/lighting/' + named, b'{"mode":"off"}'),
            'put fan': lambda: ask(self.port, 'PUT', '/v1/fans/' + named, b'{"percent":40}'),
        }[route]()
        self.assertEqual(status, 404, (route, device, reply))
        self.assertEqual(self.kept(), before)


GOOD = (('/v1/controls', b'{"brightness_percent": 37}'), ('/v1/fans', b'{"percent": 33}'),
        ('/v1/fans/fan-13', b'{"percent": 61}'), ('/v1/lighting/ram-1', b'{"mode": "off"}'),
        ('/v1/lighting', b'{"mouse": {"mode": "solid", "color": [1, 2, 3]}}'))


def _framing(rnd):
    """A good body for a write route, sent with one fault of framing, size or type
    (or none): (path, headers, body, what docs/API.md and schema.py's answers say)."""
    path, body = rnd.choice(GOOD)
    host, json_type, length = ('Host', '127.0.0.1'), ('Content-Type', 'application/json'), ('Content-Length', str(len(body)))
    fault = rnd.choice(('none', 'none', 'charset', 'no length', 'two lengths', 'chunked', 'not a number',
                        'negative', 'zero', 'too big', 'cut short', 'no type', 'other type'))
    headers = [host, json_type, length]
    expect = 202
    if fault == 'charset':
        headers[1] = ('Content-Type', rnd.choice(('application/json; charset=utf-8', 'Application/JSON', 'application/json ;charset=UTF-8')))
    elif fault == 'no length':
        headers.pop(2)
        expect = 411
    elif fault == 'two lengths':
        headers.append(('Content-Length', rnd.choice((str(len(body)), str(len(body) + 1)))))
        expect = 411
    elif fault == 'chunked':
        headers.append(('Transfer-Encoding', rnd.choice(('chunked', 'gzip, chunked', 'identity'))))
        expect = 400
    elif fault == 'not a number':
        headers[2] = ('Content-Length', rnd.choice(('', 'abc', '5.0', '0x10', '1e3', 'twelve', '²')))
        expect = 400
    elif fault == 'negative':
        headers[2] = ('Content-Length', rnd.choice(('-1', '-%d' % len(body))))
        expect = 400                            # a sign is not HTTP's plain digits: malformed (api.py, _length)
    elif fault == 'zero':
        headers[2] = ('Content-Length', '0')
        expect = 413
    elif fault == 'too big':
        body = body + b' ' * rnd.randint(MAX_BODY - len(body) + 1, MAX_BODY + 4096)
        headers[2] = ('Content-Length', str(len(body)))
        expect = 413
    elif fault == 'cut short':
        headers[2] = ('Content-Length', str(len(body) + rnd.randint(1, 500)))
        expect = 400
    elif fault == 'no type':
        headers.pop(1)
        expect = 415
    elif fault == 'other type':
        headers[1] = ('Content-Type', rnd.choice(('text/plain', 'application/x-www-form-urlencoded', 'application/jsonx',
                                                   'json', 'application/json-patch+json', 'multipart/form-data')))
        expect = 415
    rnd.shuffle(headers)
    return path, headers, body, fault, expect


class FramingTests(Served):
    @forall(Gen(_framing), runs=240)
    def test_framing_size_and_type_are_checked_before_anything_is_kept(self, made):
        """docs/API.md: "Malformed HTTP framing, missing JSON Content-Type and oversized
        bodies are rejected", by the answers schema.py lists for them (400 framing,
        411 no length, 413 size, 415 type); a good body with a fault keeps nothing."""
        path, headers, body, fault, expect = made
        before = self.kept()
        status, reply = ask(self.port, 'PUT', path, body, headers, length=False)
        self.assertEqual(status, expect, (fault, reply))
        if status != 202:
            self.assertEqual(self.kept(), before)

    @forall(Gen(lambda rnd: rnd.choice(GOOD)), sampled(('sign', 'sign and zero', 'underscore')), runs=40)
    def test_a_length_that_is_not_plain_digits_is_malformed_framing(self, good, form):
        """HTTP's grammar for Content-Length is digits only, and docs/API.md says
        malformed framing is rejected: "+16" and "1_6" (both of which int() reads as
        16) are refused and nothing is kept."""
        path, body = good
        digits = str(len(body))
        value = {'sign': '+' + digits, 'sign and zero': '+0' + digits, 'underscore': digits[:-1] + '_' + digits[-1]}[form]
        before = self.kept()
        status, reply = ask(self.port, 'PUT', path, body, [('Host', '127.0.0.1'), ('Content-Type', 'application/json'),
                                                         ('Content-Length', value)], length=False)
        self.assertIn(status, (400, 411), (value, reply))
        self.assertEqual(self.kept(), before)


def _access(rnd):
    path, body = rnd.choice(GOOD)
    fault = rnd.choice(('host', 'host', 'no host', 'origin', 'token missing', 'token wrong', 'token right'))
    headers = [('Host', '127.0.0.1'), ('Content-Type', 'application/json')]
    if fault == 'host':
        headers[0] = ('Host', rnd.choice(('evil.example', '127.0.0.2', 'localhost.evil', 'localhost.', '[::2]', '0.0.0.0',
                                          '127.0.0.1.nip.io', '2130706433', '0x7f000001', 'example.com:27600', '192.0.2.20')))
    elif fault == 'no host':
        headers.pop(0)
    elif fault == 'origin':
        headers.append(('Origin', rnd.choice(('https://example.com', 'null', 'http://127.0.0.1:27602', 'http://localhost'))))
    elif fault == 'token wrong':
        headers.append(('Authorization', rnd.choice(('Bearer ' + TOKEN[:-1], 'Bearer ' + TOKEN + 'k', 'bearer ' + TOKEN, TOKEN, 'Basic a2s6a2s='))))
    elif fault == 'token right':
        headers.append(('Authorization', 'Bearer ' + TOKEN))
    return path, headers, body, fault


class AccessTests(Served):
    @forall(Gen(_access), runs=150)
    def test_a_write_from_outside_the_rules_is_refused_and_keeps_nothing(self, made):
        """docs/API.md: defaults bind only to loopback, browser cross-origin access is
        disabled, and every endpoint needs the bearer token when one is set: a good
        body with a foreign Host is 403, with an Origin 403, without the token 401."""
        path, headers, body, fault = made
        self.server.token = TOKEN if fault.startswith('token') else None
        before = self.kept()
        status, reply = ask(self.port, 'PUT', path, body, headers)
        expect = {'host': 403, 'no host': 403, 'origin': 403, 'token missing': 401, 'token wrong': 401, 'token right': 202}[fault]
        self.assertEqual(status, expect, (fault, headers, reply))
        if status != 202:
            self.assertEqual(self.kept(), before)


if __name__ == '__main__':
    unittest.main()
