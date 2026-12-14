"""OpenAPI contract for small clients; served at /openapi.json."""
from .. import __version__
from ..devices.deck import deck_press
from ..link import map_order
from ..themes.anims import SCENES
from .state import LIGHTS


def document(lights=None):
    """lights: the lights of the PC this is served on (state.State.lights), named where a
    light's id is taken; not told, every light the project knows."""
    lights = LIGHTS if lights is None else lights
    color = {'type': 'array', 'minItems': 3, 'maxItems': 3,
             'items': {'type': 'integer', 'minimum': 0, 'maximum': 255}}
    brightness = {'type': 'integer', 'minimum': 0, 'maximum': 100}
    percent = {'type': 'integer', 'minimum': 10, 'maximum': 100}
    light = {'oneOf': [
        {'type': 'object', 'additionalProperties': False, 'required': ['mode'],
         'properties': {'mode': {'enum': ['scene', 'off', 'onboard']}, 'brightness_percent': brightness}},
        {'type': 'object', 'additionalProperties': False, 'required': ['mode', 'color'],
         'properties': {'mode': {'const': 'solid'}, 'color': color, 'brightness_percent': brightness}},
        {'type': 'object', 'additionalProperties': False, 'required': ['mode', 'pixels'],
         'properties': {'mode': {'const': 'pixels'}, 'pixels': {'type': 'array', 'items': color, 'maxItems': 146},
                        'brightness_percent': brightness}}],
        'description': 'pixels must have exactly the device led_count entries; deck-lcd supports scene, off and solid only; '
                       'onboard (keyboard, mouse, headset-stand, mousepad, light-towers and board) leaves the device on its own '
                       'lighting: the keyboard\'s, the stand\'s, the mouse\'s, the mousepad\'s and the light towers\' own stored lighting, '
                       'the board chip\'s own colour cycle.'}
    fans = {'type': 'object', 'additionalProperties': False, 'required': ['percent'], 'properties': {'percent': percent},
            'description': 'A fan is never set under 20 percent: a lower number is kept and sent as 20.'}
    controls = {'type': 'object', 'additionalProperties': False, 'minProperties': 1,
                'properties': {'brightness_percent': brightness, 'fan_percent': percent,
                               'scene': {'enum': sorted(SCENES)}}}
    def response(text):
        return {'description': text, 'content': {'application/json': {'schema': {'type': 'object'}}}}
    def operation(summary, body=None, parameter=None):
        result = {'summary': summary, 'responses': {
            '202' if body else '200': response('Desired state saved; hardware applies asynchronously' if body else 'Current observations'),
            '401': response('Token required'), '403': response('Untrusted browser origin or host'),
            '404': response('Unknown endpoint or device'), '422': response('Invalid input'),
            '500': response('Internal error')}}
        if body:
            result['requestBody'] = {'required': True, 'content': {'application/json': {'schema': body}}}
            result['responses'].update({str(code): response(description) for code, description in
                ((400, 'Invalid HTTP framing'), (408, 'Body timeout'), (411, 'Content-Length required'),
                 (413, 'Body exceeds 64 KiB'), (415, 'JSON Content-Type required'), (503, 'Profile validation unavailable'))})
        if parameter:
            result['parameters'] = [{'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'enum': parameter}}]
        return result
    gets = {'/health': 'API health and hardware engine status', '/v1/state': 'All desired state and observations',
            '/v1/controls': 'All desired state: controls, fans and lighting', '/v1/scenes': 'Scene names',
            '/v1/psu': 'Validated PSU DC output watts; unavailable is null',
            '/v1/sensors': 'Kernel temperatures, voltages, fan RPM, frequencies and power',
            '/v1/fan-profiles': 'Always empty: the app keeps no fan curves', '/v1/devices': 'Devices and capabilities',
            '/v1/fans': 'Case, PSU and GPU fans; fan_speed capability identifies writable case fans',
            '/v1/lighting': 'Lighting settings and recent rendered colors',
            '/v1/deck': "Stills of the Stream Deck keys' own pictures, made once per picture; no presses",
            '/v1/deck/screen': "A still of the Stream Deck's screen, made when asked, at most once a second",
            '/v1/machines': "This master's paired slaves as the mapper sees them: each one's number, whether its line is up, and its map as it last told it",
            '/v1/own': "This PC's own mapped devices (on its own iCUE LINK hubs, on the board's light plug): where its map puts each, and what their lights stand on; null on a PC that has none",
            '/v1/show': "The show's clock, for a program on this PC that draws with the lights: the show time at a reading of this PC's stopwatch (time.monotonic); null where the app has no show clock",
            '/openapi.json': 'This OpenAPI document'}
    paths = {path: {'get': operation(summary)} for path, summary in gets.items()}
    paths['/v1/devices/{id}'] = {'get': operation('One device')}
    paths['/v1/devices/{id}']['get']['parameters'] = [
        {'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'string'},
         'description': 'An ID from /v1/devices, including discovered gpu-PCI_ADDRESS devices'}]
    paths['/v1/lighting/{id}'] = {'get': operation('One light', parameter=list(lights)),
                                'put': operation('Replace one light setting', light, list(lights))}
    paths['/v1/fans/{id}'] = {'put': operation('Set one fan duty or existing curve', fans,
                                             [key for key in lights if key.startswith('fan-')])}
    # A press on the case viewer's drawn deck: exactly one of these (deck_press.py).
    dial = {'type': 'string', 'enum': list(deck_press.DIALS)}
    press = {'oneOf': [
        {'type': 'object', 'additionalProperties': False, 'required': ['key'],
         'properties': {'key': {'type': 'string', 'enum': sorted(deck_press.KEYS)}}},
        {'type': 'object', 'additionalProperties': False, 'required': ['dial', 'turn'],
         'properties': {'dial': dial, 'turn': {'type': 'integer', 'minimum': -deck_press.TURN, 'maximum': deck_press.TURN,
                                               'not': {'const': 0}}}},
        {'type': 'object', 'additionalProperties': False, 'required': ['dial', 'press'],
         'properties': {'dial': dial, 'press': {'const': True}}}],
        'description': f'What the key showed, never a key number; the app keys and the monitor and screen saver keys '
                       f'cannot be pressed; both dials turn as their knobs. UTF-8 JSON, one object, at most {deck_press.MAX_BODY} bytes, no '
                       f'name twice. Does what the same press on the real deck does. docs/VIEWER_API.md has the contract.'}
    paths['/v1/deck/press'] = {'post': {
        'summary': 'Press the deck as the case viewer\'s drawn deck does',
        'requestBody': {'required': True, 'content': {'application/json': {'schema': press}}},
        'responses': {'200': response('{"ok": true}: accepted; the lights follow on the stream'),
                      '401': response('Token required'), '403': response('Untrusted browser origin or host'),
                      '422': response('{"ok": false, "error": "refused"}: a shape, name or body not allowed'),
                      '429': response(f'{{"ok": false, "error": "busy"}}: more than {deck_press.RATE:g} a second'),
                      '503': response('{"ok": false, "error": "unavailable"}: no deck open, or no hardware')}}}
    # An order from the mapper to one slave, or to this PC itself where it has devices on its own map: exactly one of these (map_order.py).
    name = {'type': 'string', 'pattern': '^[0-9A-F]{4}-[0-9]{1,2}$'}
    slave = {'type': 'string', 'enum': [*map_order.MACHINES, map_order.THIS_PC]}
    shape = lambda order, fields: {'type': 'object', 'additionalProperties': False, 'required': ['machine', 'order', *fields],
                                   'properties': {'machine': slave, 'order': {'const': order}, **fields}}
    order = {'oneOf': [
        shape('test', {'picture': {'type': 'string', 'enum': ['all', 'one', 'split', 'off']},
                       'device': {'type': 'string', 'pattern': '^([0-9A-F]{4}-[0-9]{1,2})?$'},
                       'minutes': {'type': 'integer', 'minimum': 1, 'maximum': 60}}),
        shape('entry', {'device': name, 'place': {'type': 'string', 'pattern': '^[a-z][a-z0-9-]{0,11}$'},
                        'facing': {'type': 'string', 'enum': ['out', 'in']}, 'turn': {'type': 'integer', 'minimum': 0, 'maximum': 359},
                        'layer': {'type': 'string', 'enum': ['outer', 'inner']}}),
        shape('forget', {'device': name}),
        shape('air', {'device': name, 'air': {'type': 'string', 'enum': ['intake', 'exhaust', '']}})],
        'description': f'One order for one slave, by its number on this master: ask for its map, order one of the map\'s test '
                       f'pictures (never a colour or a frame), say where one device sits, or that it sits nowhere. UTF-8 JSON, one '
                       f'object, at most {map_order.MAX_BODY} bytes, no name twice. docs/MULTI_MACHINE.md, "The map over the line". '
                       f'`machine` may also be "{map_order.THIS_PC}": this PC itself, where the app drives its own fan '
                       f'hubs. Such an order is done on this PC\'s own map and goes on no line.'}
    paths['/v1/machines/order'] = {'post': {
        'summary': 'Send one order from the mapper to one slave over the beat\'s line, or do one on this PC\'s own map',
        'requestBody': {'required': True, 'content': {'application/json': {'schema': order}}},
        'responses': {'200': response('{"ok": true}: it waits for the line; the slave\'s map in /v1/machines shows what came of it. '
                                      'For this PC itself: it is done, and /v1/own shows the map'),
                      '401': response('Token required'), '403': response('Untrusted browser origin or host'),
                      '422': response('{"ok": false, "error": "refused"}: a shape, name or body not allowed; for this PC itself also '
                                      'what its map refuses, and any such order where the app drives no hubs of its own'),
                      '429': response(f'{{"ok": false, "error": "busy"}}: more than {map_order.RATE:g} a second'),
                      '503': response('{"ok": false, "error": "unavailable"}: no such slave, no line to it, or it needs an update; '
                                      'for this PC itself, no hub of its own is held right now')}}}
    for path, schema, summary in (('/v1/controls', controls, 'Update controls; global fan_percent clears individual overrides'),
                                  ('/v1/fans', fans, 'Set every case fan; never includes PSU'),
                                  ('/v1/lighting', {'type': 'object', 'minProperties': 1,
                                                    'propertyNames': {'enum': list(lights)}, 'additionalProperties': light},
                                   'Atomically replace settings for a group of lights')):
        paths[path]['put'] = operation(summary, schema)
    return {'openapi': '3.1.0', 'info': {'title': 'RGB hardware API', 'version': __version__,
                                      'description': 'One engine. Durable desired state, asynchronous commands, timestamped observations. See docs/API.md for units and freshness.'},
            'servers': [{'url': '/'}], 'paths': paths,
            'components': {'securitySchemes': {'bearerAuth': {'type': 'http', 'scheme': 'bearer'}}},
            'security': [{}, {'bearerAuth': []}]}
