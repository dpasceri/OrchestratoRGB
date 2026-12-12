"""Every module this project comes with, as the code's own shelves have them.

    python3 -m orchestratorgb.modules     the list, group by group, as docs/PARTS.md groups it

A module is what is the same on every PC that has it: a part the app drives, a kind of fan
or of case the map knows, a drawing of a product, a theme's look, a scene of the engine.
Which of them one PC has, and where each stands there, is that PC's own: its config says
which parts it has (config.py), its build which things its 3D page draws besides, where
they stand and what they are called (build.py). A module that is not here is made by the
person's own agent, in its own checkout of the project, as code under the project's checks
(docs/ADDING.md).

Each group is read from its shelf as the command runs, and from nothing else:

    device drivers        parts.SHELF, with the lights each part brings
    fan kinds             kinds.KINDS
    cases                 kinds.CASES, in kinds.ABOUT's words
    drawings              drawings.BROUGHT, drawings.SHELF and drawings.SECOND_PC
    graphics cards        build.CARD_MODELS, by drawings.CARDS' names for them
    a slave in the 7000D  build.SECOND_PC
    themes                rig.THEMES
    scenes                anims.SCENES

docs/PARTS.md says what each one is, its file and how sure it is. A device the project knows
by name and has not added is on another list: python3 -m orchestratorgb.devices.known prints it.

It only reads the code. It opens no device, asks nothing of the network and reads nothing of
this PC's own folder: main() names the folder the sample build comes in, which holds no
build.json, before the shelves are loaded (the files they load read a build as they load,
build.py), and nothing it prints comes from a build.
"""
import sys

from .pc import build


def _lights(lights):
    """A part's lights in a few words: each by its name, with how many it has; for a part with
    many, their names and how many they have in all."""
    if not lights:
        return 'none'
    if len(lights) > 3:
        return f'{", ".join(lights)}, {sum(lights.values())} in all'
    return ', '.join(f'{name} {count}' for name, count in lights.items())


def groups():
    """[(a group's heading, [(a module's name, what it is, in words)])], in docs/PARTS.md's order,
    each group from its shelf."""
    from .themes import anims, rig
    from .page import drawings
    from .devices import parts
    from .map import kinds        # here, so that main() has said which build they load with

    def drawing(name):
        if name in drawings.BROUGHT:
            brought = drawings.BROUGHT[name]
            return f'{brought.says}. Brought by ' + ' or '.join(f'"{part}"' for part in brought.parts) + ' in a config\'s "parts"'
        if name in drawings.CARD_SLOTS:         # which card a slot's drawing is, is a PC's build's (its "cards")
            slot, printed = drawings.CARD_SLOTS[name]
            says = f"a graphics card in that board's {slot} slot ({printed}), of the model a PC's build names for it"
        else:
            says = drawings.SHELF[name].says
        needs = drawings.SHELF[name].needs
        return f'{says}. Named in a build\'s "drawn"' + (f'; drawn only with {" and ".join(map(drawings.how, needs))}' if needs else '')

    def kind(of):
        count, rings = sum(ring.count for ring in of.rings), len(of.rings)
        seen = 'their order was seen on a real one' if of.sure else 'their order has been seen by nobody'
        if not count:               # a plain fan (kinds.PLAIN): as many lights as its owner says it has
            return (f'{of.name}: one ring of as many lights as it has, said where it is plugged in (the config\'s "chain" '
                    f'for fans on a plug of the board\'s light chip); {seen}')
        return f'{of.name}: {count} lights in {rings} ring{"s" if rings > 1 else ""}; {seen}'

    return [
        ('Device drivers: the parts a config may name in "parts", each by its product (orchestratorgb/devices/parts.py), with the lights '
         'it brings, by name and how many each has.',
         [(name, f'{part.says}. Lights: {_lights(part.lights)}') for name, part in parts.SHELF.items()]),
        ('Fan kinds the map knows: what a hub may say a device on it is, and a plain fan of each size, as one on a plug of '
         "the board's light chip is (orchestratorgb/map/kinds.py, KINDS).",
         [(name, kind(of)) for name, of in kinds.KINDS.items()]),
        ("Cases the map knows: what a PC's map may say its case is (orchestratorgb/map/kinds.py, CASES; python3 -m orchestratorgb.map.machine cases).",
         [(name, kinds.ABOUT[name]) for name in kinds.CASES]),
        ("Drawings of product models: what the 3D page can draw, and how each comes to stand on a PC's page "
         '(orchestratorgb/page/drawings.py; a build may name in "drawn" those of build.DRAWINGS).',
         [(name, drawing(name)) for name in (*drawings.BROUGHT, *drawings.SHELF)]
         + [(drawings.SECOND_PC, 'a slave beside the desk, with what its own map lists: drawn where this PC is its master and '
                                 'holds a copy of that map. Named by no config or build')]),
        ('The graphics cards the 3D page has a model of: the names a build gives a slot in "cards" (orchestratorgb/pc/build.py, '
         'CARD_MODELS).',
         [(name, drawings.CARDS[name].says) for name in build.CARD_MODELS]),
        ('What the 3D page can stand in a slave drawn in the 7000D, and how it stands: for each place, the names a build '
         'may give it in "second-pc" (orchestratorgb/pc/build.py, SECOND_PC).',
         [(place, ' or '.join(names)) for place, names in build.SECOND_PC.items()]),
        ("Themes with a look for a PC's own map (orchestratorgb/themes/rig.py, THEMES): each in a file of its own, with its Look for a "
         "mapped PC and its Scene for the engine's own lights.",
         [(theme, f'orchestratorgb/themes/{theme}/look.py') for theme in rig.THEMES]),
        ("The engine's scenes, by the name the API chooses one by (orchestratorgb/themes/anims.py, SCENES): each a class whose docstring "
         'says what it is.',
         [(name, f'{scene.__name__}, in {scene.__module__.replace(".", "/")}.py') for name, scene in anims.SCENES.items()]),
    ]


def lines():
    """The list for a person: a line of what it is, a heading for each group and a line for each
    module in it, and where the devices not added yet are listed."""
    said = groups()
    wide = max(len(name) for _, rows in said for name, _ in rows)
    yield ("The modules this project comes with, read from the code's own shelves; docs/PARTS.md says what each one is, "
           "its file and how sure it is. Which of them a PC has, and where each stands there, is that PC's own: its "
           'config.json and its build.json.')
    for heading, rows in said:
        yield ''
        yield heading
        for name, words in rows:
            yield f'  {name:<{wide}}  {words}'
    yield ''
    yield ('A device the project knows by name and has not added yet is listed by python3 -m orchestratorgb.devices.known, and '
           'docs/ADDING.md says how one is added.')


def main(argv=None, say=print):
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        say(__doc__.strip())
        return 0 if argv == ['--help'] else 2
    build.use(build.SAMPLE.parent)      # the folder the sample comes in, which holds no build.json: no PC's is read
    for line in lines():
        say(line)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
