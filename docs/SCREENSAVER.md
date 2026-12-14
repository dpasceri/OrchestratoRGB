# The screen saver

One live picture per theme (`ember`, `beads`, `firefly`), painted by the graphics
card at the monitor's own pixels, as often as it refreshes, in HDR. The scenes are
made for 5120 × 2160 at 165 times a second. Nothing
is recorded or compressed: every frame is drawn fresh, so it never repeats.

```bash
python3 -m orchestratorgb.screensaver show                 # full screen, follows the lights' theme; Esc ends it
python3 -m orchestratorgb.screensaver show --scene ember   # one scene, whatever the lights do
python3 -m orchestratorgb.screensaver show --hold --seconds 20   # as the deck's key shows it: it holds the keyboard ("The hold")
```

The deck's middle key of the third row starts and stops it (`rgb-screensaver.service`).
Started by the key it holds the keyboard and the pointer: no key leads out of the picture
and the mouse moves nothing until the key ends it ("The hold", below). While it shows,
the deck's whole glass is a wallpaper of the theme too, with a Back key that ends both
([DECK.md](DECK.md), "The deck's wallpaper page").
A start turns the screen black at once and fades the scene up when it is built
(ember bakes its bed for 0.9 s; beads and firefly take about 0.1 s). After 30
minutes on a lit monitor the RGB app puts the monitor to sleep (`orchestratorgb/devices/monitor.py`).

## What holds for whoever changes it

- It is painted live, never recorded: nothing here is compressed, and a
  5K 165 Hz film without compression is about 330 GB a minute. Each frame
  is drawn at the monitor's own size and must hold the budget `bench`
  checks (a median of 4.5 ms at 5120 × 2160).
- `python3 -m orchestratorgb.screensaver show` takes over the owner's monitor. Never
  run it from a test, and say so before running it by hand. With `--hold`, as
  the deck's key runs it, it takes their keyboard too ("it holds the
  keyboard", below).
- `shots`, `strip` and `bench` draw off-screen on the monitor's own card,
  never on another: on a PC with more than one graphics card the others may
  be doing work of their own (running AI models, say), and a measuring run
  there makes a card hot and loud for nothing. While the screen saver is
  showing they do not draw at all. They look as they start, again once
  their turn on the card comes (`tools.take_card`), and about once a second
  while they draw (`tools.Lookout`). If it starts mid-run, `shots` and
  `strip` wait for it to end and go on (their pictures come out the same),
  `bench` stops and says so (a timing beside it is spoilt), the scene tests
  skip, the cooler-screen painters wait, and `tools/twin.py` stops and
  keeps the frames done. A tool that looks only as it starts is not enough:
  a measuring run that went on drawing beside the screen saver held it to 5
  to 41 frames a second for minutes. On its card they would make its
  picture stutter, and they never move to another card by themselves: an
  owner turns the screen saver on often and without a word, and each time
  that would put test pictures on a card that has other work. `--card`
  still names a card outright; ask the owner first. (`tools/theme.py`, which
  shows a PC's own theme off the hardware, names a spare card by itself only
  while that card holds nothing: under 1 GB of its memory in use.) Look before saying what
  is running (`systemctl --user is-active rgb-screensaver`), and never from
  a check made earlier.
- A start must show at once. The screen goes black before the scene is built,
  and for three seconds after a start a second press does not stop it: with a
  scene that takes long to build and a desktop that stands there unchanged,
  a person presses again and so cancels it. Measure a new scene's build
  time; over about 0.3 s is felt. Ember builds in 0.9 s: the driver makes a
  deleted program wait for its background compile (0.6 s of what had been
  1.6), so the bake's programs are kept until the scene goes.
- What the three scenes are:
  - Ember: real moving air that carries smoke up from the logs, sparks
    riding it, glints along the cracks, ash.
  - Firefly: about 30,700 stars, and the Milky Way as a broad band of lumpy
    star clouds parted by broken dust lanes, its bulge rising out of the
    far wood, with about 200,000 stars of its own that stand where its
    light is and twinkle in the warm air, the bright ones low down in
    colours; the meadow from 6 to 31 m drawn blade by blade every
    frame so each bends to the gusts by itself, a flash lighting the single
    blades beside it, dew glints, more kinds of plants. Warm light on its
    sapphire sky reads pink, so the band is silver with only a little gold.
    The moon is a five-day-old crescent with the moon's real face (seas
    where the real ones are, crater shadows along the line of light), 121
    pixels across; a thin band of haze crosses it every four minutes or so,
    and the high cloud glows round it. **Its unlit side is pixels switched
    off**, to show an OLED's contrast between the lit moon and its shadow:
    its disc hides the sky behind it, and only a passing cloud, in front,
    lifts it. Over the disc the haze is one even veil (fibres drawn across
    the black side read as a banded planet), and a test holds it. At its
    lowest the moon keeps 95 pixels of sky above the treetops (a test reads
    it off the scene's own wood). How dark the night is (`NIGHT`) is the
    owner's to set at the monitor.
  - Beads: a room of slow rain, about 115 drips across the width and into
    the depth, rows of pearls that catch each other and close into one, a
    pool that mirrors and answers them, and real ray tracing written in
    GLSL (a bead shows the beads beside it, in it and behind it). No solid
    line of liquid may stand (a thread is only a neck that snaps; a
    standing stream looks strange and flickers), nothing bright is drawn
    thinner than about 2.5 pixels, and single-pixel peaks are capped
    (uncapped they reach 40 times the screen's limit).
- **A bright thing must not lie on the same pixels showing after showing**:
  that wears an OLED. In firefly the sky turns to and fro at an even pace
  over the same 2.5 degrees each way; every showing starts at a moment the
  show picks at random (`show.moment`, `kit.showing`), which sets where
  along its to-and-fro the sky starts and the moon's own place among the
  stars, up to 0.03 picture heights (65 pixels) to one side of its path;
  both versions in `--compare` get the same moment; off-screen there is no
  moment and a scene starts where it always did (`--showing S` draws a
  given showing). A sine that stands nearly still for minutes at each end
  of its swing, started at the same point every time, does the opposite. A
  new start alone buys little: the pace of the swing matters as much.
- What a scene does half an hour in is measured, not taken from its first
  minute, which is all a flip shows:
  - Firefly's motes (`fly.vert`) drift at their own pace for as long as the
    scene runs: the way across is the pace summed over the time, kept in
    double precision (the first shader here to use doubles). A pace times
    the time, over a width that sways, swings them to and fro ever wider:
    ten minutes in at about three times their pace, half an hour in at
    eight times, half of them backwards.
  - Ember's grain and fast shimmer do not ride a clock that wraps: the
    offsets go to the shader as whole noise cells plus the part of one,
    exact for about 17 years. On a clock that wraps at 4096, every grain in
    focus changes at once in the frame across the wrap.
- The screen saver rests while nobody can see it. The desktop goes on asking
  for frames when the monitor sleeps (key 2) or the picture is covered, as
  fast as they come, and without a rest every one is painted in full with
  none shown. The desktop also says of every frame whether it reached the
  screen, so after a second without one the window hands out one frame a
  second (`Window.resting`), and the first frame shown again brings the full
  rate back. A stop or a theme change while resting happens at once, with
  no fade.
- After 30 minutes of screen saver on a lit monitor the app puts the monitor to
  sleep itself (`monitor.ScreenRest`). The desktop's idle timer is not
  touched and the screen saver holds nothing awake.
- It starts only with the deck's middle key of the third row (key 7) and
  never by itself, and that key ends it, or the Back key of the wallpaper
  page the deck wears while it shows ([DECK.md](DECK.md), "The deck's
  wallpaper page"); the monitor's own sleep is left alone. A test that sends
  key 7 through a real `Controls` must mock its `screensaver`, or the test
  run starts the real one.
- **Started by the key, it holds the keyboard.** It is not a picture behind
  the windows: the screen is locked to it. So the key's showing is `show
  --hold`: the desktop's shortcuts (the window switcher, the Super key, all
  of them) and Esc stop at the picture, and nothing typed reaches a window
  under it, until the key or the deck's Back ends it. The pointer is pinned
  with the keyboard:
  while the picture holds, the mouse moves nothing, and the pointer is where
  it was left when the picture ends. "The hold", below, says how.
  What holds for anyone changing it:
  - The desktop asks its owner once whether the picture may (Allow or Deny)
    and keeps the answer. That answer is the owner's click. Never write it
    into the desktop's store, and never answer the question on the owner's
    desktop from a test or a trial.
  - The stop must never need a key or the mouse: it is systemd stopping the
    unit. The desktop's own way out, Super+Esc, is not ours to take or to
    hide, and it must free the mouse with the keys: the pin on the pointer
    goes when the hold goes.
  - Try a change with `python3 tools/hold_trial.py` (a hidden desktop, 21
    checks), not with `show --hold` on the owner's desktop unasked. A
    `show --hold` by hand is not the key's unit, so neither the key nor the
    deck's Back can end it: give it `--seconds`. While any `show` runs the
    deck wears its wallpaper page, until a key of the deck closes it.
  - Before blinking any window on the owner's screen to learn something, see
    that there is a screen: `wl.Display().globals.get('wl_output')`. With
    the monitor away no window can show at all, and a test window that does
    not show reads, wrongly, as "the desktop does not give a new window the
    keyboard".
  - The show's journal says at every start whether the keyboard and the
    pointer are held. The keyboard's hold is seen on a real desktop; the
    pin on the pointer is tried on the hidden desktop only.
- Key 7 stays one of `anims.DECK_KEYS`: the themes still paint it and their
  looks are the owner's. Its picture covers their colour; do not take the key
  away from them. Key 8 to its right, the Time Warp key, stays one of them
  the same way.
- The desktop picks its card at startup: after moving the monitor's cable to
  another card, restart, or every frame is drawn on the old card and copied
  across. A monitor on a card of its own gives the picture that card to
  itself.
- HDR: frames go out as BT.2020 with the PQ curve, 1.0 being the desktop's
  white (203 nits). Highlights go as far as the peak the monitor reports
  (604 nits on the monitor the scenes were made on, about three times
  white). Sending more than a screen has flattens the brightest spots and
  pales their colour, so the monitor's own number is the safe one and
  stays. `--headroom` and the `hdrcheck` scene are there to try another.
- The deck's top-right key (key 2, `orchestratorgb/devices/monitor.py`) puts the monitor to sleep,
  so that an OLED's pixels rest. A second press brings the picture back only
  while the monitor is still on its socket; once fully asleep it cannot be
  woken from the PC (docs/HARDWARE.md). A press must ask the desktop for its
  power mode: deciding by the socket alone sends "off" again and again to a
  screen that is already dark. Like key 7 it stays one of the themes' six.

## How it reaches the screen

In `orchestratorgb/screensaver/`:

- `gl.py`: OpenGL 4.6 on a chosen card with no window (EGL + GBM through ctypes).
- `wl.py`, `protocols.py`: a small Wayland client speaking the wire protocol directly.
- `window.py`: the full-screen surface, and with `hold` its hold on the keyboard. It learns which card the desktop draws on
  (the scene is drawn on that card, never copied between cards), declares the frames
  as BT.2020 + PQ when the monitor's signal is HDR, and records when frames were shown.
  When none has been shown for a second (the monitor sleeps, the picture is covered)
  it hands out one frame a second, so the card rests until the screen is back.
- `engine.py`: what a scene is, and what it is handed (each frame's facts with its show time,
  the kit, where the picture's glass is in the room); the shared glow; the encode to the
  screen's signal.
- `show.py`: the loop on the monitor: theme following, fades, each showing's moment (`moment`),
  each frame's show time by the app's clock (`Follow.clock`, `Pace`), a frame-rate line in the
  journal.
- `tools.py`: stills, motion strips and timing, off-screen.

No extra packages: Python's standard library, Pillow (previews only) and the
system's own `libEGL` / `libgbm`. The Wayland protocol tables in `protocols.py` were
read out of the desktop's libraries (Mutter 50.1, Mesa 26.0).

## The hold

Without it the picture is a full-screen window like any other: the window switcher
leads out of it and typing lands in whatever window has the keyboard underneath. The
hold makes the picture own the screen. (A picture behind the windows, a real desktop
background, is not built: this desktop gives a program no way to be one, so it would
take a shell add-on.)

`show --hold` is that, and the deck's key passes it (`control.Switch`):

- **What it does.** The window asks the desktop for its shortcuts
  (`zwp_keyboard_shortcuts_inhibit_manager_v1`). While the picture has the keyboard, the
  window switcher, the Super key and every other shortcut of the desktop come to the
  picture as plain keys, and it drops them. Esc does not close a picture that holds. The
  mouse was never a way out: the picture covers the screen, the desktop shows no bar or
  dock over a full-screen window, and a click does nothing outside `--compare`.
- **The pointer is pinned with it** (`Window._pin_pointer`,
  `zwp_pointer_constraints_v1`). With the keyboard alone held, the hidden pointer would
  still go wherever the mouse was moved. So while the picture holds,
  the desktop keeps the pointer where it was: the mouse moves nothing, and when the
  picture ends the pointer is where it was left. The pin is asked for when the hold is
  granted and goes when the hold goes (Super+Esc frees the mouse with the keys). The
  desktop lifts it by itself while the keyboard is on something else (its own question,
  a window opened over the picture) and sets it again after.
- **The desktop asks its owner once.** The first time, it puts a question over the
  picture: "Allow inhibiting shortcuts: the app RGB wallpaper wants to inhibit shortcuts",
  Deny or Allow. Allow is the button Enter presses; Esc there is Deny (after a Deny the
  desktop tells the picture nothing: it just never holds, and Esc ends it). The answer is the
  owner's click: nothing in this project writes it, and no test or trial may answer it on
  the owner's own desktop.
- **It keeps the answer** (either one) under the name `rgb-screensaver.desktop`, and only
  because the desktop knows the window as an app by that name: `deploy/rgb-screensaver.desktop`,
  which `deploy/install.py` puts in `~/.local/share/applications`. Without the entry the
  question comes back at every showing. To be asked again after a Deny:

  ```bash
  gdbus call --session --dest org.freedesktop.impl.portal.PermissionStore --object-path /org/freedesktop/impl/portal/PermissionStore --method org.freedesktop.impl.portal.PermissionStore.DeletePermission gnome shortcuts-inhibitor rgb-screensaver.desktop
  ```
- **The ways out.** The deck's key, or the Back key of the wallpaper page the deck wears
  meanwhile: the stop is systemd stopping the unit, which needs no key of the keyboard's. And the desktop's own, which no window can take: **Super+Esc** gives the shortcuts
  back; after it Esc ends the picture and the window switcher works. That is the way out
  if the deck or the RGB app is down.
- **It needs the keyboard first.** The hold only acts while the picture has the keyboard,
  and the desktop makes its question about a window, so the hold is asked for when the
  keyboard first comes (`Window._focus`). A picture that has not been given it half a
  second after it starts asks the desktop to bring it forward (`Window.come_forward`, the
  door GTK's windows use): a show started from a session can otherwise go minutes
  without a key.
- **The journal says how it went**, at every start: "holding the keyboard: ...", or after
  three seconds "not holding the keyboard:" and why (the desktop has no such door; the
  picture was not given the keyboard; the question is still up, or was once answered Deny);
  and "holding the pointer where it is: ..." as the pin is set, "the pointer is free" as
  it is lifted.
- **Another window can still open over it** (a deck key that starts a program): it takes
  the keyboard, and the hold is the picture's again when the keyboard comes back to it.
  The picture does not push itself forward a second time.
- **By hand** a `show --hold` from a terminal is not the key's unit, so neither the key
  nor the deck's Back can end it: give it `--seconds`, or leave by Super+Esc and then Esc.

`python3 tools/hold_trial.py` tries all of it on a hidden desktop (a second gnome-shell
with no monitor, its settings and its store of answers in a folder that is thrown away)
and types there through that desktop's own remote-desktop door: the question, Enter as
its Allow, the keys that stop at the picture, the pointer staying put however the mouse is
moved and being where it was left when the picture ends, Super+Esc, the second showing
without a question, a Deny, coming forward. All of it has held true on GNOME Shell 50.1.

On a real desktop the keyboard's hold has been seen to take in each of six showings,
within a second of the start, the picture given the keyboard without having to ask to
come forward. **Not seen there yet: the pin on the pointer**; the journal's "holding the
pointer" line says whether it took. Not tried anywhere: the keyboard's volume and media
keys, which are the desktop's shortcuts too and should stop at the picture like the rest.

## Writing a scene

A scene is a folder with an `__init__.py` that names its class `SCENE`, and its
shader files beside it: a theme's is in its theme's folder,
`orchestratorgb/themes/<name>/screensaver/`, any other is `orchestratorgb/screensaver/scenes/<name>/`.
A theme of a PC's own brings its scene the same way, as `screensaver/` in the theme's
folder in the PC's own folder ([ADDING.md](ADDING.md), "A theme"), and every tool below
takes it by the theme's name.
`orchestratorgb/screensaver/scenes/example/` is a small complete one.

```python
from ...engine import Scene                       # a theme's scene: from ....screensaver.engine import Scene

class Mine(Scene):
    KEEP_BLACK = False                            # True leaves exact black out of the final dither
    BLOOM = 0.3                                   # shared glow added on top; 0 = none
    BLOOM_WEIGHTS = (0.2, 0.5, 1, 1, 0.8, 0.5)    # tight halo ... wide veil (each twice as wide)

    def setup(self):                              # once
        self.sky = self.kit.program('sky.frag')
        self.out = self.kit.target()

    def render(self, frame):                      # every frame
        self.kit.draw(self.sky, self.out, frame.uniforms())
        return self.out                           # linear light, full size, rgba16f

SCENE = Mine
```

**`frame`**: `t` seconds since the scene started, `dt` seconds since the last frame,
`n` frame number, `w`, `h` pixels, `headroom`. `frame.uniforms(**more)` gives the
standard uniforms `uRes`, `uTime`, `uDt`, `uFrame`, `uHeadroom`; a shader declares
the ones it uses.

`frame.show` is the **show time** of the frame: seconds on the clock the lights go
by (the lights' own `Frame.show`, [THEMES.md](THEMES.md)). What a scene takes from
it shows the same moment as the lights round the screen. On the monitor it is the
app's clock: the show asks the app (`GET /v1/show`, [API.md](API.md)), counts each
frame's show time on a refresh at a time so motion on it is even, and holds it to
the app's (`show.Pace`). Where nothing says one (the app is not running, a test) it
is `t`; so it is in the off-screen tools, where a picture at 12 s is the moment the
lights show at show second 12 (`--show SECONDS` starts it elsewhere). The show time
is tens of millions of seconds, which a shader's float keeps only to a second or
two: never hand it to a shader. `frame.turn(seconds, ahead=0.0)` is how far the show
is through a round that takes `seconds`, 0 to under 1, worked out in Python: hand a
shader that, for each motion on the show's clock.

**`self.kit`** (see `engine.Kit` and `gl.Context` for every argument):

| Call | Gives |
| --- | --- |
| `program('x.frag')` | a full-screen program; the shader gets `in vec2 uv` (0..1 from the bottom left) |
| `program(fs='p.frag', vs='p.vert')` | a program for instanced shapes |
| `program(cs='sim.comp')` | a compute program |
| `target(scale=1.0, fmt='rgba16f', mips=False, depth=False, samples=0)` | something to draw into; `.tex` to read it |
| `pair(scale=1.0)` | two targets for feedback: draw into `.back` reading `.front`, then `.swap()` |
| `texture(w, h, fmt, data=...)`, `buffer(data=kit.floats([...]))` | data for shaders (`depth=N` makes a 3D texture) |
| `draw(program, target, uniforms, blend=None)` | a full-screen pass |
| `draw_instances(program, target, count, vertices=4, uniforms=..., blend='add', buffers={0: buf})` | `count` shapes placed by the vertex shader from `gl_InstanceID` / `gl_VertexID` |
| `compute(program, (gx, gy, gz), uniforms, buffers, images={0: (tex, 'rw')})` | a compute dispatch |
| `bloom(weights, scale)` then `.run(texture)` | the scene's own glow of any picture |
| `rng` | a seeded `random.Random`: use it, never the global one |
| `showing` | this showing's own moment in seconds, which the show picks at random for every showing (`show.moment`); `None` off-screen |
| `glass`, `placed` | where the picture is in the room: the monitor's picture as the PC's room table has it (`room.Screen`: `at(u, v)`, `middle`, `right`, `up`, `out`, `size`, `radius`), in the frame and the millimetres the lights' places have; `placed` is `False` on a PC whose table has no monitor, where `glass` is a stand-in (flat, 900 mm across, `engine.stand_in`) and a scene draws the same way |
| `room(**more)` | the uniforms of `lib/room.glsl`, for a shader that asks where a pixel is in the room |

A scene whose bright things move slowly starts that motion at `kit.showing`, so that
showing after showing their light falls on other pixels (firefly's sky and moon).
With `None` (the tests, the off-screen tools) it starts at its one
fixed start, so a picture so many seconds in is the same picture every run. The scene
is only told the moment: a clock could say it one day instead of chance.

A uniform's value picks its type: `int`, `float`, a tuple of 2–4 floats, a texture /
target / pair (bound as a sampler), or `('3fv', [..])`, `('1fv', [..])`, `('mat4', [..])`
for arrays. Blends: `'add'`, `'alpha'`, `'premul'`, `'screen'`, `'max'`, `'min'`.

**Shaders** are GLSL 4.60 core. Do not write `#version`. `#include "lib/noise.glsl"`
pastes a file from the scene's folder or from `orchestratorgb/screensaver/glsl/`:

- `lib/hash.glsl`: `hash11/12/13/22/33`, `hash1u/2u/3u`, `pcg`
- `lib/noise.glsl`: `vnoise`, `gnoise` (2D, 3D), `snoise`, `fbm(p, octaves, gain)`, `curl(p, t)`, `cells`
- `lib/color.glsl`: `rgb8`, `p3rgb8`, `fromP3`, `luma`, `mixOklab`, `blackbody(kelvin)`, `ramp4`
- `lib/shape.glsl`: `edge`, `stroke`, `sdCircle/Segment/Box`, `smin/smax`, `glow`, `glowCut`, `rot`
- `lib/room.glsl`: `roomAt(uv)`, where a point of the picture is in the room (millimetres,
  the room table's frame), along the glass's curve where it is bent. Its uniforms are
  `kit.room()`: `kit.draw(program, target, kit.room(**frame.uniforms()))`

**One thing with the lights.** A theme whose lights are painted by where they are
(`orchestratorgb/themes/room.py`, [THEMES.md](THEMES.md)) can put the same thing on the
glass: the same function of place and show time, asked in the shader for each pixel's
place (`roomAt`) at the frame's moment (`frame.turn`). The starter a PC's own theme is
made from does it with one wave (`tools/theme_starter/`: `field.py` holds the wave,
`look.py` and `screensaver/` both ask it), to show the wiring. Whether a theme's scene
joins its lights, and when, is that theme's own: the wallpaper shows only when it is
started, so the scene is whole without the lights and the lights without it
([THEMES.md](THEMES.md), "Every part stands by itself").

A GL call the table in `gl.py` lacks can be added from the scene's own module:
`G._GL.setdefault('glFoo', (None, [C.c_uint]))`, then `G.gl.glFoo(...)`.

### Light and colour

- Scenes draw **linear light**. `1.0` is the desktop's white (203 nits). The monitor
  shows up to `uHeadroom` times that, about **3 times** (604 nits) on the monitor the
  scenes are made for: the screen's real highlights. Above it the encode bends gently
  instead of clipping.
- **Black is 0 and is truly black** on an OLED. A value of 0.001 is already visible
  in a dark room. The darks are where the picture's quality shows.
- Colours use sRGB primaries, but the monitor shows more: write the vivid ones with
  `p3rgb8(r, g, b)` / `fromP3(c)`. `rgb8()` gives exactly the sRGB colour.
- An OLED dims the whole picture when much of it is bright. Keep the mean brightness
  low (the tools print it; under about 0.1 of white is safe) and the highlights small.
- Nothing bright may sit still for minutes (burn-in): no fixed horizon line of
  light, no logo, no frame. Nor may it come back to the same pixels every showing:
  a slow motion that dwells at its turns, or starts at the same point every time,
  lays its light on the same pixels again and again. Firefly's sky turns at an even
  pace from where `kit.showing` puts it (and the moon stands a little to one side or
  the other of its path): the moon's worst pixel takes about 2.0 minutes at white in a
  half-hour showing, on average, where a sky turning on a sine from the same start
  gave it 6.9 minutes, every showing.

### Time, size and speed

- Everything is **dt-based**: a scene looks the same stepped at 165 or 60 frames a
  second. Feedback fades use `exp2(-uDt / half_life)`. Light added into something
  that accumulates is scaled by `uDt`.
- Measure in **picture heights**, never pixels (`p = (uv - 0.5) * vec2(uRes.x / uRes.y, 1.0)`),
  so a 2560 × 1080 preview is the same picture as the full 5120 × 2160.
- It must run for hours and never loop visibly. A 32-bit float holds `uTime` only to
  a quarter of a millisecond after an hour: use `uTime` for slow drifts, and keep
  fast motion in state stepped by `dt` (or pass wrapped phases computed in Python).
  A wrapped phase suits only what repeats where it wraps (a sine of whole turns).
  Noise moved along does not repeat, and jumps where its phase wraps: move it by `uTime`
  if it is slow, or hand it over as whole cells of the noise, kept as integers, and
  the rest, which stays exact for years of running (ember's `pattern_travel`).
  What grows for as long as the scene runs, each thing at its own pace, can be worked
  in double precision in the shader instead: firefly's motes are handed the time as
  its whole seconds and the part of a second (`clock()`), and keep only what is left
  over of each turn and each width they have come.
- A pace that changes as a thing goes is summed over the time, never multiplied by
  it: the pace of the moment times the time swings the thing to and fro, wider the
  longer the scene runs. A flip on the monitor shows only the first minutes: work out
  a late moment's speed too.
- **Budget: a median of 4.5 ms per frame at 5120 × 2160**, and 99 % of frames under
  5.6 ms (`bench` says OK or TOO SLOW). The frame has 6.06 ms; a late frame is a
  visible stutter. Draw soft things (haze, glow, smoke) into `target(scale=0.5)` or
  `0.25` and sharp things at full size: soft things lose nothing.

## Looking and measuring (off-screen)

```bash
python3 -m orchestratorgb.screensaver shots ember --at 2,10,30 --out DIR          # 2560x1080 stills + a sheet
python3 -m orchestratorgb.screensaver shots ember --at 30 --size full --crop 2000,900,1280,720 --out DIR   # real pixels, 1:1
python3 -m orchestratorgb.screensaver shots ember --at 30 --view sdr,zones --out DIR
python3 -m orchestratorgb.screensaver strip ember --at 30 --out DIR                # consecutive frames + a long exposure
python3 -m orchestratorgb.screensaver bench ember                                  # ms per frame at 5120x2160
```

- A scene always starts at `t = 0` and is stepped frame by frame, as on screen.
  `--step-hz 30` reaches a late moment quickly (also a test of dt-independence).
  The tools give the scene no showing's moment, so it starts at its one fixed start;
  `--showing SECONDS` starts it as a showing given that moment would.
  The show time of each frame is the scene's own time; `--show SECONDS` is the show
  time as the scene starts. The glass is this PC's own where its room table has the
  monitor, else the stand-in.
- `sdr` previews roll the highlights off toward white, as an SDR screen would: the
  real screen shows them about three times brighter than the preview's white, on true
  black. `zones` shows brightness bands: black (under 0.002), dark blue (to 0.05),
  teal (to 0.25), green (to white), yellow (to 2), orange (to the limit), magenta
  (at the limit). `clip` cuts everything above white.
- Each shot prints the mean brightness, how much of the picture is above white and
  near the limit, and the brightest value.
- These never touch the monitor. `show` does: it takes over the screen.
  They draw on the monitor's own card, beside the desktop (`--card auto`), and never
  beside the screen saver: started while it shows, they wait for it to end and say so,
  and "What holds for whoever changes it", above, has the rest and why.
- Hand the card its work in short pieces (`ctx.flush()` between the stages of a
  bake): the driver resets the card under a job longer than about two seconds. A
  three-second bake handed over in one piece on the monitor's card lost its drawing
  context; a bake hands over each stage by itself (`mark` in ember), which also gives
  the desktop its turn in between.
- One tool draws on a card at a time; a second one waits its turn, so a timing is
  never spoilt by another picture being drawn beside it.
- `--set name=value,name=value` runs a scene with a named switch other than as it
  runs (`kit.opt('name', default)` in the scene): `bench ember --set risers=0`
  says what the rising sparks cost. The screen saver itself always runs the defaults.
  A name the scene does not read is refused, with the names it did read: a name taken
  unread would have the bench time the whole scene.
- `bench` measures seconds 3 to 7 of a scene. A scene whose work comes in bursts
  is measured at its busiest moment too: `--warm 40 --seconds 10`.

## Reworking a scene

```bash
python3 -m orchestratorgb.screensaver shots firefly_next --at 10,30 --out DIR     # the reworked scene, off-screen
python3 -m orchestratorgb.screensaver bench firefly_next
python3 -m orchestratorgb.screensaver show --scene firefly --compare              # on the monitor: keys 1 and 2
```

A scene is reworked in a folder beside it, `themes/<name>/screensaver_next/`, so the deck's key
keeps showing the one in use. `show --compare` builds both and the keys
**1** (as it runs) and **2** (reworked) flip between them without a restart, and so
does a **left click** (it needs no keyboard focus, which the desktop does not always
give a show started from a terminal); the one not showing stands still. That flip, on the real monitor, is the test: the reworked
scene must be plainly richer from the chair without being told where to look: a look
the owner cannot tell from the old one goes back to the old one. When
the rework is taken, the `_next` folder replaces the scene's own. The tests draw a
`_next` scene like any other while it exists. A `_next`
folder nobody flips is never seen, since the deck's key shows only the scene's own.

When a reworked scene is taken, what is made from it is made again: the drawn
monitor's copy of it on the 3D page ([VIEWER.md](VIEWER.md), "The drawn monitor's glass and
socket") and, for firefly, the cooler screen's moon ([VIEWER.md](VIEWER.md), "The drawn
cooler's screen").

What "better" means here is not cleaner pixels: a round of many samples per pixel and
finer baked pictures, measured against a slow reference, once gave versions that
could not be told from the old ones. Every pixel already
gets its own colour at full size, so there is nothing left to win in sharpness or
precision. Better is **more in the picture**: more and finer things,
more real light between them, more movement, until the card's time is used. So no
supersampling or precision work: add things the eye sees from the chair, up to the
budget `bench` checks.
