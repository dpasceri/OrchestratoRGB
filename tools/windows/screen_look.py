"""What the cooler's screen says of itself to Windows, and whether a program can open it.

    .venv\\Scripts\\python.exe tools\\windows\\screen_look.py              (1b1c:0c4e, the iCUE LINK AIO LCD Screen Module)
    .venv\\Scripts\\python.exe tools\\windows\\screen_look.py --id 1b1c:0c3f

It opens and closes, and that is all: nothing is written to the device and no report is
asked of it. What it prints comes from Windows' own HID driver, which read the device's
description when it was plugged in. It tries three ways of opening, each closed at once:
as a question only (no right to read or write), as a program that would talk to it beside
others, and alone. The last one failing with "in use" means some other program holds it
open now. No serial is printed.
"""
import argparse
import ctypes
from ctypes import wintypes as wt
import struct

READ, WRITE = 0x80000000, 0x40000000
SHARE_BOTH, OPEN_EXISTING = 3, 3
BAD = wt.HANDLE(-1).value
ERRORS = {2: 'not found', 5: 'access denied', 32: 'in use: another program holds it open', 87: 'a wrong parameter'}
OK = 0x00110000                                                     # HIDP_STATUS_SUCCESS


class Guid(ctypes.Structure):
    _fields_ = [('a', wt.DWORD), ('b', wt.WORD), ('c', wt.WORD), ('d', ctypes.c_ubyte * 8)]


class Attributes(ctypes.Structure):
    _fields_ = [('size', wt.ULONG), ('vendor', wt.USHORT), ('product', wt.USHORT), ('version', wt.USHORT)]


def libraries():
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    hid, cfgmgr32 = ctypes.WinDLL('hid'), ctypes.WinDLL('cfgmgr32')
    kernel32.CreateFileW.restype = wt.HANDLE
    kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    hid.HidD_GetAttributes.argtypes = [wt.HANDLE, ctypes.POINTER(Attributes)]
    hid.HidD_GetPreparsedData.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
    hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
    hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    for name in ('HidP_GetValueCaps', 'HidP_GetButtonCaps'):
        getattr(hid, name).argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(wt.USHORT), ctypes.c_void_p]
    cfgmgr32.CM_Get_Device_Interface_List_SizeW.argtypes = [ctypes.POINTER(wt.ULONG), ctypes.POINTER(Guid), wt.LPCWSTR, wt.ULONG]
    cfgmgr32.CM_Get_Device_Interface_ListW.argtypes = [ctypes.POINTER(Guid), wt.LPCWSTR, ctypes.c_void_p, wt.ULONG, wt.ULONG]
    return kernel32, hid, cfgmgr32


def paths(hid, cfgmgr32):
    guid, size = Guid(), wt.ULONG(0)
    hid.HidD_GetHidGuid(ctypes.byref(guid))
    if cfgmgr32.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(guid), None, 0):
        return []
    names = ctypes.create_unicode_buffer(size.value)
    if cfgmgr32.CM_Get_Device_Interface_ListW(ctypes.byref(guid), None, names, size, 0):
        return []
    return [name for name in ctypes.wstring_at(names, size.value).split('\0') if name]


def opened(kernel32, path, access, share):
    """(the handle or None, what Windows said)"""
    handle = kernel32.CreateFileW(path, access, share, None, OPEN_EXISTING, 0, None)
    if handle in (None, BAD):
        error = ctypes.get_last_error()
        return None, ERRORS.get(error, f'error {error}')
    return handle, 'opened'


def reports(hid, parsed, kind, values, buttons):
    """What the description says is in the reports of one kind (0 input, 1 output, 2 feature): [(report, words)]."""
    lines = []
    for name, count in (('HidP_GetValueCaps', values), ('HidP_GetButtonCaps', buttons)):
        if not count:
            continue
        got, raw = wt.USHORT(count), ctypes.create_string_buffer(72 * count)
        if getattr(hid, name)(kind, raw, ctypes.byref(got), parsed) != OK:
            continue
        for index in range(got.value):
            at = 72 * index
            page, report, ranged = struct.unpack_from('<H', raw, at)[0], raw.raw[at + 2], raw.raw[at + 12]
            low, high = struct.unpack_from('<HH', raw, at + 56)
            usages = f'usages 0x{low:04X} to 0x{high:04X}' if ranged else f'usage 0x{low:04X}'
            if name == 'HidP_GetValueCaps':
                bits, fields = struct.unpack_from('<HH', raw, at + 18)
                lines.append((report, f'{fields} values of {bits} bits ({fields * bits // 8} bytes), '
                                      f'usage page 0x{page:04X}, {usages}'))
            else:                                                   # what HID calls buttons: bits, or an array of fields
                fields = struct.unpack_from('<H', raw, at + 16)[0]
                lines.append((report, f'{fields} fields, declared as buttons or an array (Windows does not say how '
                                      f'wide; see the bytes at the most), usage page 0x{page:04X}, {usages}'))
    return sorted(lines)


def grouped(lines):
    """Reports that read the same, said once: [(first report, last report, words)]."""
    groups = []
    for report, words in lines:
        if groups and groups[-1][2] == words and groups[-1][1] == report - 1:
            groups[-1][1] = report
        else:
            groups.append([report, report, words])
    return groups


def said(kernel32, hid, path):
    """What Windows' HID driver holds of this device: its ids, its usage, the sizes of its reports."""
    handle, answer = opened(kernel32, path, 0, SHARE_BOTH)
    if handle is None:
        return None, answer
    try:
        attributes, parsed, caps = Attributes(), ctypes.c_void_p(), ctypes.create_string_buffer(64)
        attributes.size = ctypes.sizeof(attributes)
        hid.HidD_GetAttributes(handle, ctypes.byref(attributes))
        if not hid.HidD_GetPreparsedData(handle, ctypes.byref(parsed)):
            return None, 'Windows gave no description of it'
        try:
            hid.HidP_GetCaps(parsed, caps)
            usage, page, into, out, feature = struct.unpack_from('<5H', caps.raw, 0)
            counts = struct.unpack_from('<10H', caps.raw, 44)
            kinds = {'input': reports(hid, parsed, 0, counts[2], counts[1]),
                     'output': reports(hid, parsed, 1, counts[5], counts[4]),
                     'feature': reports(hid, parsed, 2, counts[8], counts[7])}
        finally:
            hid.HidD_FreePreparsedData(parsed)
        return {'vendor': attributes.vendor, 'product': attributes.product, 'version': attributes.version,
                'usage page': page, 'usage': usage, 'input bytes': into, 'output bytes': out,
                'feature bytes': feature, 'collections': counts[0], 'reports': kinds}, 'opened'
    finally:
        kernel32.CloseHandle(handle)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--id', default='1b1c:0c4e', help='the USB ids of the device, as vendor:product')
    args = parser.parse_args()
    vendor, product = args.id.lower().split(':')
    kernel32, hid, cfgmgr32 = libraries()
    mine = [path for path in paths(hid, cfgmgr32) if f'vid_{vendor}&pid_{product}' in path.lower()]
    print(f'{len(mine)} HID interface(s) of {vendor}:{product}')
    for path in mine:
        plain = path.split('#')[1] if '#' in path else path
        print(f'-- {plain.upper()}')
        told, answer = said(kernel32, hid, path)
        if told is None:
            print('   could not be asked:', answer)
            continue
        print(f'   ids {told["vendor"]:04x}:{told["product"]:04x}, version {told["version"]:04x}; '
              f'usage page 0x{told["usage page"]:04X}, usage 0x{told["usage"]:04X}; {told["collections"]} collection(s)')
        print(f'   a report at the most: {told["input bytes"]} bytes in, {told["output bytes"]} bytes out, '
              f'{told["feature bytes"]} bytes of feature (each with its one byte of report number)')
        for kind, lines in told['reports'].items():
            for first, last, words in grouped(lines):
                which = f'report {first}' if first == last else f'reports {first} to {last}, each'
                print(f'   {kind} {which}: {words}')
        for words, access, share in (('to talk to it, beside others', READ | WRITE, SHARE_BOTH), ('alone', READ | WRITE, 0)):
            handle, answer = opened(kernel32, path, access, share)
            if handle is not None:
                kernel32.CloseHandle(handle)
            print(f'   opened {words}: {answer}' + (', and closed at once' if handle is not None else ''))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
