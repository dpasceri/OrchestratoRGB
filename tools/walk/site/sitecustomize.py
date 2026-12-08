"""Loaded by every Python of a walk before anything else (tools/walk/pc.py puts this folder
on PYTHONPATH): where WALK_PC names a made-up PC, this program sees that PC
(walk_inside.py says how, and why that is safe). Then the next sitecustomize on the path
is loaded too, if there is one, so that this never takes another's place: the test
sandbox's guard, when a test runs a program of the walk."""
import os
import sys

if os.environ.get('WALK_PC'):
    import walk_inside
    walk_inside.install(os.environ['WALK_PC'])

_here = os.path.dirname(os.path.abspath(__file__))
for _folder in sys.path:
    _other = os.path.join(_folder or '.', 'sitecustomize.py')
    if os.path.abspath(_folder or '.') != _here and os.path.isfile(_other):
        import importlib.util
        _spec = importlib.util.spec_from_file_location('sitecustomize_next', _other)
        _module = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_module)
        break
