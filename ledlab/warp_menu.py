"""The deck's Time Warp page: which key does what, and the nine colours.

The key right of the screen saver key (KEY) opens the page. It then covers all
twelve keys until Back:

      red    | back          | white
      orange | off           | pink
      yellow | current theme | purple
      green  | cyan          | blue

Back, off and the current theme run down the middle, and the nine colours make
a U round them: a quick way to turn on Time Warp across all fans.

A colour puts every fan in Time Warp, lit in that one colour. Current theme
puts them in Time Warp on the picture the theme happened to show, standing
still (a fan in Time Warp cannot be given moving light: docs/TIMEWARP.md). Off
gives the fans back to the theme. Back only leaves the page.
"""
KEY = 8                         # on the main page: opens this one
BACK, OFF, THEME = 1, 4, 7      # down the middle of the page
# the U round them, down the left, along the bottom, up the right:
# key -> (name, the fans' colour). Every colour has a channel at 255: a fan in
# Time Warp is about five times dimmer, so it gets all there is.
COLORS = {0: ('red', (255, 0, 0)),
          3: ('orange', (255, 64, 0)),
          6: ('yellow', (255, 160, 0)),
          9: ('green', (0, 255, 0)),
          10: ('cyan', (0, 255, 190)),
          11: ('blue', (0, 60, 255)),
          8: ('purple', (140, 0, 255)),
          5: ('pink', (255, 0, 130)),
          2: ('white', (255, 255, 255))}
