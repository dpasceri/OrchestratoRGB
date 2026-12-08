"""Which physical USB socket each device is plugged into, for the case viewer.

The kernel names a root port's physical connector with its firmware location
code (`location`, from ACPI _PLD, shared by a socket's USB 2 and USB 3 halves),
so it survives PCI re-enumeration. Only ids and those codes leave this module:
no names, serials or paths. Read-only sysfs; no device is opened."""
import os
import re
from pathlib import Path

from .sysfs import names as listing, read_text

USB_ROOT = Path('/sys/bus/usb/devices')
DEVICE = re.compile(r'(\d{1,3})-(\d{1,2}(?:\.\d{1,2}){0,6})')
ID = re.compile(r'[0-9a-f]{4}')
LOCATION = re.compile(r'0x[0-9a-f]{1,8}')


def read_usb(root=USB_ROOT):
    """Every device's vendor and product ids, its root port's location code and
    the hub ports below that root port."""
    devices = []
    try:
        names = listing(root)
    except OSError:
        return {'devices': devices}
    base = os.fspath(Path(root))
    for name in names:
        match = DEVICE.fullmatch(name)
        if not match:
            continue
        bus, chain = match.group(1), match.group(2).split('.')
        try:
            vendor = read_text(f'{base}/{name}/idVendor').strip()
            product = read_text(f'{base}/{name}/idProduct').strip()
        except OSError:
            continue
        try:
            location = read_text(f'{base}/{bus}-0:1.0/usb{bus}-port{chain[0]}/location').strip()
        except OSError:
            location = None
        if not (ID.fullmatch(vendor) and ID.fullmatch(product)):
            continue
        devices.append({'vendor': vendor, 'product': product,
                        'location': location if location and LOCATION.fullmatch(location) else None,
                        'hubs': [int(port) for port in chain[1:]]})
    return {'devices': devices}
