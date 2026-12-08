"""Where things sit on this PC's USB: every USB hub Windows has, and for each of its ports
what is plugged in, at what speed, and the endpoints it talks through.

    .venv\\Scripts\\python.exe tools\\windows\\usb_tree.py            (only hubs with something of Corsair's on them)
    .venv\\Scripts\\python.exe tools\\windows\\usb_tree.py --all

It asks Windows' own USB hub driver, the way Microsoft's USBView does. Nothing is sent
to the devices themselves and nothing is installed. A device is named by its USB ids;
no serial is printed.
"""
import argparse
import ctypes
from ctypes import wintypes as wt
import struct

HUB_CLASS = (0xF18A0E88, 0xC30C, 0x11D0, (0x88, 0x15, 0x00, 0xA0, 0xC9, 0x06, 0xBE, 0xD8))     # GUID_DEVINTERFACE_USB_HUB
GET_NODE_INFORMATION = 0x220408
GET_NODE_CONNECTION_INFORMATION_EX = 0x220448
SPEEDS = {0: 'low speed (1.5 Mbit/s)', 1: 'full speed (12 Mbit/s)', 2: 'high speed (480 Mbit/s)', 3: 'SuperSpeed'}
KINDS = {0: 'control', 1: 'isochronous', 2: 'bulk', 3: 'interrupt'}
CORSAIR = 0x1B1C


class Guid(ctypes.Structure):
    _fields_ = [('a', wt.DWORD), ('b', wt.WORD), ('c', wt.WORD), ('d', ctypes.c_ubyte * 8)]


def libraries():
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    cfgmgr32 = ctypes.WinDLL('cfgmgr32')
    kernel32.CreateFileW.restype = wt.HANDLE
    kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
    kernel32.DeviceIoControl.restype = wt.BOOL
    kernel32.DeviceIoControl.argtypes = [wt.HANDLE, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD,
                                         ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    cfgmgr32.CM_Get_Device_Interface_List_SizeW.argtypes = [ctypes.POINTER(wt.ULONG), ctypes.POINTER(Guid), wt.LPCWSTR, wt.ULONG]
    cfgmgr32.CM_Get_Device_Interface_ListW.argtypes = [ctypes.POINTER(Guid), wt.LPCWSTR, ctypes.c_void_p, wt.ULONG, wt.ULONG]
    cfgmgr32.CM_Locate_DevNodeW.argtypes = [ctypes.POINTER(wt.DWORD), wt.LPCWSTR, wt.ULONG]
    cfgmgr32.CM_Get_Parent.argtypes = [ctypes.POINTER(wt.DWORD), wt.DWORD, wt.ULONG]
    cfgmgr32.CM_Get_Device_IDW.argtypes = [wt.DWORD, ctypes.c_void_p, wt.ULONG, wt.ULONG]
    return kernel32, cfgmgr32


def hub_paths(cfgmgr32):
    guid = Guid(HUB_CLASS[0], HUB_CLASS[1], HUB_CLASS[2], (ctypes.c_ubyte * 8)(*HUB_CLASS[3]))
    size = wt.ULONG(0)
    if cfgmgr32.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(guid), None, 0):
        return []
    names = ctypes.create_unicode_buffer(size.value)
    if cfgmgr32.CM_Get_Device_Interface_ListW(ctypes.byref(guid), None, names, size, 0):
        return []
    return [name for name in ctypes.wstring_at(names, size.value).split('\0') if name]


def plain(instance):
    """An instance name without what would give a serial away: ids, and the last part cut short."""
    parts = instance.split('\\')
    return '\\'.join(parts[:2]) if len(parts) > 2 else instance


def parent_of(cfgmgr32, instance):
    node, parent = wt.DWORD(), wt.DWORD()
    if cfgmgr32.CM_Locate_DevNodeW(ctypes.byref(node), instance, 0) or cfgmgr32.CM_Get_Parent(ctypes.byref(parent), node, 0):
        return None
    name = ctypes.create_unicode_buffer(400)
    if cfgmgr32.CM_Get_Device_IDW(parent, name, 400, 0):
        return None
    return name.value


def ports(kernel32, path):
    """[(port, None or (vendor, product, speed, is a hub, [(endpoint address, kind, most bytes, interval)]))]"""
    handle = kernel32.CreateFileW(path, 0x40000000, 2, None, 3, 0, None)        # GENERIC_WRITE, FILE_SHARE_WRITE, OPEN_EXISTING
    if handle in (None, wt.HANDLE(-1).value):
        return None
    try:
        got = wt.DWORD()
        node = ctypes.create_string_buffer(76)
        if not kernel32.DeviceIoControl(handle, GET_NODE_INFORMATION, node, 76, node, 76, ctypes.byref(got), None):
            return None
        found = []
        for port in range(1, node.raw[6] + 1):
            size = 35 + 11 * 30
            info = ctypes.create_string_buffer(size)
            struct.pack_into('<I', info, 0, port)
            if not kernel32.DeviceIoControl(handle, GET_NODE_CONNECTION_INFORMATION_EX, info, size, info, size, ctypes.byref(got), None):
                found.append((port, None))
                continue
            raw = info.raw
            vendor, product = struct.unpack_from('<HH', raw, 4 + 8)
            speed, is_hub = raw[23], raw[24]
            pipes, status = struct.unpack_from('<II', raw, 27)
            if status != 1:                             # 1 is "a device is connected"
                found.append((port, None))
                continue
            endpoints = []
            for index in range(min(pipes, 30)):
                at = 35 + 11 * index
                address, attributes, most, interval = raw[at + 2], raw[at + 3], struct.unpack_from('<H', raw, at + 4)[0], raw[at + 6]
                endpoints.append((address, KINDS[attributes & 3], most & 0x7FF, interval))
            found.append((port, (vendor, product, speed, bool(is_hub), endpoints)))
        return found
    finally:
        kernel32.CloseHandle(handle)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--all', action='store_true', help="every hub, not only those with something of Corsair's on them")
    args = parser.parse_args()
    kernel32, cfgmgr32 = libraries()
    for path in sorted(hub_paths(cfgmgr32)):
        instance = path[4:].rsplit('#', 1)[0].replace('#', '\\')
        listed = ports(kernel32, path)
        if listed is None:
            print(f'{plain(instance).upper()}: could not be asked')
            continue
        if not args.all and not any(thing and thing[0] == CORSAIR for _, thing in listed):
            continue
        parent = parent_of(cfgmgr32, instance)
        taken = sum(1 for _, thing in listed if thing)
        print(f'{plain(instance).upper()}: a hub of {len(listed)} ports, {taken} taken; it hangs on {plain(parent).upper() if parent else "?"}')
        for port, thing in listed:
            if not thing:
                print(f'   port {port}: nothing')
                continue
            vendor, product, speed, is_hub, endpoints = thing
            print(f'   port {port}: {vendor:04x}:{product:04x}{" (a hub)" if is_hub else ""}, {SPEEDS.get(speed, speed)}')
            for address, kind, most, interval in endpoints:
                way = 'in' if address & 0x80 else 'out'
                print(f'      endpoint {address & 15} {way}: {kind}, up to {most} bytes a packet, interval {interval}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
