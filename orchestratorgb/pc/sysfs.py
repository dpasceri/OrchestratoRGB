"""Small reads of sysfs and /proc for the readers that run every second (the
kernel's sensors, the viewer's USB, card, processor and monitor readings, the
mouse's and mousepad's plug check). Read-only."""
import locale
import os
import sys

# read only, and not handed on to a program this one starts. Windows has no
# O_CLOEXEC; Python hands no file on there unless asked.
_READ = os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0)


def read_text(path):
    """Path(path).read_text(): the same text (the locale's encoding, strict;
    universal newlines) and the same errors, from plain system calls instead of
    file objects, about half the time for a sysfs value."""
    fd = os.open(path, _READ)
    try:
        data = os.read(fd, 65536)
        if data:
            chunks = [data]
            while chunk := os.read(fd, 65536):
                chunks.append(chunk)
            if len(chunks) > 1:
                data = b''.join(chunks)
    finally:
        os.close(fd)
    text = data.decode('utf-8' if sys.flags.utf8_mode else locale.getencoding())
    return text.replace('\r\n', '\n').replace('\r', '\n') if '\r' in text else text


def names(directory):
    """The entries of `directory`, sorted (as sorted(Path(directory).iterdir())
    orders them); OSError when it cannot be listed."""
    return sorted(os.listdir(directory))
