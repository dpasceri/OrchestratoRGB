"""Run the API and hardware engine as one supervised application."""
import argparse
from contextlib import ExitStack
import functools
import logging
import os
from pathlib import Path
import signal
import sys
import tempfile
import threading
import time

from ..pc import build


def named_folder(words):
    """The folder a command line names with --state-dir, as main() will read it, or None."""
    line = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    line.add_argument('--state-dir', type=Path)
    try:
        return line.parse_known_args(words)[0].state_dir
    except argparse.ArgumentError:      # a line main() refuses, in its own words
        return None


# This PC's build (build.py) is read by the files loaded below, as they are loaded (looks.py holds
# its tables from then on), long before main() reads the command line. So the folder that line
# names is told to the build here, ahead of every other file of the app. main() reads the line
# again, whole, and says in the log which build the app runs on. With no --state-dir the build is
# this PC's own.
build.use(named_folder(sys.argv[1:]))

from ..link import beat, leading
from ..devices import cardfans, case_strip, parts, plug_fans, psu, ram
from ..devices.deck import deck_press, dictation, numpad
from . import engine, ownshow
from ..pc import config
from ..map import fan_speeds
from .api import AppAPI, Server
from .state import State, STATE_DIR
from .telemetry import Telemetry, poll_hub, poll_hwmon

LOG = logging.getLogger(__name__)


class StopEvent(threading.Event):
    def __bool__(self):
        return self.is_set()


def _lock_instance_windows(stack, name):
    """"Only one of us runs", with what Windows has: one byte of a lock file locked
    through Windows' own C library (`msvcrt.locking`), without waiting. Windows lets go
    of it when the file is closed, also when the program is killed. The file is in
    XDG_RUNTIME_DIR when that is set, as on Linux, and otherwise in this user's
    %LOCALAPPDATA%\\rgb-hardware."""
    import msvcrt
    directory = os.environ.get('XDG_RUNTIME_DIR')
    directory = Path(directory) if directory else Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'rgb-hardware'
    directory.mkdir(parents=True, exist_ok=True)
    stream = stack.enter_context((directory / (name + '.lock')).open('a'))
    try:
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError as error:
        raise RuntimeError(f'{name} already owns the hardware') from error


def lock_instance(stack, name):
    if os.name == 'nt':           # Windows has no fcntl; Linux goes on exactly as below
        return _lock_instance_windows(stack, name)
    import fcntl                 # Linux's file lock, taken once at the start: this file loads without it
    directory = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
    directory.mkdir(parents=True, exist_ok=True)
    stream = stack.enter_context((directory / (name + '.lock')).open('a'))
    try:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        raise RuntimeError(f'{name} already owns the hardware') from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default=os.environ.get('RGB_API_HOST', '127.0.0.1'))
    parser.add_argument('--port', type=int, default=int(os.environ.get('RGB_API_PORT', '27600')))
    parser.add_argument('--token-file', type=Path, default=os.environ.get('RGB_API_TOKEN_FILE'))
    parser.add_argument('--state-dir', type=Path)
    parser.add_argument('--fps', type=engine.frame_rate, default=None,
                        help=f'fixed frame rate; by default {engine.PACED_FPS:g} on a PC with the twelve '
                             f'fans, otherwise {engine.FPS:g}')
    parser.add_argument('--no-hardware', action='store_true', help='API development with unavailable devices and isolated temporary state')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    stop = StopEvent()
    failed = []
    with ExitStack() as stack:
        state_dir = args.state_dir or STATE_DIR
        if args.no_hardware and args.state_dir is None:
            state_dir = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='rgb-api-')))
        if not args.no_hardware:
            lock_instance(stack, 'rgb-app')
        config.use(state_dir)           # this PC's own config is in the folder its settings are in
        # Which parts of the project's shelf this PC has (parts.py): its config's `parts`, read once, here.
        # A worker is started, a device opened and a light listed only for those; the state holds them
        # for the engine, the board chip's worker and the API.
        have = config.get()['parts']
        if have:
            LOG.info("this PC's parts: %s", ', '.join(have))
        else:
            LOG.warning("this PC's config names no parts, so nothing is lit, opened or written to: python3 -m "
                        'orchestratorgb.pc.found says which are here, and %s is where they are named', config.config_file())
        # This PC's build (build.py), as it was read when the files above were loaded: said here, where the
        # log is. A file that is wrong is not used at all, and the sample build stands in its place.
        built = build.held()
        for problem in built.problems:
            LOG.warning("this PC's build is wrong, so the sample build is used and nothing of %s: %s", built.path, problem)
        if built.own:
            LOG.info("this PC's build: %s", built.path)
        state = State(state_dir / 'settings.json', have)
        telemetry = Telemetry(have)
        # presses on the case viewer's drawn deck: checked by the API, taken by the deck
        presses = deck_press.Presses()
        # the master's paired slaves, for the mapper: told by the beat's thread, asked by the API
        slaves = leading.Slaves()
        # this PC's own mapped devices, however each is plugged in (a part of parts.MAPPED), for the API and whoever
        # draws them (ownshow.Shown) (its map is the mapper's to work on too, at the rate the slaves' orders have: one
        # rate for every order)
        own = ownshow.Shown(slaves.rate) if parts.mapped(have) and not args.no_hardware else None
        api = AppAPI(state, telemetry, hardware=not args.no_hardware, presses=presses, slaves=slaves, own=own)
        token = args.token_file.read_text().strip() if args.token_file else None
        server = Server((args.host, args.port), api, token)
        stack.callback(server.server_close)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        workers = []

        def start(name, target, *values):
            def guarded():
                try:
                    target(*values)
                    if not stop.is_set():
                        raise RuntimeError(f'{name} exited unexpectedly')
                except BaseException:
                    LOG.exception('%s failed', name)
                    failed.append(name)
                    stop.set()
            thread = threading.Thread(name=name, target=guarded, daemon=True)
            thread.start()
            workers.append(thread)

        start('api', server.serve_forever, 0.25)
        if not args.no_hardware:
            fans, power = 'twelve-fans' in have, 'icue-link-psu' in have
            # The twelve fans' hub is the app's own to take (the keeper, started below), and the engine paints it:
            # the stage is where the two meet, one object handed to both. What the keeper reads of the hub once a
            # second (the fans' speeds, its temperatures and, where the PC has `icue-link-psu`, the watts of the
            # power supply behind it) is kept in `heard` for the API; the keeper asks a power supply only where
            # the stage has one.
            stage = engine.Hub(timed=telemetry.hub_latency.answered) if fans else None
            heard = psu.Heard()
            if fans:
                stage.heard = heard
                stage.watts = power
                start('hub-control', poll_hub, state, telemetry, stop, stage)
            start('hwmon', poll_hwmon, telemetry, stop)     # the kernel's own sensors, read and never written: any PC's
            if fans or power:
                # what the hub said, told once a second: the fans' sensors, the frames the hub took, and the power
                # supply's readings with the file kept of them, only where the PC has one
                start('hub-readings', functools.partial(
                    psu.run, stop, heard, (lambda value: telemetry.put('psu', value)) if power else None,
                    lambda channels: telemetry.put('link_sensors', {'updated_unix': time.time(), 'channels': channels}),
                    lambda per_s: telemetry.put('hub_frames', {'updated_unix': time.time(), 'per_s': per_s}),
                    psu.DEFAULT_OUTPUT if power else None, stage.frames if fans else None))
            # The fans chained on the second plug of the board's light chip, as the config says them (`chain`): devices of
            # this PC's map, lit by the keeper below and sent by the chip's one worker. config.check leaves the part out
            # where no chain is right, so a PC with the part has one.
            said = config.get()['chain']
            chain = plug_fans.Chain(said) if 'it8297-fans' in have and said is not None else None
            if 'it8297-strip' in have or 'x570-aorus-xtreme' in have or chain is not None:     # one chip, one worker: it writes the share the state holds
                start('case-strip', case_strip.run, stop, state, telemetry, *(() if chain is None else (chain,)))
            if 'trident-z-rgb-ddr4' in have:
                start('ram', ram.run, stop, state, telemetry)
            # the real app alone is handed the number pad's way to type (numpad.py)
            # the show's clock: one for this machine's own lights and for the beat to its slaves, so a look
            # written the timetable way shows the same moment here and there. The wall clock is read once, here.
            try:
                show = beat.ShowClock(time.time, time.monotonic)
            except ValueError as error:         # a wall clock that is not set: this machine's lights go by their own time
                show = None
                LOG.warning('no show clock: %s', error)
            api.show = show                     # ... and for the screen saver's picture, which asks the app (GET /v1/show)
            # the fans' dial reaches the slaves' fans too while they are on it (controls.py): whether
            # they are, and the speed to show for them, worked out here since nothing comes back from a slave
            # Tornado Mode (tornado.py) puts every fan at its most: the hub's through the keeper below,
            # a slave's through the beat below, the graphics cards' through their helper, which the
            # real app alone is handed (cardfans.py); without the helper installed they stay their own,
            # and on a PC whose parts do not name them nothing is ever sent to a helper
            cards = cardfans.Cards() if 'card-fans' in have else cardfans.NoCards()
            if 'card-fans' in have:
                start('card-fans', cardfans.run, stop, state, cards)
            # the deck's way to this PC's dictation service, where its config names one (dictation.py): with none,
            # the deck has no dictation key and the engine no way to a service. And the deck's wallpaper page
            # follows the screen saver by itself (wallpaper.py): only here, in the app itself
            start('lighting', functools.partial(engine.run, line=dictation.Line.of(config.get()['dictation']),
                                                follows=True),
                  state, telemetry, stop, args.fps, presses, numpad.Typer(), show,
                  slaves.dial, fan_speeds.Second(slaves, state_dir / 'fan-sizes.json'), cards.ready, stage)
            if fans:
                # The twelve fans' hub, taken by the app itself (keeper.py, "The engine's picture"): the keeper
                # holds it, sends it the engine's frames and the Time Warp they ask, turns each fan at its own
                # number by this PC's settings and reads it once a second. While another program holds the hub
                # (a hub service that runs or is set to start) it takes nothing, lights no fan and says so, here
                # and in the fans' health. Its log is keeper.log in this PC's folder.
                LOG.info("the twelve fans' hub is the app's own to take: what it does with it is said in %s",
                         state_dir / 'keeper.log')
                start('hubs', functools.partial(ownshow.run, stop, state_dir, lambda: telemetry.playing, show, None,
                                                state.fan_number, stage=stage, own_each=state.fan_numbers))
            if parts.mapped(have):
                # This PC's own mapped devices, lit by the app itself (ownshow.py): the keeper, one more worker beside
                # the engine. It is handed what the engine says it plays and the show's one clock, so these lights, the
                # engine's and a slave's show the same moment. Its log is keeper.log in this PC's folder.
                # Where the config names `icue-link-hub` it takes this PC's own iCUE LINK hubs, whose fans and pump
                # are the keeper's from then on, by its own rule; it is handed this PC's own fan number for them, as
                # the state has it for the fans that are this PC's (fan_number: the settings' fan_percent, which a
                # deck's dial sets where there is a deck, and 100 while Tornado Mode blows), and turns the fans at it
                # only where no hub has a liquid cooler. Where it does not, the keeper looks for no hub and opens none.
                # Where the config names `it8297-fans` it lights the fans on the board's plug too (`chain`).
                hubs = 'icue-link-hub' in have
                LOG.info("this PC's own %s the app's own to %s: what it does with them is said in %s",
                         *(('hubs are', 'take') if hubs else ('mapped devices are', 'light')), state_dir / 'keeper.log')
                start('hubs', functools.partial(ownshow.run, stop, state_dir, lambda: telemetry.playing, show, own, state.fan_number,
                                                **({} if hubs else {'find': lambda: ()}), plug=chain))
            # the master's settings to its slaves; on a PC that is on its own it does nothing (leading.py)
            start('beat', functools.partial(leading.run, slaves=slaves, show=show, fans=state.second_percent,
                                            tornado=lambda: state.blast), stop, telemetry)
        LOG.info('RGB API listening on http://%s:%s (hardware=%s)', args.host, server.server_port, not args.no_hardware)
        try:
            stop.wait()
        finally:
            stop.set()
            state.changed.set()
            server.shutdown()
            for thread in workers:
                thread.join(timeout=12)
                if thread.is_alive():
                    LOG.error('%s did not stop within its shutdown window', thread.name)
                    failed.append(thread.name)
        return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
