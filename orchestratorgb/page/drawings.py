"""The project's shelf of drawings: every thing the 3D page can stand on a PC's desk, by name.

docs/MULTI_MACHINE.md, "For anyone's PC". Every drawing ships, and each one shows on the
page of a PC that has the thing. Which things a PC has is that PC's own, said in its config
(config.py, `parts`) and its build (build.py, `drawn`):

    BROUGHT   a part the app drives brings its own drawing: a PC whose config's `parts` names
              the keyboard has the keyboard drawn. Nothing more is to be said for these. A PC
              with devices on its own map (a part of parts.MAPPED: its own hubs, fans on a plug
              of its board's light chip) has itself drawn, `own-pc`: its case and those
              devices, as its own map has them (machine.py; the viewer tells the page that map
              on its stream, fan_map.Server.own_entry).
    SHELF     a thing the app lights nothing of (the board itself, a graphics card, the
              monitor) is drawn where the build's `drawn` names it, a list of the names
              below (build.DRAWINGS has the same).

    python3 -m orchestratorgb.pc.found     which of them can be seen on this PC, touching none of them

A drawing that stands in another is drawn only where that other stands (`needs`): a
graphics card in the board's slot, the board in the case. Two lit parts have no drawing of
their own and show in another's: the case strip (`it8297-strip`) is the FRAME 5000D's front
light line and the ring of its power button, and the lit memory (`trident-z-rgb-ddr4`)
stands in the drawn board's slots. Where that other is not drawn, their lights are in the
page's list and nowhere else, as every light is that the page has no drawing for.

The viewer works out what stands (stands()), with the config's parts as they are when a page
asks, and tells the page before it builds anything (fan_map.py: `desk` in GET /api/topology).
The page builds those and nothing else (case-desk.js, which knows the same names: PAGE below).

The shelf's order is the order the names are printed and checked in: a drawing comes after
whatever it needs.

Which graphics card stands in which of the board's slots is one PC's own, said in its build
(build.py, `cards`): the three card drawings say the card the build names for their slot
(CARDS has the cards the page has a model of).

Stdlib only. Nothing here reads a device or which PC this is, and the one file read is the
build, as this file is loaded.
"""
from collections import namedtuple

from ..pc import build
from ..devices import parts as shelf

# says: the thing in a line, by its maker's name, for the person who is asked whether they
# have it. parts: the parts any one of which brings the drawing.
Brought = namedtuple('Brought', 'says parts')
# needs: the drawings it stands in or at, by name (BROUGHT's or SHELF's): it is drawn only
# where each of them stands.
Drawing = namedtuple('Drawing', 'says needs')
# A graphics card the page has a model of, by the page's own name for it (case-gpus.js,
# GPU_MODELS; build.CARD_MODELS has the names). says: the card by its maker's name. maker: its
# maker's two PCI ids for that model, by which found.py knows one among a PC's cards.
Card = namedtuple('Card', 'says maker')
CARDS = {
    'turbo': Card('ASUS Turbo Radeon AI PRO R9700', ('1043', '0626')),
    'powercolor': Card('PowerColor Radeon AI PRO R9700', ('148c', '2443')),
}
# The slots of the board a card is drawn in, top to bottom, by the drawing's name: the slot in
# a word, and by the name printed on the board.
CARD_SLOTS = {'card-top': ('top', 'PCIEX16'), 'card-middle': ('middle', 'PCIEX8'), 'card-bottom': ('bottom', 'PCIEX4')}
NTH = ('', 'second ', 'third ')         # a card's place among the cards alike above it, in words


def card_places(cards):
    """{drawing: (the card's model, its place among the cards of that model, from 1, the slot in
    a word, the slot's name on the board)} for each of CARD_SLOTS, top to bottom. `cards` is a
    build's: {drawing: model}."""
    seen, places = {}, {}
    for name, (slot, printed) in CARD_SLOTS.items():
        model = cards[name]
        seen[model] = seen.get(model, 0) + 1
        places[name] = (model, seen[model], slot, printed)
    return places


def card_drawings(cards):
    """The three card drawings of the shelf for a build's `cards`, each saying the card that
    build names for its slot."""
    drawn = {}
    for name, (model, nth, slot, printed) in card_places(cards).items():
        card = CARDS[model].says
        what = f"{'an' if card[0] in 'AEIOU' else 'a'} {card} graphics card" if nth == 1 else f'a {NTH[nth - 1]}{card}'
        drawn[name] = Drawing(f"{what} in that board's {slot} slot ({printed})", ('board',))
    return drawn

BROUGHT = {
    'frame-5000d': Brought('the Corsair FRAME 5000D case with the twelve fans in it, its front light line and its power button',
                           ('twelve-fans',)),
    # The same place on the page as the FRAME 5000D, for a PC whose fans are those of its own map: the two are never
    # one PC's (a config never has a part of parts.MAPPED with `twelve-fans`), and the page stands this one only where that
    # one is not.
    'own-pc': Brought("this PC in the case its own map names (the one drawn for that kind of case, or a plain box), with the fans "
                      'and the cooler of its own map where the map puts each, however each is plugged in', shelf.MAPPED),
    # A drawing's name is the page's own (case-desk.js, DRAWS), and a part's is its product's (parts.py): the keyboard's
    # drawing is `keyboard`, brought by the part `galleon-100-sd` or by its deck's.
    'keyboard': Brought('the Corsair GALLEON 100 SD keyboard with its Stream Deck', ('galleon-100-sd', 'galleon-100-sd-deck')),
    'mouse': Brought('the Corsair NIGHTSWORD RGB mouse', ('nightsword-rgb',)),
    'mousepad': Brought('the Corsair MM700 RGB mousepad, the Extended 3XL', ('mm700-rgb',)),
    'headset-stand': Brought('the Corsair ST100 RGB headset stand', ('st100-rgb',)),
    'light-towers': Brought('the two Corsair iCUE LT100 Smart Lighting Towers of the starter kit', ('lt100-starter-kit',)),
}
SHELF = {
    'board': Drawing('the Gigabyte X570 AORUS XTREME motherboard, in the FRAME 5000D', ('frame-5000d',)),
    'memory': Drawing("the memory sticks the PC's own memory table lists, in that board's four slots (a G.Skill Trident Z RGB "
                      'and a Ripjaws V as themselves, any other as a plain stick)', ('board',)),
    'processor': Drawing("the AMD Ryzen 9 5900XT in that board's socket (no cooler is drawn on it)", ('board',)),
    **card_drawings(build.get()['cards']),          # card-top, card-middle, card-bottom: the card this PC's build names for each slot
    'power-supply': Drawing('the Corsair HX1500i SHIFT power supply, in the FRAME 5000D', ('frame-5000d',)),
    'monitor': Drawing('the LG UltraGear 39GX950B monitor, on the desk', ()),
    'palm-rest': Drawing("the GALLEON 100 SD's palm rest, at the keyboard's front edge", ('keyboard',)),
    'antenna': Drawing('the Home Assistant Connect ZWA-2 Z-Wave antenna, on the desk', ()),
}
NAMES = tuple(SHELF)
# The other PC beside this one, with what its own map lists: drawn where this PC is a
# master that holds a copy of a slave's map (fan_map.leads_a_mapped_pc). No config names it.
SECOND_PC = 'second-pc'
# Every name the page is told, in the order it is told them (case-desk.js, DRAWS).
PAGE = (*BROUGHT, *SHELF, SECOND_PC)


def named(names):
    """Those of `names` that are on the shelf, each once, in the shelf's order. One name by
    itself is that one drawing."""
    names = (names,) if isinstance(names, str) else tuple(names)
    return tuple(name for name in NAMES if name in names)


def brought(parts):
    """The drawings the parts named bring, in BROUGHT's order."""
    parts = shelf.named(parts)
    return tuple(name for name, drawing in BROUGHT.items() if any(part in parts for part in drawing.parts))


def stands(parts=None, drawn=None, second=False):
    """The names of the drawings that stand on a PC's page, in PAGE's order: those its
    `parts` bring, those of its `drawn` whose needs all stand, and the other PC where it
    leads one whose map it holds (`second`). With no parts and no drawings said (None, None):
    every drawing there is, the other PC too, which is no PC's and is what a viewer shows
    that was told of no PC (a test's, a tool's)."""
    if parts is None and drawn is None:
        return PAGE
    standing = list(brought(parts or ()))
    for name in named(drawn or ()):                 # the shelf's order: what a drawing needs comes before it
        if all(need in standing for need in SHELF[name].needs):
            standing.append(name)
    return tuple(standing) + ((SECOND_PC,) if second else ())


def how(name):
    """How a drawing that another needs comes to stand, in words for the person who writes
    a PC's files: by a part of the config's `parts`, or by its own name in the build's
    `drawn`."""
    if name in BROUGHT:
        made = ' or '.join(f'"{part}"' for part in BROUGHT[name].parts)
        return f'{name}, which {made} in the config\'s "parts" brings'
    return f'"{name}" in the build\'s "drawn"'
