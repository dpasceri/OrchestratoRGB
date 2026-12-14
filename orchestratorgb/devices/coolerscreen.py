"""The cooler's round screen: our own pictures on it.

The screen on the iCUE LINK TITAN's pump is a USB device of its own (1b1c:0c4e, "iCUE LINK
AIO LCD Screen Module"; docs/windows/screen.md says what it is to Windows). It shows what
it is sent, picture by picture, and by itself it shows the liquid's temperature.

- A picture is a JPEG of 480 by 480 dots, cut into the device's output reports of 1,024
  bytes: report 2, a head of eight bytes (which piece this is, how many of its bytes
  count, and a mark on the last piece, at which the screen draws), then the piece.
- A feature report of 32 bytes (report 3) sets one thing: the brightness, or which way
  up the picture stands.
- Letting go: two feature reports hand the screen back to its own picture, and the
  brightness goes back to full. They are what the hub service sends when it lets a
  screen go; what each of the two means by itself is not known here.

packets() and the reports are plain bytes and are tested on any PC. Screen is the Windows
way to the device: its one HID interface opened as a file, shared, since something of
Windows' own holds it open as well (screen.md). Nothing here is started by importing it.
"""
import json
from pathlib import Path
import re
import struct

from ..themes import own

VENDOR, PRODUCT = 0x1B1C, 0x0C4E
PICTURES = Path(__file__).resolve().parent.parent / 'themes'       # a theme's pictures for the screen: <theme>/cooler_still.jpg, <theme>/cooler_pictures/
SIZE = 480                      # dots across and down
REPORT, HEAD = 1024, 8          # an output report with its number, and the head inside it
ROOM = REPORT - HEAD            # a picture's bytes in one report
PIECES = 256                    # a piece's number is one byte
FEATURE = 32                    # a feature report with its number
BRIGHTNESS, TURN, RETURN_A, RETURN_B = 0x0B, 0x0C, 0x1E, 0x1D


def packets(jpeg):
    """A JPEG as the output reports that show it, in order. Refused (ValueError) when it
    is not a JPEG or is larger than the device's count of pieces can carry."""
    jpeg = bytes(jpeg)
    if jpeg[:2] != b'\xff\xd8' or jpeg[-2:] != b'\xff\xd9':
        raise ValueError('the screen takes a JPEG, whole')
    if len(jpeg) % ROOM == 0:
        jpeg += b'\0'           # the last piece is known by being short: one byte after the picture's end makes it so
    if len(jpeg) > PIECES * ROOM:
        raise ValueError(f'a picture of {len(jpeg)} bytes is more than the screen takes ({PIECES * ROOM})')
    pieces = [jpeg[at:at + ROOM] for at in range(0, len(jpeg), ROOM)]
    return [bytes((0x02, 0x05, 0x01, int(number == len(pieces) - 1), number, 0x00)) + struct.pack('<H', len(piece))
            + piece + bytes(ROOM - len(piece)) for number, piece in enumerate(pieces)]


def theme_folder(theme, folder=PICTURES):
    """Where a theme's pictures for the screen are: <folder>/<theme>/; and for a live theme of
    this PC's own that the project has not, the theme's own folder (themes/own.py, which
    travels to every PC of the owner's by git like the rest of their private repository).
    The name is only ever looked up among the themes found on this PC, never used as a path
    of its own."""
    here = Path(folder) / theme
    if folder is PICTURES and not here.is_dir():
        mine = own.named(theme)
        if mine is not None:
            return mine.folder
    return here


def theme_picture(theme, folder=PICTURES):
    """The picture the screen shows while a theme plays: the JPEG cooler_still.jpg in
    the theme's folder, orchestratorgb/themes/<theme>/, or None when the theme has none (the screen is then left to
    its own picture). They are drawn by the project's tools and travel by git; until a designer
    has made the screen a picture of its own for a theme, it is a ring in the theme's
    colours (tools/make_screen_proof.py)."""
    if type(theme) is not str or not re.fullmatch(r'[a-z][a-z0-9-]{0,23}', theme):
        return None
    try:
        jpeg = (theme_folder(theme, folder) / 'cooler_still.jpg').read_bytes()
        packets(jpeg)
        return jpeg
    except (OSError, ValueError):
        return None


LOOP_RATES = (1, 30)            # frames a second a moving picture may ask for: the screen was seen to take 30
LOOP_MOST = 600                 # frames in a moving picture, at the most


def theme_loop(theme, folder=PICTURES):
    """The moving picture the screen shows while a theme plays, or None when the theme
    has none: (frames a second, [a JPEG for each frame]) from the folder
    orchestratorgb/themes/<theme>/cooler_pictures/, which holds the frames as 000.jpg, 001.jpg, ... and
    loop.json, {"frames_a_second": a whole number}. It is a loop: whoever plays it shows
    frame `int(show time * frames a second) % how many`, so every machine is at the same
    frame and a restart drops in where the others are. Like the stills the frames are
    drawn by the project's tools and travel by git; a folder that is not whole (a frame missing
    from the row, one that is no JPEG) is no moving picture."""
    if type(theme) is not str or not re.fullmatch(r'[a-z][a-z0-9-]{0,23}', theme):
        return None
    try:
        where = theme_folder(theme, folder) / 'cooler_pictures'
        rate = json.loads((where / 'loop.json').read_text(encoding='utf-8'))['frames_a_second']
        if type(rate) is not int or not LOOP_RATES[0] <= rate <= LOOP_RATES[1]:
            return None
        names = sorted(path.name for path in where.iterdir() if re.fullmatch(r'[0-9]{3}\.jpg', path.name))
        if not names or len(names) > LOOP_MOST or names != [f'{number:03d}.jpg' for number in range(len(names))]:
            return None
        frames = [(where / name).read_bytes() for name in names]
        for jpeg in frames:
            packets(jpeg)
        return rate, frames
    except (OSError, ValueError, KeyError, TypeError):
        return None


def feature(what, value):
    """One feature report: `what` is BRIGHTNESS (0 to 100), TURN, or one of the two that
    hand the screen back."""
    if what not in (BRIGHTNESS, TURN, RETURN_A, RETURN_B) or type(value) is not int or not 0 <= value <= 255:
        raise ValueError('not a report the screen is known to take')
    return bytes((0x03, what, value, 0x01)) + bytes(FEATURE - 4)


def brightness(percent):
    return feature(BRIGHTNESS, max(0, min(100, int(percent))))


def letting_go():
    """The reports that hand the screen back to its own picture, in order."""
    return [feature(RETURN_A, 1), feature(RETURN_B, 0), brightness(100)]


class Screen:
    """The Windows way to the screen. Screen() finds and opens it (OSError when it is not
    there or cannot be opened); show() sends one picture; close() hands it back to its
    own picture unless told to leave ours standing."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes as wt

        class Guid(ctypes.Structure):
            _fields_ = [('a', wt.DWORD), ('b', wt.WORD), ('c', wt.WORD), ('d', ctypes.c_ubyte * 8)]

        self._ctypes = ctypes
        self._kernel32 = kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        self._hid = hid = ctypes.WinDLL('hid')
        cfgmgr32 = ctypes.WinDLL('cfgmgr32')
        kernel32.CreateFileW.restype = wt.HANDLE
        kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
        kernel32.WriteFile.argtypes = [wt.HANDLE, ctypes.c_char_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
        kernel32.CloseHandle.argtypes = [wt.HANDLE]
        hid.HidD_SetFeature.argtypes = [wt.HANDLE, ctypes.c_char_p, wt.ULONG]
        hid.HidD_SetFeature.restype = wt.BOOLEAN
        cfgmgr32.CM_Get_Device_Interface_List_SizeW.argtypes = [ctypes.POINTER(wt.ULONG), ctypes.POINTER(Guid), wt.LPCWSTR, wt.ULONG]
        cfgmgr32.CM_Get_Device_Interface_ListW.argtypes = [ctypes.POINTER(Guid), wt.LPCWSTR, ctypes.c_void_p, wt.ULONG, wt.ULONG]
        guid, size = Guid(), wt.ULONG(0)
        hid.HidD_GetHidGuid(ctypes.byref(guid))
        names = ''
        if not cfgmgr32.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(guid), None, 0):
            listed = ctypes.create_unicode_buffer(size.value)
            if not cfgmgr32.CM_Get_Device_Interface_ListW(ctypes.byref(guid), None, listed, size, 0):
                names = ctypes.wstring_at(listed, size.value)
        wanted = f'vid_{VENDOR:04x}&pid_{PRODUCT:04x}'
        found = [name for name in names.split('\0') if wanted in name.lower()]
        if len(found) != 1:
            raise OSError(f"the cooler's screen was not found (HID devices that are it: {len(found)})")
        read_write, share_both, existing = 0x80000000 | 0x40000000, 0x1 | 0x2, 3
        self._handle = kernel32.CreateFileW(found[0], read_write, share_both, None, existing, 0, None)
        if self._handle in (None, wt.HANDLE(-1).value):
            self._handle = None
            raise OSError(f"the cooler's screen could not be opened (Windows' error {ctypes.get_last_error()})")

    def _out(self, report):
        written = self._ctypes.c_ulong(0)
        if not self._kernel32.WriteFile(self._handle, report, len(report), self._ctypes.byref(written), None) or written.value != len(report):
            raise OSError(f"the screen did not take a report (Windows' error {self._ctypes.get_last_error()})")

    def tell(self, report):
        """Send one feature report (feature(), brightness())."""
        if not self._hid.HidD_SetFeature(self._handle, report, len(report)):
            raise OSError(f"the screen did not take a setting (Windows' error {self._ctypes.get_last_error()})")

    def show(self, jpeg):
        """Send one picture. Returns how many reports it took."""
        reports = packets(jpeg)
        for report in reports:
            self._out(report)
        return len(reports)

    def close(self, ours_stays=False):
        """Let the screen go: back to its own picture, unless `ours_stays`."""
        handle, self._handle = self._handle, None
        if handle is None:
            return
        try:
            if not ours_stays:
                self._handle = handle
                for report in letting_go():
                    self.tell(report)
        finally:
            self._handle = None
            self._kernel32.CloseHandle(handle)

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self.close()
