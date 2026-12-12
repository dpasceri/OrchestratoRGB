"""Every device this project knows by name, and whether the app has it yet.

    python3 -m orchestratorgb.devices.known     the list, kind by kind, what is added first, with the counts

AGENTS.md, "One project", "One app". A device nobody here owns is not written into the app
ahead of time: the project either supports a device or says how to add it, without that
being annoying or confusing, and leaves a place to write it in later. This list is that
place. Each device on it is `added` (the
app drives it, by the part named) or `not yet` (the app knows its name and its ids and
sends it nothing). `python3 -m orchestratorgb.pc.found` names every `not yet` device it sees plugged
in, and docs/ADDING.md says how a person's agent writes one into the app. When one has
been written, its row gets the part's name here, and that is the whole change to the list.

Where it was read (READ_FROM, REPOSITORY): OpenLinkHub 0.9.0, the public source at the tag
of that name. Its table of USB product ids (src/devices/devices.go), the maker's id of each
from its rule file (99-openlinkhub.rules), the devices each wireless receiver hands on
(the receivers' own files), the screens its lcd folder opens by their own ids, and its
files for memory and for a board's fan headers. A row's `folder` is the folder of that
source, under src/devices/, that speaks to the device: the place to read how it is spoken
to. The rows with no folder are this project's own devices, which OpenLinkHub 0.9.0 does
not have.

A row (Known):

    name      the device, as a person knows it
    kind      one of KINDS
    usb       'vendor:product', four hex digits each, as /sys writes them. None for a
              device no USB id finds: `where` says how it is reached instead
    folder    the folder of OpenLinkHub's source that speaks to it; None for a device of
              this project's own
    parts     the app's parts for it (parts.py), where it is added; none while it is not yet
    where     for a row with no USB ids, how the device is reached
    note      what else is known of this row

A device that works both on a cable and through a receiver is two rows or three: the
device on its cable, by its own USB ids; the receiver, by the receiver's; and the device
through the receiver, which has no USB ids of its own on the PC, with the receiver's
folder named. /sys shows a receiver and never what is paired to it.

What is not on the list:

    what is on a hub      the fans, coolers and pumps on an iCUE LINK hub and the like have no
                          USB ids. The hub is asked for them when it is taken, and the kinds
                          the app knows are in kinds.py and linkhub.py (docs/ADDING.md has a
                          row for a kind of fan, cooler or pump on a hub)
    1b1c:0a45, 1b1c:0a6a  in OpenLinkHub's rule file and on its page of devices (as a
                          VIRTUOSO SE and an HS80 RGB WIRELESS), and in no table of its
                          program: no folder is known to speak to them
    the XENEON EDGE       has a folder there (xeneonedge), and its line in the table of
                          product ids is commented out in 0.9.0 (1b1c:1d0d)

Where a name is the source's own word and nothing more: the receivers it calls "HEADSET
DONGLE" are named here by the headset its page of devices lists beside the same id, and
1b1c:0a6b has no headset there; the two screens 1b1c:0c39 and 1b1c:0c33 have no name in
the source, which looks for them beside a cooler on a COMMANDER Core.

Stdlib only. Nothing here reads a file, a device or which PC this is.
"""
from collections import namedtuple
import sys

READ_FROM = 'OpenLinkHub 0.9.0'
REPOSITORY = 'https://github.com/jurkovic-nikola/OpenLinkHub'
FOLDERS = 'src/devices/'                # where each row's folder is, in that source
ADDED, NOT_YET = 'added', 'not yet'
# The kinds, in the order the list is printed.
KINDS = ('fan hub', 'cooler', 'cooler screen', 'lighting hub', 'light tower', 'power supply', 'memory', 'board', 'keyboard',
         'mouse', 'mousepad', 'headset', 'headset stand', 'game controller', 'touch screen', 'wireless receiver')
MEMORY_BUS = "on the board's memory bus"
BOARD_FILES = "through the kernel's own files for the board's fan chip"


class Known(namedtuple('Known', 'name kind usb folder parts where note', defaults=((), None, None))):
    __slots__ = ()

    @property
    def added(self):
        return bool(self.parts)

    @property
    def state(self):
        return ADDED if self.parts else NOT_YET

    @property
    def ids(self):
        """(vendor, product) as /sys writes them, or None for a row no USB id finds."""
        return tuple(self.usb.split(':')) if self.usb else None


def _through(receiver):
    """`where` for a device behind a wireless receiver: the receiver's folder is named."""
    return f'through its wireless receiver ({receiver})'


K = Known
ROWS = (
    # fan hub
    K('iCUE LINK System Hub', 'fan hub', '1b1c:0c3f', 'lsh', ('icue-link-hub', 'twelve-fans')),
    K('iCUE COMMANDER Core', 'fan hub', '1b1c:0c32', 'cc'),
    K('iCUE COMMANDER Core', 'fan hub', '1b1c:0c1c', 'cc'),
    K('iCUE COMMANDER CORE XT', 'fan hub', '1b1c:0c2a', 'ccxt'),
    K('iCUE COMMANDER DUO', 'fan hub', '1b1c:0c56', 'cduo'),
    K('Commander PRO', 'fan hub', '1b1c:0c10', 'cpro'),
    K('Commander PRO of the Obsidian 1000D case', 'fan hub', '1b1c:1d00', 'cpro'),
    # cooler
    K('H150i PLATINUM', 'cooler', '1b1c:0c12', 'platinum'),
    K('H115i PLATINUM', 'cooler', '1b1c:0c13', 'platinum'),
    K('H100i PLATINUM', 'cooler', '1b1c:0c15', 'platinum'),
    K('H80i HYDRO', 'cooler', '1b1c:0c08', 'hydro'),
    K('H100i HYDRO', 'cooler', '1b1c:0c09', 'hydro'),
    K('H115i HYDRO', 'cooler', '1b1c:0c0a', 'hydro'),
    K('iCUE H100i ELITE RGB', 'cooler', '1b1c:0c35', 'elite'),
    K('iCUE H115i ELITE RGB', 'cooler', '1b1c:0c36', 'elite'),
    K('iCUE H150i ELITE RGB', 'cooler', '1b1c:0c37', 'elite'),
    K('iCUE H100i ELITE RGB White', 'cooler', '1b1c:0c40', 'elite'),
    K('iCUE H150i ELITE RGB White', 'cooler', '1b1c:0c41', 'elite'),
    K('iCUE H100i RGB PRO XT', 'cooler', '1b1c:0c20', 'elite'),
    K('iCUE H100i RGB PRO XT', 'cooler', '1b1c:0c2d', 'elite'),
    K('iCUE H115i RGB PRO XT', 'cooler', '1b1c:0c21', 'elite'),
    K('iCUE H150i RGB PRO XT', 'cooler', '1b1c:0c22', 'elite'),
    K('CORSAIR ONE', 'cooler', '1b1c:0c14', 'cone'),
    K('H115i RGB PLATINUM', 'cooler', '1b1c:0c17', 'elite'),
    K('H100i RGB PLATINUM', 'cooler', '1b1c:0c18', 'elite'),
    K('H100i RGB PLATINUM SE', 'cooler', '1b1c:0c19', 'elite'),
    # cooler screen
    K('XC7 ELITE LCD CPU water block', 'cooler screen', '1b1c:0c42', 'xc7'),
    K('NAUTILUS LCD CAP', 'cooler screen', '1b1c:0c57', 'nautilusLcd'),
    K('NAUTILUS LCD CAP', 'cooler screen', '1b1c:0c55', 'nautilusLcd'),
    K('iCUE LINK AIO LCD', 'cooler screen', '1b1c:0c4e', 'lcd'),
    K('iCUE LINK XD5 LCD', 'cooler screen', '1b1c:0c43', 'lcd'),
    K('LCD pump cap of a cooler on a COMMANDER Core', 'cooler screen', '1b1c:0c39', 'lcd'),
    K('LCD pump cap of a cooler on a COMMANDER Core', 'cooler screen', '1b1c:0c33', 'lcd'),
    # lighting hub
    K('Lighting Node CORE', 'lighting hub', '1b1c:0c1a', 'lncore'),
    K('Lighting Node PRO', 'lighting hub', '1b1c:0c0b', 'lnpro'),
    # light tower
    K('LT100 Smart Lighting Tower', 'light tower', '1b1c:0c23', 'lt100', ('lt100-starter-kit',)),
    # power supply
    K('HX1000i', 'power supply', '1b1c:1c1e', 'psuhid'),
    K('HX1200i', 'power supply', '1b1c:1c23', 'psuhid'),
    K('HX1500i', 'power supply', '1b1c:1c1f', 'psuhid',
      note="the app reads a power supply only through an iCUE LINK hub it holds (the part `icue-link-psu`), never over the supply's own USB ids"),
    K('HX750i', 'power supply', '1b1c:1c05', 'psuhid'),
    K('HX850i', 'power supply', '1b1c:1c06', 'psuhid'),
    K('HX1000i', 'power supply', '1b1c:1c07', 'psuhid'),
    K('HX1200i', 'power supply', '1b1c:1c08', 'psuhid'),
    K('RM1000i', 'power supply', '1b1c:1c0d', 'psuhid'),
    K('RM850i', 'power supply', '1b1c:1c0c', 'psuhid'),
    K('HX1200i', 'power supply', '1b1c:1c27', 'psuhid'),
    K('CORSAIR LINK USB dongle (AXi power supplies)', 'power supply', '1b1c:1c00', 'psudongle'),
    # memory
    K('G.Skill Trident Z RGB (DDR4)', 'memory', None, None, ('trident-z-rgb-ddr4',), where=MEMORY_BUS,
      note="only where this PC's config's `ram` names them: the sticks are written at fixed places on the bus (ram.py)"),
    K('VENGEANCE RGB PRO (DDR4)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('VENGEANCE RGB PRO SL (DDR4)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('VENGEANCE RGB RT (DDR4)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('VENGEANCE RGB RS (DDR4)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('DOMINATOR PLATINUM RGB (DDR4)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('VENGEANCE LPX (DDR4)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('DOMINATOR PLATINUM (DDR4)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('VENGEANCE (DDR5)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('VENGEANCE RGB (DDR5)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('DOMINATOR PLATINUM RGB (DDR5)', 'memory', None, 'memory', where=MEMORY_BUS),
    K('DOMINATOR TITANIUM RGB (DDR5)', 'memory', None, 'memory', where=MEMORY_BUS),
    # board
    K("IT8297, a board's light chip", 'board', '048d:8297', None, ('it8297-strip', 'it8297-fans', 'x570-aorus-xtreme'),
      note="a strip on its first D_LED header by the person's word (`it8297-strip`); fans chained on its second D_LED plug "
           "by the person's word, with the config's `chain` (`it8297-fans`); the board's own light sections on the "
           'X570 AORUS XTREME alone (`x570-aorus-xtreme`)'),
    K("A board's own fan headers", 'board', None, 'motherboard', where=BOARD_FILES),
    # keyboard
    K('GALLEON 100 SD', 'keyboard', '1b1c:2b0c', None, ('galleon-100-sd',)),
    K('GALLEON 100 SD: its built-in Stream Deck', 'keyboard', '1b1c:2b18', None, ('galleon-100-sd-deck',)),
    K('K65 PRO MINI', 'keyboard', '1b1c:1bd7', 'k65pm'),
    K('K65 RGB MINI', 'keyboard', '1b1c:1bcf', 'k65rm'),
    K('K65 RGB MINI', 'keyboard', '1b1c:1baf', 'k65rm'),
    K('K70 PRO MINI', 'keyboard', '1b1c:1bb6', 'k70pmWU'),
    K('K70 CORE RGB', 'keyboard', '1b1c:1bfd', 'k70core'),
    K('K70 CORE RGB', 'keyboard', '1b1c:1bff', 'k70core'),
    K('K70 CORE TKL', 'keyboard', '1b1c:2b01', 'k70coretkl'),
    K('K70 CORE TKL WIRELESS', 'keyboard', '1b1c:2b02', 'k70coretklWU'),
    K('K70 PRO TKL', 'keyboard', '1b1c:2b14', 'k70protkl'),
    K('K70 RGB TKL CHAMPION SERIES', 'keyboard', '1b1c:1bb9', 'k70rgbtklcs'),
    K('K70 RGB TKL', 'keyboard', '1b1c:1b73', 'k70rgbtklcs'),
    K('K55 RGB', 'keyboard', '1b1c:1b3d', 'k55'),
    K('K55 CORE RGB', 'keyboard', '1b1c:1bfe', 'k55core'),
    K('K55 CORE TKL RGB', 'keyboard', '1b1c:2b20', 'k55coretkl'),
    K('K55 PRO RGB', 'keyboard', '1b1c:1ba4', 'k55pro'),
    K('K55 RGB PRO XT', 'keyboard', '1b1c:1ba1', 'k55proXT'),
    K('K57 RGB WIRELESS', 'keyboard', '1b1c:1b6e', 'k57rgbWU'),
    K('K60 RGB PRO', 'keyboard', '1b1c:1ba0', 'k60rgbpro'),
    K('K60 RGB PRO LP', 'keyboard', '1b1c:1bad', 'k60rgbprolp'),
    K('K70 MAX', 'keyboard', '1b1c:1bc0', 'k70max'),
    K('K70 PRO', 'keyboard', '1b1c:1bc4', 'k70pro'),
    K('K70 PRO', 'keyboard', '1b1c:1bc6', 'k70pro'),
    K('K70 PRO', 'keyboard', '1b1c:1bb3', 'k70pro'),
    K('K70 PRO', 'keyboard', '1b1c:1bd4', 'k70pro'),
    K('K70 LUX', 'keyboard', '1b1c:1b36', 'k70lux'),
    K('K70 LUX RGB', 'keyboard', '1b1c:1b33', 'k70luxrgb'),
    K('K70 RGB RAPIDFIRE', 'keyboard', '1b1c:1b38', 'k70rgbRF'),
    K('K70 RGB MK2', 'keyboard', '1b1c:1b49', 'k70mk2'),
    K('K70 RGB MK2', 'keyboard', '1b1c:1b55', 'k70mk2'),
    K('K70 RGB MK2', 'keyboard', '1b1c:1b6b', 'k70mk2'),
    K('K65 RGB', 'keyboard', '1b1c:1b17', 'k65rgb'),
    K('K65 RGB RAPIDFIRE', 'keyboard', '1b1c:1b39', 'k65rgbRF'),
    K('STRAFE RGB MK2', 'keyboard', '1b1c:1b48', 'strafergbmk2'),
    K('K65 PLUS WIRELESS', 'keyboard', '1b1c:2b10', 'k65plusWU'),
    K('K65 PLUS WIRELESS', 'keyboard', '1b1c:2b11', 'k65plusWU'),
    K('K65 PLUS WIRELESS', 'keyboard', '1b1c:2b23', 'k65plusWU'),
    K('K95', 'keyboard', '1b1c:1b11', 'k95'),
    K('K95 PLATINUM', 'keyboard', '1b1c:1b2d', 'k95platinum'),
    K('K95 PLATINUM XT', 'keyboard', '1b1c:1b89', 'k95platinumXT'),
    K('K68 RGB', 'keyboard', '1b1c:1b4f', 'k68rgb'),
    K('K100 AIR', 'keyboard', '1b1c:1bab', 'k100airWU'),
    K('K100', 'keyboard', '1b1c:1b7c', 'k100'),
    K('K100', 'keyboard', '1b1c:1bc5', 'k100'),
    K('K100', 'keyboard', '1b1c:1b7d', 'k100'),
    K('MAKR 75', 'keyboard', '1b1c:2b04', 'makr75WU'),
    K('VANGUARD 96 PRO', 'keyboard', '1b1c:2b0e', 'vanguard96pro'),
    K('VANGUARD 96', 'keyboard', '1b1c:2b0d', 'vanguard96'),
    K('VANGUARD 96 WIRELESS', 'keyboard', '1b1c:2b0f', 'vanguard96WU'),
    K('VANGUARD 99 AIR', 'keyboard', '1b1c:2b21', 'vanguard99airWU'),
    K('CLIPPER MINI PRO 60', 'keyboard', '1b1c:2b31', 'clipperpromini60'),
    K('K100 AIR', 'keyboard', None, 'k100airW', where=_through('slipstream')),
    K('K70 CORE TKL WIRELESS', 'keyboard', None, 'k70coretklW', where=_through('slipstream')),
    K('K70 PRO MINI', 'keyboard', None, 'k70pmW', where=_through('slipstream')),
    K('MAKR 75', 'keyboard', None, 'makr75W', where=_through('slipstream')),
    K('K57 RGB WIRELESS', 'keyboard', None, 'k57rgbW', where=_through('slipstream')),
    K('VANGUARD 99 AIR', 'keyboard', None, 'vanguard99airW', where=_through('slipstreamV2')),
    K('VANGUARD 96 WIRELESS', 'keyboard', None, 'vanguard96W', where=_through('slipstreamV2')),
    K('K65 PLUS WIRELESS', 'keyboard', None, 'k65plusW', where=_through('k65plusWdongle')),
    # mouse
    K('KATAR PRO', 'mouse', '1b1c:1b93', 'katarpro'),
    K('KATAR PRO XT', 'mouse', '1b1c:1bac', 'katarproxt'),
    K('IRONCLAW RGB', 'mouse', '1b1c:1b5d', 'ironclaw'),
    K('DARK CORE RGB SE', 'mouse', '1b1c:1b4b', 'darkcorergbseWU'),
    K('IRONCLAW RGB WIRELESS', 'mouse', '1b1c:1b4c', 'ironclawWU'),
    K('IRONCLAW WIRELESS SE', 'mouse', '1b1c:2b32', 'ironclawSEWU'),
    K('NIGHTSABRE WIRELESS', 'mouse', '1b1c:1bb8', 'nightsabreWU'),
    K('SCIMITAR RGB ELITE', 'mouse', '1b1c:1be3', 'scimitar'),
    K('SCIMITAR PRO RGB', 'mouse', '1b1c:1b3e', 'scimitarprorgb'),
    K('SCIMITAR RGB', 'mouse', '1b1c:1b1e', 'scimitarrgb'),
    K('SCIMITAR RGB ELITE', 'mouse', '1b1c:1b8b', 'scimitarrgbelite'),
    K('SCIMITAR RGB ELITE WIRELESS', 'mouse', '1b1c:1bdb', 'scimitarWU'),
    K('SCIMITAR ELITE WIRELESS SE', 'mouse', '1b1c:2b22', 'scimitarSEWU'),
    K('M55', 'mouse', '1b1c:2b03', 'm55'),
    K('M55 RGB PRO', 'mouse', '1b1c:1b70', 'm55rgbpro'),
    K('DARK CORE RGB PRO SE', 'mouse', '1b1c:1b7e', 'darkcorergbproseWU'),
    K('DARK CORE RGB PRO', 'mouse', '1b1c:1b80', 'darkcorergbproWU'),
    K('M75', 'mouse', '1b1c:1bf0', 'm75'),
    K('M75 WIRELESS', 'mouse', '1b1c:1bf1', 'm75WU'),
    K('M75 WIRELESS', 'mouse', '1b1c:2b08', 'm75WU'),
    K('M75 AIR WIRELESS', 'mouse', '1b1c:1bf2', 'm75AirWU'),
    K('M65 RGB ULTRA', 'mouse', '1b1c:1b9e', 'm65rgbultra'),
    K('M65 RGB ULTRA WIRELESS', 'mouse', '1b1c:1bb5', 'm65rgbultraWU'),
    K('M65 RGB ULTRA WIRELESS', 'mouse', '1b1c:1bd6', 'm65rgbultraWU'),
    K('M65 RGB ELITE', 'mouse', '1b1c:1b5a', 'm65rgbelite'),
    K('M65 PRO RGB', 'mouse', '1b1c:1b2e', 'm65prorgb'),
    K('HARPOON RGB PRO', 'mouse', '1b1c:1b75', 'harpoonrgbpro'),
    K('HARPOON RGB WIRELESS', 'mouse', '1b1c:1b5e', 'harpoonWU'),
    K('NIGHTSWORD RGB', 'mouse', '1b1c:1b5c', 'nightswordrgb', ('nightsword-rgb',),
      note='while the app lights it, its DPI and sniper buttons do nothing: the one way known to light it from the PC '
           'leaves them to a program, and the app reads no button (docs/HARDWARE.md, "The mouse, lit by the app itself")'),
    K('GLAIVE RGB PRO', 'mouse', '1b1c:1b74', 'glaivergbpro'),
    K('GLAIVE RGB', 'mouse', '1b1c:1b34', 'glaivergb'),
    K('SABRE RGB PRO WIRELESS', 'mouse', '1b1c:1b98', 'sabrergbproWU'),
    K('SABRE RGB PRO', 'mouse', '1b1c:1b79', 'sabrergbpro'),
    K('SABRE PRO CS', 'mouse', '1b1c:1b7a', 'sabreprocs'),
    K('SABRE V2 PRO', 'mouse', '1b1c:2b28', 'sabrev2proWU'),
    K('SABRE V2 PRO MG', 'mouse', '1b1c:2b29', 'sabrev2proWU'),
    K('DARKSTAR RGB WIRELESS', 'mouse', '1b1c:1bb2', 'darkstarWU'),
    K('M55 WIRELESS', 'mouse', None, 'm55W', where=_through('slipstream')),
    K('SCIMITAR RGB ELITE WIRELESS', 'mouse', None, 'scimitarW', where=_through('slipstream')),
    K('SCIMITAR ELITE WIRELESS SE', 'mouse', None, 'scimitarSEW', where=_through('slipstream')),
    K('NIGHTSABRE WIRELESS', 'mouse', None, 'nightsabreW', where=_through('slipstream')),
    K('IRONCLAW RGB WIRELESS', 'mouse', None, 'ironclawW', where=_through('slipstream')),
    K('IRONCLAW WIRELESS SE', 'mouse', None, 'ironclawSEW', where=_through('slipstream')),
    K('DARK CORE RGB PRO SE', 'mouse', None, 'darkcorergbproseW', where=_through('slipstream')),
    K('DARK CORE RGB PRO', 'mouse', None, 'darkcorergbproW', where=_through('slipstream')),
    K('M75 WIRELESS', 'mouse', None, 'm75W', where=_through('slipstream')),
    K('M75 AIR WIRELESS', 'mouse', None, 'm75AirW', where=_through('slipstream')),
    K('HARPOON RGB WIRELESS', 'mouse', None, 'harpoonW', where=_through('slipstream')),
    K('DARKSTAR RGB WIRELESS', 'mouse', None, 'darkstarW', where=_through('slipstream')),
    K('M65 RGB ULTRA WIRELESS', 'mouse', None, 'm65rgbultraW', where=_through('slipstream')),
    K('SABRE RGB PRO WIRELESS', 'mouse', None, 'sabrergbproW', where=_through('slipstream')),
    K('SABRE V2 PRO', 'mouse', None, 'sabrev2proW', where=_through('sabrev2prodongle')),
    K('SABRE V2 PRO MG', 'mouse', None, 'sabrev2proW', where=_through('sabrev2prodongle')),
    K('DARK CORE RGB SE', 'mouse', None, 'darkcorergbseW', where=_through('darkcorergbsesongle')),
    # mousepad
    K('MM700 RGB', 'mousepad', '1b1c:1b9b', 'mm700',
      note="the app's orchestratorgb/devices/mm700.py goes by the ids of the Extended 3XL alone, 1b1c:1bc9; the one folder speaks to both pads"),
    K('MM700 RGB Extended 3XL', 'mousepad', '1b1c:1bc9', 'mm700', ('mm700-rgb',)),
    K('MM800 RGB POLARIS', 'mousepad', '1b1c:1b3b', 'mm800'),
    # headset
    K('VIRTUOSO RGB WIRELESS XT', 'headset', '1b1c:0a62', 'virtuosorgbXTWU'),
    K('VIRTUOSO', 'headset', '1b1c:0a43', 'virtuosoWU'),
    K('VIRTUOSO', 'headset', '1b1c:0a41', 'virtuosoWU'),
    K('HS80 RGB USB', 'headset', '1b1c:0a88', 'hs80rgb'),
    K('HS80 RGB WIRELESS', 'headset', '1b1c:0a69', 'hs80rgbWU'),
    K('VIRTUOSO SE', 'headset', '1b1c:0a3d', 'virtuosoSEWU'),
    K('VIRTUOSO SE', 'headset', '1b1c:0a3f', 'virtuosoSEWU'),
    K('VIRTUOSO MAX WIRELESS', 'headset', None, 'virtuosomaxW', where=_through('virtuosomaxdongle')),
    K('HS80 MAX WIRELESS', 'headset', None, 'hs80maxW', where=_through('hs80maxdongle')),
    K('VIRTUOSO RGB WIRELESS XT', 'headset', None, 'virtuosorgbXTW', where=_through('headsetdongle')),
    K('VIRTUOSO SE', 'headset', None, 'virtuosoSEW', where=_through('headsetdongle')),
    K('HS80 RGB WIRELESS', 'headset', None, 'hs80rgbW', where=_through('headsetdongle')),
    K('VIRTUOSO', 'headset', None, 'virtuosoW', where=_through('headsetdongle')),
    K('VOID ELITE WIRELESS', 'headset', None, 'voideliteW', where=_through('voidelitedongle')),
    K('VOID WIRELESS V2', 'headset', None, 'voidV2W', where=_through('voidV2dongle')),
    # headset stand
    K('ST100 RGB', 'headset stand', '1b1c:0a34', 'st100', ('st100-rgb',)),
    # game controller
    K('SCUF ENVISION PRO', 'game controller', '2e95:434d', 'scufenvisionproWU'),
    K('SCUF ENVISION PRO V2', 'game controller', '1b1c:3a05', 'scufenvisionproV2WU'),
    K('SCUF ENVISION PRO', 'game controller', None, 'scufenvisionproW', where=_through('scufdongle')),
    K('SCUF ENVISION PRO V2', 'game controller', None, 'scufenvisionproV2W', where=_through('scufdongleV2')),
    # touch screen
    K('iCUE NEXUS', 'touch screen', '1b1c:1b8e', 'nexus'),
    # wireless receiver
    K('KATAR PRO WIRELESS receiver', 'wireless receiver', '1b1c:1b94', 'katarproW',
      note='its folder speaks to the mouse through this receiver: the mouse has no row of its own'),
    K('SLIPSTREAM WIRELESS receiver', 'wireless receiver', '1b1c:1bdc', 'slipstream'),
    K('DARK CORE RGB PRO SE receiver', 'wireless receiver', '1b1c:1b7f', 'slipstream'),
    K('SLIPSTREAM WIRELESS receiver', 'wireless receiver', '1b1c:1ba6', 'slipstream'),
    K('SLIPSTREAM WIRELESS receiver', 'wireless receiver', '1b1c:2b00', 'slipstream'),
    K('SLIPSTREAM WIRELESS V2 receiver', 'wireless receiver', '1b1c:2b1b', 'slipstreamV2'),
    K('HARPOON RGB WIRELESS receiver', 'wireless receiver', '1b1c:1b65', 'slipstream'),
    K('SABRE V2 PRO receiver', 'wireless receiver', '1b1c:2b2a', 'sabrev2prodongle'),
    K('SABRE V2 PRO MG receiver', 'wireless receiver', '1b1c:2b34', 'sabrev2prodongle'),
    K('DARK CORE RGB PRO receiver', 'wireless receiver', '1b1c:1b81', 'slipstream'),
    K('VIRTUOSO MAX WIRELESS receiver', 'wireless receiver', '1b1c:2a02', 'virtuosomaxdongle'),
    K('VIRTUOSO MAX WIRELESS for Xbox receiver', 'wireless receiver', '1b1c:2a03', 'virtuosomaxdongle'),
    K('HS80 MAX WIRELESS receiver', 'wireless receiver', '1b1c:0a97', 'hs80maxdongle'),
    K('HS80 MAX WIRELESS receiver', 'wireless receiver', '1b1c:2a0f', 'hs80maxdongle'),
    K('HS80 MAX WIRELESS for Xbox receiver', 'wireless receiver', '1b1c:2a0c', 'hs80maxdongle'),
    K('DARK CORE RGB SE receiver', 'wireless receiver', '1b1c:1b51', 'darkcorergbsesongle'),
    K('VIRTUOSO RGB WIRELESS XT receiver', 'wireless receiver', '1b1c:0a64', 'headsetdongle'),
    K('Headset receiver', 'wireless receiver', '1b1c:0a6b', 'headsetdongle'),
    K('VIRTUOSO receiver', 'wireless receiver', '1b1c:0a44', 'headsetdongle'),
    K('VIRTUOSO receiver', 'wireless receiver', '1b1c:0a42', 'headsetdongle'),
    K('HS80 RGB WIRELESS receiver', 'wireless receiver', '1b1c:0a73', 'headsetdongle'),
    K('VOID ELITE WIRELESS receiver', 'wireless receiver', '1b1c:0a51', 'voidelitedongle'),
    K('VIRTUOSO SE receiver', 'wireless receiver', '1b1c:0a3e', 'headsetdongle'),
    K('VIRTUOSO SE receiver', 'wireless receiver', '1b1c:0a40', 'headsetdongle'),
    K('K65 PLUS WIRELESS receiver', 'wireless receiver', '1b1c:2b07', 'k65plusWdongle'),
    K('VOID WIRELESS V2 receiver', 'wireless receiver', '1b1c:2a08', 'voidV2dongle'),
    K('SCUF ENVISION PRO receiver', 'wireless receiver', '2e95:434e', 'scufdongle'),
    K('SCUF ENVISION PRO V2 receiver', 'wireless receiver', '1b1c:3a08', 'scufdongleV2'),
)
del K


def by_ids():
    """{(vendor, product): its row} of every row a USB id finds."""
    return {row.ids: row for row in ROWS if row.usb}


def lines():
    """The list for a person: the counts, then kind by kind, in each what is added first."""
    added = sum(row.added for row in ROWS)
    yield f'{len(ROWS)} devices are known to this project by name: {added} added, which the app drives, and {len(ROWS) - added} not yet.'
    yield (f'All but the app\'s own were read from {READ_FROM} ({REPOSITORY}). The last word of a line that says "not yet" is '
           f'the folder of that source, under {FOLDERS}, that speaks to the device.')
    yield 'docs/ADDING.md says how a device that is not yet added is written into the app.'
    wide = max(len(row.name) for row in ROWS)
    reach = max(len(row.where or 'USB ' + row.usb) for row in ROWS)
    for kind in KINDS:
        of = sorted((row for row in ROWS if row.kind == kind), key=lambda row: not row.added)      # as listed, the added first
        if not of:
            continue
        yield ''
        yield f'{kind}: {len(of)}, {sum(row.added for row in of)} added'
        for row in of:
            last = "the app's part: " + ', '.join(row.parts) if row.added else row.folder
            yield f'  {row.state:<7}  {row.name:<{wide}}  {"USB " + row.usb if row.usb else row.where:<{reach}}  {last}'
            if row.note:
                yield f'           {row.note}'


def main(argv=None, say=print):
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        say(__doc__.strip())
        return 2
    for line in lines():
        say(line)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
