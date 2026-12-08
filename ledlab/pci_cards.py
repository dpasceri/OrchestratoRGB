"""Which graphics cards the PC sees, for the case viewer.

Only each display device's PCI vendor and device ids and its card maker's
(subsystem) ids leave this module: no addresses, paths or names. Read-only
sysfs; no device is opened."""
import os
import re
from pathlib import Path

from .sysfs import names as listing, read_text

PCI_ROOT = Path('/sys/bus/pci/devices')
IDS = ('vendor', 'device', 'subsystem_vendor', 'subsystem_device')
HEX = re.compile(r'0x([0-9a-f]{4})')


def read_gpus(root=PCI_ROOT):
    """Every display-class PCI function's ids, in id order rather than bus
    order, so the reading does not change when the bus is renumbered."""
    cards = []
    try:
        entries = listing(root)
    except OSError:
        return {'cards': cards}
    base = os.fspath(Path(root))
    for entry in entries:
        try:
            if not read_text(f'{base}/{entry}/class').strip().startswith('0x03'):
                continue
            ids = [HEX.fullmatch(read_text(f'{base}/{entry}/{name}').strip()) for name in IDS]
        except OSError:
            continue
        if all(ids):
            cards.append(dict(zip(IDS, (match[1] for match in ids))))
    return {'cards': sorted(cards, key=lambda card: tuple(card.values()))}
