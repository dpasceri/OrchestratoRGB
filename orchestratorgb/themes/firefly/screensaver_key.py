"""The screen saver key while the lights are on firefly: see _screen.py."""
from ...devices.deck.key_icons._screen import LOOP_S, POSTER_S, draw


def render(t):
    return draw('firefly', t)
