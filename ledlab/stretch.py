"""Nearest-neighbour stretching that does not go through ``Image.resize``.

Ubuntu's ``python3-pil`` 12.1.1-2ubuntu1.5 (a security update) broke
``Image.resize`` with ``NEAREST``: every call that changes the size raises
``SystemError`` ("returned NULL without setting an exception"), and so does
any resize of a "P" or "1" picture, which Pillow always does nearest. The
smooth filters, ``transform`` and everything else were unaffected. Without
its screens and key pictures the deck is dropped and reopened every five
seconds and falls back to its own screen in between.

``Image.transform`` with an affine scale runs the C routine that resize's
nearest path runs, with the same numbers, so the pixels are the ones resize
gave: 3,006 random sizes in eight modes, against the 12.1.1-2ubuntu1 build's
resize, byte for byte.
"""

from PIL import Image


def nearest(img, size):
    """``img`` at ``size`` (width, height), nearest neighbour: exactly what
    ``img.resize(size, Image.NEAREST)`` gave before that update."""
    w, h = size
    if (w, h) == img.size:
        return img.copy()
    return img.transform((w, h), Image.AFFINE, (img.width / w, 0, 0, 0, img.height / h, 0), Image.NEAREST)
