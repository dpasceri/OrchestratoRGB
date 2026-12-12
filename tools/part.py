#!/usr/bin/env python3
"""Draw one part by itself, from the checkout, without a running viewer or any devices.

    python3 tools/part.py case-stand createCaseStand --out /tmp/stand
    python3 tools/part.py case-towers createTower --out /tmp/tower --setup /tmp/angles.json

A setup is JSON. Optional "args" follow three.js in the builder's argument list.
"paint" names an export called with three.js, the built view and "source".
"cameras" adds views to the four standard ones. For example
{"cameras":{"foot":{"size":[1200,800],"eye":[250,250,250],"target":[0,10,0],"fov":18}}}
looks at a foot from a corner. Millimetres in the root's own axes (its desk pose is
removed), vertical field in degrees, optional "centre" in pixels for a shifted lens.
The pictures go outside the checkout. Run under the memory cap in AGENTS.md.
"""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def request(module, builder, out, setup):
    if not re.fullmatch(r'case-[a-z0-9-]+', module) or not (ROOT / 'orchestratorgb/page' / (module + '.js')).is_file():
        raise ValueError('name a case module without its .js')
    if out.resolve().is_relative_to(ROOT):
        raise ValueError('keep pictures outside the checkout')
    if not isinstance(setup, dict) or not isinstance(setup.get('cameras', {}), dict):
        raise ValueError('the setup and its cameras must be objects')
    for name, camera in setup.get('cameras', {}).items():
        if not re.fullmatch(r'[a-zA-Z0-9_-]+', name):
            raise ValueError('a camera name takes letters, digits, underscores and hyphens')
        if not isinstance(camera, dict):
            raise ValueError(f'{name} needs a camera object')
        size = camera.get('size')
        if not isinstance(size, list) or len(size) != 2 or not all(type(v) is int and 0 < v <= 8192 for v in size):
            raise ValueError(f'{name} needs a size in pixels (width and height from 1 to 8192)')
        for field, length in [('eye', 3), ('target', 3), ('centre', 2)]:
            if field == 'centre' and field not in camera:
                continue
            values = camera.get(field)
            if not isinstance(values, list) or len(values) != length or not all(
                    type(v) in (int, float) and math.isfinite(v) for v in values):
                raise ValueError(f'{name} needs {length} numbers for {field}')
        if camera['eye'] == camera['target'] or type(camera.get('fov')) not in (float, int) or not 0 < camera['fov'] < 180:
            raise ValueError(f'{name} needs a distinct eye and target and a field of view between 0 and 180 degrees')
    return json.dumps(dict(module=module, builder=builder, out=str(out.resolve()), setup=setup))


def main():
    sys.path.insert(0, str(ROOT / 'tools'))
    from verify.page import drawing_env
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('module')
    parser.add_argument('builder')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--setup', type=Path)
    args = parser.parse_args()
    try:
        job = request(args.module, args.builder, args.out, json.loads(args.setup.read_text()) if args.setup else {})
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return subprocess.run(['node', str(ROOT / 'tools/part.mjs'), job], env=drawing_env(False), timeout=180).returncode


if __name__ == '__main__':
    sys.exit(main())
