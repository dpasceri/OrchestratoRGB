"""A motherboard's own light, on Windows: one colour of ours.

The board this is written for is an MSI MAG B550 TOMAHAWK MAX WIFI (docs/windows/board.md). Its light
controller is a small USB device on the board itself (1462:7c91). It is not a row of
lights we may paint one by one here: it holds one page of settings, 185 bytes, with ten
bytes for each thing it can light (the board's own lights, and the board's plugs for
strips and fans), and it is read and written whole, as one HID feature report.

- settings(read, colour) is what makes the page to send: the page just read from the
  board, with the board's own lights put on the still way of lighting, at full
  brightness, in our colour. **Every other byte of the page goes back as it was read**:
  what the board's plugs are set to is not ours to change.
- **Nothing here ever tells the board to keep what it was sent.** The page's last byte
  is the word that saves into the board's memory, and it is always sent as 0. What the
  owner saved there stays; what is set from here is gone with the board's power.
- A page of any other length than 185, or one that does not begin with the page's own
  number, is refused before anything is sent: boards of this maker with pages of another
  length exist, and a page of the wrong shape is how such a controller was once harmed
  (OpenRGB's own warning, THANKS.md).

settings() and Light are plain and tested on any PC, with a made-up door. Door is the
Windows way: the controller found among the HID devices by its two numbers, and asked for its page: nothing is sent unless
the page it gives is 185 bytes. (Windows wants every feature report handed over in a buffer
as long as the controller's longest, 725 bytes here; the page is the buffer's first 185.) Nothing is
started by importing this file.
"""
VENDOR, PRODUCT = 0x1462, 0x7C91
PAGE, LENGTH = 0x52, 185            # the settings page's number (its first byte) and its whole length
THING = 10                          # bytes for each thing lit: way, colour, speed and brightness, second colour, flags, one more
ONBOARD, ONBOARD_THINGS = 74, 7     # where the board's own lights begin in the page: one that leads, and six behind it
SAVE = 184                          # the page's last byte: 1 would save the page into the board. Always sent as 0
STILL = 0x01                        # the still way of lighting
FULL = 10 << 2                      # full brightness (ten steps of ten in a hundred, two bits up)
OURS, LEADS = 0x80, 0x01            # flags: the colour sent and not the board's own rainbow; the first leads the six
# The board in a machine's map, as one more row of lights beside the hubs' rows: a name of the map's kind (the
# controller's four letters, and 1), its kind, and its one light.
MAP_ROW = ('7c91-1', 'tomahawk', 1)


def page(read):
    """The page as it was read, checked: 185 bytes, the first the page's number."""
    read = bytes(read)
    if len(read) != LENGTH or read[0] != PAGE:
        raise ValueError(f"not the board's page of settings: {len(read)} bytes" + (f', the first 0x{read[0]:02X}' if read else ''))
    return read


def settings(read, colour):
    """The page to send: `read` with the board's own lights still, full and `colour`
    (r, g, b), every other byte as it was, and the saving byte 0."""
    out = bytearray(page(read))
    colour = tuple(colour)
    if len(colour) != 3 or any(type(part) is not int or not 0 <= part <= 255 for part in colour):
        raise ValueError('a colour is (r, g, b), each from 0 to 255')
    for thing in range(ONBOARD_THINGS):
        at = ONBOARD + thing * THING
        out[at:at + THING] = bytes((STILL, *colour, FULL, *colour, OURS | (LEADS if thing == 0 else 0), 0x00))
    out[SAVE] = 0
    return bytes(out)


def handed_back(read):
    """The page as it was read, to put the board's lights back as they were: the same
    bytes, and the saving byte 0."""
    out = bytearray(page(read))
    out[SAVE] = 0
    return bytes(out)


class Light:
    """The board's light over a door: anything with get() (the page as the board has
    it) and set(page). Light(door) reads the page once and keeps it (`was`); colour()
    sets our colour; close() puts back what was read."""

    def __init__(self, door):
        self.door = door
        self.was = page(door.get())
        self.sent = None

    def colour(self, colour):
        """Our colour on the board's own lights. A colour that is already there is not sent again."""
        colour = tuple(colour)
        if colour == self.sent:
            return False
        self.door.set(settings(self.was, colour))
        self.sent = colour
        return True

    def close(self):
        """Put the board's lights back as they were found, and let the door go."""
        try:
            if self.sent is not None:
                self.door.set(handed_back(self.was))
                self.sent = None
        finally:
            close = getattr(self.door, 'close', None)
            if close:
                close()


class Door:
    """The Windows way to the controller. Door() finds and opens it (OSError when it
    is not there, cannot be opened, or the page it gives is not 185 bytes)."""

    GET_FEATURE = 0x000B0192            # Windows' own word for "give me a feature report" (IOCTL_HID_GET_FEATURE)

    def __init__(self):
        import ctypes
        from ctypes import wintypes as wt

        class Guid(ctypes.Structure):
            _fields_ = [('a', wt.DWORD), ('b', wt.WORD), ('c', wt.WORD), ('d', ctypes.c_ubyte * 8)]

        class Caps(ctypes.Structure):
            _fields_ = [('usage', wt.USHORT), ('usage_page', wt.USHORT), ('input', wt.USHORT), ('output', wt.USHORT),
                        ('feature', wt.USHORT), ('rest', wt.USHORT * 27)]

        self._ctypes = ctypes
        self._kernel32 = kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        self._hid = hid = ctypes.WinDLL('hid', use_last_error=True)
        cfgmgr32 = ctypes.WinDLL('cfgmgr32')
        kernel32.CreateFileW.restype = wt.HANDLE
        kernel32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
        kernel32.CloseHandle.argtypes = [wt.HANDLE]
        kernel32.DeviceIoControl.argtypes = [wt.HANDLE, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD,
                                             ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
        for call in (hid.HidD_SetFeature, hid.HidD_GetFeature):
            call.argtypes = [wt.HANDLE, ctypes.c_char_p, wt.ULONG]
            call.restype = wt.BOOLEAN
        hid.HidD_GetPreparsedData.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
        hid.HidD_GetPreparsedData.restype = wt.BOOLEAN
        hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
        hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(Caps)]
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
            raise OSError(f"the board's light controller was not found (HID devices that are it: {len(found)})")
        read_write, share_both, existing = 0x80000000 | 0x40000000, 0x1 | 0x2, 3
        self._handle = kernel32.CreateFileW(found[0], read_write, share_both, None, existing, 0, None)
        if self._handle in (None, wt.HANDLE(-1).value):
            self._handle = None
            raise OSError(f"the board's light controller could not be opened (Windows' error {ctypes.get_last_error()})")
        parsed, caps = ctypes.c_void_p(), Caps()
        if not hid.HidD_GetPreparsedData(self._handle, ctypes.byref(parsed)):
            self.close()
            raise OSError("the board's light controller did not say what reports it has")
        hid.HidP_GetCaps(parsed, ctypes.byref(caps))
        hid.HidD_FreePreparsedData(parsed)
        self.usage, self.reports = (caps.usage_page, caps.usage), (caps.input, caps.output, caps.feature)
        self._longest = caps.feature
        try:
            if caps.feature < LENGTH:
                raise OSError(f"the board's light controller's longest feature report is {caps.feature} bytes, under {LENGTH}")
            self.get()
        except OSError:
            self.close()
            raise

    def get(self):
        ctypes = self._ctypes
        buffer = ctypes.create_string_buffer(bytes((PAGE,)) + bytes(self._longest - 1), self._longest)
        given = ctypes.c_ulong(0)
        if not self._kernel32.DeviceIoControl(self._handle, self.GET_FEATURE, None, 0, buffer, self._longest, ctypes.byref(given), None):
            raise OSError(f"the board's light controller did not give its page (Windows' error {ctypes.get_last_error()})")
        self.given = given.value
        if given.value != LENGTH:
            raise OSError(f"the board's light controller gave a page of {given.value} bytes, not {LENGTH}: nothing is sent to it")
        return buffer.raw[:LENGTH]

    def set(self, sent):
        sent = page(sent)
        if sent[SAVE] != 0:
            raise ValueError("a page that would be saved into the board is never sent")
        if not self._hid.HidD_SetFeature(self._handle, sent + bytes(self._longest - LENGTH), self._longest):
            raise OSError(f"the board's light controller did not take the page (Windows' error {self._ctypes.get_last_error()})")

    def close(self):
        handle, self._handle = self._handle, None
        if handle is not None:
            self._kernel32.CloseHandle(handle)
