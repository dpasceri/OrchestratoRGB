"""The mapper tried on one PC, with a made-up slave: no real slave, hub, key or setting is touched.

    python3 tools/map_trial.py                 then open the page it names
    python3 tools/map_trial.py --seconds 60
    python3 tools/map_trial.py --case plain    the made-up slave in a case nobody has drawn (orchestratorgb/map/kinds.py)
    python3 tools/map_trial.py --own alone     a made-up PC on its own whose hubs the app drives: the page maps the PC it runs on
    python3 tools/map_trial.py --own master    ... that PC leading the made-up slave as well: the page maps either

It stands up, all on this machine's own address and in a folder that is thrown away:
a slave's side of the beat's line (beatlink.Listener) with a map of its own
(machine.Mapper) that has "found" the devices two real hubs reported; a master's
caller to it (leading.Slaves) with the master's own copy of that map (leading.Copy); the
app's API without hardware; and the viewer with the mapper's page. So the whole path a
click takes is the real one, page -> viewer -> app -> the sealed line -> the slave's two
files. Nothing comes back: the page shows the master's copy, on which the app does each
order as it goes out. At the end this says whether the slave's map and the copy agree.
Only the lights are missing: nothing here shows a test picture on a fan.

With --own the app also says it drives hubs of its own (ownshow.Shown, over a stand-in
for its keeper that holds no hub: Held), with a map of this PC's own in a folder of its
own, and the viewer is told its PC has the part `icue-link-hub`. The path of a click for that PC
is the real one too, and shorter: page -> viewer -> app -> this PC's own machine.Mapper
-> its two files. It goes on no line; with `alone` none is even made. At the end this
says what that map holds.

For agents changing the mapper (orchestratorgb/page/machine-map.js, fan_map.py, map_order.py,
leading.py, beatlink.py, machine.py, ownshow.py): this is how to see a change work
before a real slave, or a real hub, is asked. docs/MULTI_MACHINE.md, "The map over the
line".
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))        # the repository
from orchestratorgb.link import beat, beatlink, leading
from orchestratorgb.engine import ownshow
from orchestratorgb.map import machine      # noqa: E402
from orchestratorgb.engine.api import AppAPI, Server as AppServer      # noqa: E402
from orchestratorgb.page.fan_map import Server as ViewerServer      # noqa: E402
from orchestratorgb.engine.state import State      # noqa: E402
from orchestratorgb.engine.telemetry import Telemetry      # noqa: E402

# What two real hubs of a slave reported.
FOUND = ([(f'34CD-{channel}', 'qx', 34) for channel in (1, 2, 3, 4)] + [('34CD-13', 'titan', 20), ('34CD-14', 'cap', 24), ('34CD-25', 'other', 0)]
         + [('AB12-1', 'qx', 34), ('AB12-2', 'rx', 8), ('AB12-3', 'lx', 18), ('AB12-4', 'rx', 8), ('AB12-5', 'lx', 18), ('AB12-6', 'lx', 18),
            ('AB12-7', 'rx', 8)] + [(f'AB12-{channel}', 'lx', 18) for channel in (13, 14, 15, 16)])
# What a made-up PC's own hub reports: four fans, and a liquid cooler with its screen cap.
OWN_FOUND = [('C0DE-1', 'qx', 34), ('C0DE-2', 'qx', 34), ('C0DE-3', 'lx', 18), ('C0DE-4', 'rx', 8), ('C0DE-13', 'titan', 20), ('C0DE-14', 'cap', 24)]
LOOP = '127.0.0.1'


def settings():
    return {'theme': 'ember', 'theme_at': 1.0, 'brightness': 0.8, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}


class Held:
    """What the app's keeper is to whoever maps this PC's own devices (ownshow.Shown): a
    keeper that is live and holds a hub, and this PC's map worked on by machine.Mapper. No
    hub is behind it and no settings are played, so nothing here shows a test picture or
    a theme."""
    holds, gave_way, listener, following, cooled, live = 1, None, None, None, True, True

    def __init__(self, mapper):
        self.mapper = mapper

    def number(self):
        return None

    def dialled(self, listener):
        return None


def main(argv=None, say=print):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--seconds', type=float, help='stop by itself after this long')
    parser.add_argument('--port', type=int, default=0, help="the viewer's port (one is picked when not given)")
    parser.add_argument('--case', default='7000d', help="the made-up slave's kind of case, and the made-up PC's own")
    parser.add_argument('--own', choices=('alone', 'master'), help="a made-up PC whose own hubs the app drives: on its own, or leading the made-up slave too")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory() as folder:
        slaves = leading.Slaves()
        listener = caller = copy = mapper = None
        if args.own != 'alone':
            slave = Path(folder) / 'slave'
            slave.mkdir()
            machine.set_case(args.case, slave)
            mapper = machine.Mapper(slave)
            mapper.found(FOUND)
            key = beatlink.new_key()
            listener = beatlink.Listener(key, LOOP, LOOP, port=0, mapper=mapper).start()
            caller = beatlink.Caller(key, LOOP, settings, port=listener.port).start()
            master = Path(folder) / 'master'            # the master's copy starts as what that PC has, none of it placed
            leading.keep_map(LOOP, beat.told(args.case, [f'{name} {kind} {count}' for name, kind, count in FOUND]), master)
            copy = leading.Copy(LOOP, master)
            slaves.update({LOOP: caller}, {LOOP: copy})
        own = here = None
        if args.own:
            here = Path(folder) / 'own'                 # this PC's own folder: its map, nothing of it placed
            here.mkdir()
            machine.set_case(args.case, here)
            mine = machine.Mapper(here)
            mine.found(OWN_FOUND)
            own = ownshow.Shown(slaves.rate)
            own.keeper = Held(mine)
        app = AppServer((LOOP, 0), AppAPI(State(Path(folder) / 'settings.json'), Telemetry(), hardware=False, slaves=slaves, own=own))
        viewer = ViewerServer((LOOP, args.port), f'http://{LOOP}:{app.server_port}', layout_path=Path(folder) / 'layout.json',
                              sizes_path=Path(folder) / 'sizes.json', display_path=Path(folder) / 'displays.json',
                              **({'has': {'parts': ['icue-link-hub'], 'drawn': [], 'second': args.own == 'master'}} if args.own else {}))
        threads = [threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True) for server in (app, viewer)]
        for thread in threads:
            thread.start()
        say('the mapper, with ' + {None: 'a made-up slave', 'alone': 'a made-up PC whose own hubs the app drives',
                                   'master': 'a made-up PC whose own hubs the app drives, and its made-up slave'}[args.own]
            + f': http://{LOOP}:{viewer.server_port}/map')
        if mapper is not None:
            say(f"the made-up slave's map: {machine.map_file(slave)}")
        if here is not None:
            say(f"the made-up PC's own map: {machine.map_file(here)}")
        try:
            end = None if args.seconds is None else time.monotonic() + args.seconds
            while end is None or time.monotonic() < end:
                time.sleep(0.2)
        except KeyboardInterrupt:
            pass
        finally:
            if here is not None:
                say("this PC's own map as it was left: " + json.dumps(machine.read(here)['devices'], sort_keys=True))
            if mapper is not None:
                say('the map as it was left: ' + json.dumps(machine.read(slave)['devices'], sort_keys=True))
                time.sleep(0.3)             # the last order's way to the slave
                ours, theirs = copy.told(), mapper.report()
                same = ours is not None and [beat.device(row) for row in theirs['devices']] == ours['devices'] and theirs['case'] == ours['case']
                say("the slave's map and the master's copy of it say the same: " + ('yes' if same else 'NO'))
                say(f"the slave said nothing: {caller.numbers()['thrown']} bytes came from it")
            for server in (viewer, app):
                server.shutdown()
                server.server_close()
            if caller is not None:
                caller.stop()
                listener.stop()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
