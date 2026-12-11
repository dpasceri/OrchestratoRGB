"""A file only its owner can read, on Linux and on Windows.

    write_private(path, data)   write bytes to a file no other user of the machine can read
    is_private(path)            whether a file is so

Written for the beat's key (docs/MULTI_MACHINE.md): 32 bytes that must not be readable by
another user of the machine. It imports nothing from the app and touches no device.

On Linux "only its owner" is the file's mode: 600, and the owner is the user running this.

On Windows a mode means nothing: a file is read by whoever its list of permissions (its
DACL) lets in, and a new file takes that list from its folder. So here the file is MADE
with a list of its own that names one user, the one running this, and takes nothing from
the folder; and is_private asks Windows for the file's owner and list and says yes only
when the owner is this user and nobody else is let in. Windows' own calls through ctypes;
nothing is installed. An administrator of the machine can still take any file over: that
is true of every file on Windows, and of root on Linux.

The file is written under another name beside it and then put in its place, so a reader
finds the old file or the new one, never half of one, and never one that is not private.
"""
import os
from pathlib import Path

WINDOWS = os.name == 'nt'


def write_private(path, data):
    """Write `data` (bytes) to `path` so that only the user running this can read it."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError('write_private takes bytes')
    path = Path(path)
    new = path.with_name(path.name + '.new')
    try:
        new.unlink()                    # one left by a run that died: it is made afresh, with its own permissions
    except FileNotFoundError:
        pass
    descriptor = _open_private_windows(new) if WINDOWS else os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            if not WINDOWS:
                os.fchmod(stream.fileno(), 0o600)       # whatever the umask says
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(new, path)
    except BaseException:
        try:
            new.unlink()
        except OSError:
            pass
        raise


def is_private(path):
    """True when only the user running this can read the file. False for a file anyone
    else is let into, or that belongs to someone else. Raises OSError when there is no
    such file or it cannot be asked about."""
    if WINDOWS:
        return _is_private_windows(Path(path))
    found = os.stat(path)
    return found.st_uid == os.getuid() and not found.st_mode & 0o077


# Windows -----------------------------------------------------------------------------------

def _windows():
    """Windows' own libraries, with the calls used here declared."""
    import ctypes
    from ctypes import wintypes
    advapi32 = ctypes.WinDLL('advapi32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                     wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                             ctypes.POINTER(wintypes.DWORD)]
    advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
    advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.ULONG)]
    advapi32.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [
        ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(wintypes.ULONG)]
    advapi32.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, ctypes.c_void_p,
                                               ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                               ctypes.POINTER(ctypes.c_void_p)]
    advapi32.GetNamedSecurityInfoW.restype = wintypes.DWORD
    return ctypes, wintypes, advapi32, kernel32


def _failed(ctypes, what):
    return ctypes.WinError(ctypes.get_last_error(), what)


def _my_sid():
    """The user running this, as Windows writes a user: 'S-1-5-21-...'."""
    ctypes, wintypes, advapi32, kernel32 = _windows()
    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), 0x0008, ctypes.byref(token)):     # TOKEN_QUERY
        raise _failed(ctypes, 'OpenProcessToken')
    try:
        size = wintypes.DWORD()
        advapi32.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))                         # 1: TokenUser
        held = ctypes.create_string_buffer(size.value)
        if not advapi32.GetTokenInformation(token, 1, held, size, ctypes.byref(size)):
            raise _failed(ctypes, 'GetTokenInformation')
        sid = ctypes.cast(held, ctypes.POINTER(ctypes.c_void_p))[0]                                 # TOKEN_USER begins with the SID's address
        text = wintypes.LPWSTR()
        if not advapi32.ConvertSidToStringSidW(sid, ctypes.byref(text)):
            raise _failed(ctypes, 'ConvertSidToStringSidW')
        try:
            return text.value
        finally:
            kernel32.LocalFree(ctypes.cast(text, wintypes.HLOCAL))
    finally:
        kernel32.CloseHandle(token)


def _open_private_windows(path):
    """Make a new file whose permissions name this user alone, and give it as a file
    descriptor to write to. The permissions are the file's from the instant it exists:
    it is never there with its folder's."""
    import msvcrt
    ctypes, wintypes, advapi32, kernel32 = _windows()

    class Attributes(ctypes.Structure):                 # SECURITY_ATTRIBUTES
        _fields_ = [('length', wintypes.DWORD), ('descriptor', ctypes.c_void_p), ('inherit', wintypes.BOOL)]

    # O: the owner. D: the list; P: nothing is taken from the folder; one entry: Allow, File All, this user.
    sid = _my_sid()
    descriptor = ctypes.c_void_p()
    if not advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            f'O:{sid}D:P(A;;FA;;;{sid})', 1, ctypes.byref(descriptor), None):
        raise _failed(ctypes, 'ConvertStringSecurityDescriptorToSecurityDescriptorW')
    try:
        attributes = Attributes(ctypes.sizeof(Attributes), descriptor, False)
        # GENERIC_WRITE, shared with nobody, CREATE_NEW (fails if it is there), FILE_ATTRIBUTE_NORMAL
        handle = kernel32.CreateFileW(str(path), 0x40000000, 0, ctypes.byref(attributes), 1, 0x80, None)
        if handle in (None, wintypes.HANDLE(-1).value):
            raise _failed(ctypes, f'CreateFileW {path}')
    finally:
        kernel32.LocalFree(descriptor)
    return msvcrt.open_osfhandle(handle, os.O_WRONLY | getattr(os, 'O_BINARY', 0))


def _permissions_windows(path):
    """A file's owner and who its list lets in, asked of Windows: (the owner as Windows
    writes a user, whether the list takes nothing from the folder, the list's entries as
    (allow or deny, who), or None when the file has no list and so lets everyone in)."""
    import re
    ctypes, wintypes, advapi32, kernel32 = _windows()
    asked = 0x1 | 0x4                                    # OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION
    descriptor = ctypes.c_void_p()
    error = advapi32.GetNamedSecurityInfoW(str(path), 1, asked, None, None, None, None, ctypes.byref(descriptor))     # 1: SE_FILE_OBJECT
    if error:
        raise ctypes.WinError(error, f'GetNamedSecurityInfoW {path}')
    try:
        text = wintypes.LPWSTR()
        if not advapi32.ConvertSecurityDescriptorToStringSecurityDescriptorW(descriptor, 1, asked, ctypes.byref(text), None):
            raise _failed(ctypes, 'ConvertSecurityDescriptorToStringSecurityDescriptorW')
        try:
            written = text.value
        finally:
            kernel32.LocalFree(ctypes.cast(text, wintypes.HLOCAL))
    finally:
        kernel32.LocalFree(descriptor)
    # 'O:<owner>D:<flags>(<entry>)(<entry>)...'; an entry is 'type;flags;rights;;;who'
    owner = re.match(r'O:([^:]*?)(?:[GDS]:|$)', written)
    owner = owner.group(1) if owner else ''
    at = written.find('D:')
    if at < 0:
        return owner, False, None
    flags, entries = re.match(r'([A-Z_]*)((?:\([^)]*\))*)', written[at + 2:]).groups()
    if 'NO_ACCESS_CONTROL' in flags:
        return owner, False, None
    return owner, 'P' in flags, [(entry.split(';')[0], entry.split(';')[5]) for entry in re.findall(r'\(([^)]*)\)', entries)]


def _is_private_windows(path):
    if not path.is_file():
        raise FileNotFoundError(str(path))
    me = _my_sid()
    owner, own_list, entries = _permissions_windows(path)
    if entries is None or not own_list or _same_user(owner, me) is False:
        return False
    # every entry that lets someone in must be for this user; an entry that keeps someone out lets nobody in
    return all(_same_user(who, me) for kind, who in entries if kind != 'D')


def _same_user(written, sid):
    """Windows writes a few well-known users by two letters and all others in full."""
    return written == sid
