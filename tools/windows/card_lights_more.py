"""The card's lights: how fast they take colours, and the controller's own effects.

    card_lights_more.py rate               how many changes a second, three ways (2 s each)
    card_lights_more.py sweep SECONDS      colours going round all five parts, colour words only
    card_lights_more.py effect NAME        one of the controller's own effects on the three fans, left standing
    card_lights_more.py white              every part still white again

The words are those of orchestratorgb/devices/cardlights.py and, for the effects, those OpenRGB's source has for this controller
(GigabyteRGBFusion2GPUController: mode 0x88, colours 0x40, 0xB0 and up). The word that makes the card keep
something in its own memory (it begins 0xAA) is not here and is never sent. One address only: where it answers.
"""
import colorsys
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # the repository
from orchestratorgb.devices import cardlights

EFFECTS = {'breathing': 0x02, 'cycle': 0x03, 'flashing': 0x04, 'gradient': 0x05, 'shift': 0x06, 'wave': 0x07,
           'dual': 0x08, 'tricolor': 0x0B}
RED, GREEN, BLUE, WHITE, DARK = (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0)
RAINBOW = [tuple(int(part * 255) for part in colorsys.hsv_to_rgb(step / 8, 1.0, 1.0)) for step in range(8)]

line = cardlights.Line()
lights = cardlights.Lights(line, zones=5)
address = lights.address


def send(words):
    for word in words:
        line.write(address, word)


def colours_only(colours):
    """The colour words of cardlights.words() for five parts, without the words that name the way of lighting."""
    return [bytes((0xB0, 0x01, *colours[0], *colours[1])), bytes((0xB1, 0x01, *colours[2], 0, 0, 0)),
            bytes((0x40, *colours[3], 4, 0, 0, 0)), bytes((0x40, *colours[4], 5, 0, 0, 0))]


def round_the_wheel(at, parts=5):
    return [tuple(int(part * 255) for part in colorsys.hsv_to_rgb((at / 4.0 + index / parts) % 1.0, 1.0, 1.0)) for index in range(parts)]


def timed(make, seconds):
    changes, began = 0, time.perf_counter()
    while time.perf_counter() - began < seconds:
        send(make(time.perf_counter() - began))
        changes += 1
    return changes / (time.perf_counter() - began)


def effect(mode, colours, speed=2, flag=0):
    """One of the controller's own ways of lighting on the three fans (parts 1 to 3)."""
    words = []
    for zone in range(3):
        words.append(bytes((0x88, mode, speed, 0x63, flag, zone + 1, 0, 0)))
        if mode == 0x03:
            continue                                            # the colours going round by themselves: no colour word
        if mode in (0x06, 0x0B):                                # eight colours a part, two a word
            for step in range(4):
                words.append(bytes((0xB0 + zone * 4 + step, mode, *colours[2 * step], *colours[2 * step + 1])))
        elif zone < 2:
            words.append(bytes((0xB0, mode, *colours[0], *colours[1])))
        else:
            words.append(bytes((0xB1, mode, *colours[2], 0, 0, 0)))
    return words


what = sys.argv[1]
if what == 'rate':
    lights.set(WHITE)
    print(f'all the words, five parts: {timed(lambda at: cardlights.words(round_the_wheel(at)), 2):.1f} changes a second (10 words a change)')
    print(f'colour words only, five parts: {timed(lambda at: colours_only(round_the_wheel(at)), 2):.1f} a second (4 words a change)')
    print(f'colour words only, the three fans: {timed(lambda at: colours_only(round_the_wheel(at))[:2], 2):.1f} a second (2 words a change)')
    lights.set(WHITE)
elif what == 'sweep':
    lights.set(WHITE)
    print(f'colours went round on colour words only: {timed(lambda at: colours_only(round_the_wheel(at)), float(sys.argv[2])):.1f} a second', flush=True)
    lights.set(WHITE)
elif what == 'effect':
    name = sys.argv[2]
    mode = EFFECTS[name]
    lights.set([DARK, DARK, DARK, WHITE, WHITE])                # the fans dark first, the two logos white
    eight = RAINBOW if name == 'shift' else [RED, GREEN, BLUE, RED, GREEN, BLUE, RED, GREEN]
    words = effect(mode, eight if mode in (0x06, 0x0B) else [RED, GREEN, BLUE],
                   flag=8 if name in ('gradient', 'tricolor', 'shift') else 0)
    send(words)
    print(f'{name} (way 0x{mode:02X}) on the three fans: {len(words)} words taken; the logos still white')
elif what == 'white':
    lights.set(WHITE)
    print('every part still white')

