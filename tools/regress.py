#!/usr/bin/env python3
"""Exact old/new float-list comparison; no hardware, no network.

python3 tools/regress.py /path/to/before/orchestratorgb /path/to/after/orchestratorgb [2000]
Each isolated interpreter seeds random once per scene and uses t=k*dt, dt=1/36;
a scene's own unseeded random.Random() streams are seeded by the order they are
made in, from 1 again for each scene, so two runs of the same code match.
Frames are streamed through pickle pipes, so the test uses constant memory.

This is the `scenes` surface of tools/verify/regress.py, drawn the way this command
has always drawn it: every scene's fans, no knobs. That tool compares every other
surface too (the desk, the keyboard, both PCs' new looks, the deck's pictures, the
stream), HEAD against the working tree by default.
"""
from functools import lru_cache
import importlib.util
from pathlib import Path
import shutil
import signal
import sys


@lru_cache(maxsize=None)
def _verify():
    path = Path(__file__).resolve().parent / 'verify' / 'regress.py'
    spec = importlib.util.spec_from_file_location('verify_regress', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    old, new = sys.argv[1:3]
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
    regress = _verify()
    run = regress.run_folder()

    def planned(old_names, new_names):
        regress.Live.checkpoint()           # a stop: never taken for a change
        assert old_names == new_names, "SCENES changed"

    def told(channel):
        regress.Live.checkpoint()
        if channel['only']:
            raise AssertionError("SCENES changed")
        if channel['differ'] or channel['longer']:
            frame = channel['first']['index'] if channel['first'] else channel['items']
            raise AssertionError(f"{channel['name']}: float buffer differs at frame {frame}")
        if channel['items'] != count:
            return              # a side stopped inside this scene: it is not said to be identical
        print(f"{channel['name']:10s} identical over {count} frames", flush=True)

    regress.Live.begin()
    try:
        trees = [regress.Tree(regress.tree_root(directory), directory, 0) for directory in (old, new)]
        result = regress.run_unit(Path(regress.__file__), regress.Unit('scenes', '', 1), trees[0], trees[1],
                                  count, run, legacy=True, on_channel=told, on_plan=planned)
        regress.Live.checkpoint()           # stopped (Ctrl-C, SIGTERM): the sides are gone, and so is the run
        for side in ('old', 'new'):
            if result[side].get('log'):
                sys.stderr.write(result[side]['log'])
            if result[side]['state'] != 'ran':      # why it failed: its error, and what it reached for
                for why in result[side].get('refused') or ():
                    sys.stderr.write(f'regress: a surface may not do this: {why}\n')
                if result[side].get('why'):
                    sys.stderr.write(result[side]['why'].rstrip() + '\n')
            assert result[side]['state'] == 'ran', "worker failed"
        print("ALL IDENTICAL")
    except regress.Stopped as stop:
        sys.exit(stop.code)
    finally:
        shutil.rmtree(run, ignore_errors=True)


if __name__ == "__main__":
    for number in (signal.SIGINT, signal.SIGTERM):      # a stop ends the sides, and main() then takes the folder with it
        signal.signal(number, lambda number, frame: _verify().Live.stop(128 + number))
    main()
