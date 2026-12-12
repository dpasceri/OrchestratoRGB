"""A made-up PC's own things, for the tests that need a PC to have them.

What is one PC's own is never in the code (orchestratorgb/pc/config.py; docs/MULTI_MACHINE.md, "For
anyone's PC"): a test that needs a PC with launcher keys says which, here.

The checks' tools make up a PC of their own with the same launchers, parts and drawings
(SAMPLE_CONFIG and SAMPLE_BUILD in tools/verify/regress.py and tools/verify/fakes.py), written
out there again on purpose. A tool takes nothing from the tests: it is judged as HEAD has it,
from a folder that holds the tools alone. And the tests do not load a tool to learn what a PC
has.
tests/test_parts.py and tests/test_drawings.py hold the parts and the drawings of all three
alike. The board's name in the word for the memory is made up, and each file has its own.
"""
# the deck's three launcher keys, as controls.Controls keeps them: {deck key: (picture, what it opens)}.
# The pictures are three of the deck's own; the programs are made up.
LAUNCHERS = {3: ('claude', ('made-up-launcher', 'first')),
             4: ('terminal', ('made-up-launcher', 'second', '--new-window')),
             5: ('chatgpt', ('made-up-launcher', 'third'))}
# the same three as a PC's config.json says them
CONFIG_LAUNCHERS = [{'picture': picture, 'run': list(run)} for picture, run in LAUNCHERS.values()]
# a person's word that the PC's two lit memory sticks are a kind the app speaks to, as a PC's
# config.json says it (config.py, `ram`) and as config.check gives it back. The board's name is
# made up; the two places are where a real pair of such sticks stands.
CONFIG_RAM = {'kind': 'trident-z-rgb-ddr4', 'board': 'MADE-UP B550', 'addresses': ['0x73', '0x74']}
RAM = {**CONFIG_RAM, 'addresses': (0x73, 0x74)}
# every part the project knows, as a PC's config.json names them (its `parts`, each by its
# product): a made-up PC that has them all
PARTS = ['twelve-fans', 'galleon-100-sd', 'galleon-100-sd-deck', 'nightsword-rgb', 'it8297-strip', 'trident-z-rgb-ddr4',
         'st100-rgb', 'mm700-rgb', 'x570-aorus-xtreme', 'lt100-starter-kit', 'icue-link-psu', 'card-fans']
# every drawing of a thing the app lights nothing of, as a PC's build.json names them (its
# `drawn`): a made-up PC whose 3D page draws them all
DRAWN = ['board', 'memory', 'processor', 'card-top', 'card-middle', 'card-bottom', 'power-supply', 'monitor',
         'palm-rest', 'antenna', 'light-towers']
