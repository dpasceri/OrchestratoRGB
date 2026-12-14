/**
 * THEME's wallpaper on the drawn monitor of the 3D page: a copy of the theme's own screen saver
 * scene (screensaver/), turned all the way down, which the page shows on the monitor's glass
 * while the real screen saver plays the theme. Without this file the glass shows a plain glow
 * during the theme.
 *
 * THE STARTER: a copy of the starter's wallpaper (screensaver/: the dark blue field with its
 * haze and one slow lamp, the room's wave crossing it as a broad band, the warm motes drifting on
 * a flow with short trails). Port your own scene over all of it.
 *
 * The agreement. orchestratorgb/page/case-screen.js draws it, docs/VIEWER.md ("The drawn
 * monitor's glass and socket") says how the page takes it, and the project's three
 * (orchestratorgb/page/case-screen-ember.js, -beads.js, -firefly.js) are copies written to it:
 * - This file is one module that exports one thing, SCENE: {glsl, uniforms}. `glsl` is GLSL ES
 *   3.00 that defines `vec3 scene(vec2 uv)`: the light at a point of the picture, uv from its
 *   bottom left corner (0..1). `uniforms(T)`, only where it is needed, gives {uName: {value}}
 *   once, for small data textures (T is three.js). Its name is the theme's, whatever it says.
 * - It may read uTime (seconds since the copy began to show), uRes (the picture's size in
 *   pixels) and uAspect (its width over its height, 2.370), which are declared for it. It
 *   measures in picture heights, never pixels: vec2 p = (uv - 0.5) * vec2(uAspect, 1.0).
 * - Its light is the real scene's own measure: linear, sRGB primaries, 1.0 the desktop's white,
 *   highlights up to about 3 (the glass rolls them off as the screen saver's SDR preview does).
 * - It is one stateless function of the point and the time: no picture remembers another, so the
 *   same time is the same picture. Its clock starts when the copy begins to show: it is not the
 *   lights' clock, and need not be in step with them or with the real wallpaper.
 * - It is the real scene turned all the way down, not a look-alike: ported from the scene's own
 *   shaders, with the same layout, colours and motion laws and far fewer things, so that the
 *   drawn monitor shows at once which wallpaper plays. It is drawn 384 x 162, at most 30 times a
 *   second, and enlarged through a soft filter, so it is smooth and never blocky: what is finer
 *   than the picture holds is drawn coarser, not dropped into specks.
 * - It is drawn on phones and iPads in Home Assistant and must never load one: one picture costs
 *   at most twice what the costliest of the project's three copies costs, measured beside it
 *   (python3 tools/theme.py check NAME monitor).
 * - Nothing but the module and its export: no import, no DOM, network, storage, timers, clock or
 *   dice. Its numbers may be worked out in plain JavaScript as the module loads, as the project's
 *   copies work out their colour tables.
 * - Its top says what the copy keeps of the scene and what it drops, as the project's three say.
 *
 * Kept, with the scene's own numbers (field.frag, mote.vert, mote.frag, fade.frag, field.py): the
 * field's colour and its three terms (the haze, the broad band of the wave, the lamp's light,
 * each weighted as there); the lamp's path; the wave's period (WAVE_S) and length (WAVE_MM), laid
 * across the glass; the motes' warm colour at the monitor's headroom, their sizes, their slow
 * flow and bob, their glint, and their trails fading by half every 0.35 s.
 *
 * Dropped (at this setting): the haze's two finer layers; the flow's curl noise, for a few slow
 * sines of the same reach and pace; the wave's true place in the room (the band runs across the
 * glass); 256 of the 400 motes (one stands in each cell of an 18 x 8 grid); a trail is three
 * looks back along the mote's path, not every frame's light; and a mote is drawn about twice its
 * size, which the picture could not hold.
 */

// A colour written as the scene writes it, p3rgb8 (lib/color.glsl): 0..255 Display-P3, as a GLSL vec3 in the working space.
const decode = v => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
function p3rgb8(r, g, b) {
  const [R, G, B] = [r, g, b].map(decode);
  return `vec3(${[1.2249 * R - 0.2247 * G, -0.0420 * R + 1.0419 * G, -0.0197 * R - 0.0786 * G + 1.0979 * B].map(v => v.toFixed(5)).join(', ')})`;
}

const GLSL = `
const float TAU = 6.2831853;
const float WAVE_S = 9.0, WAVE_MM = 900.0;      // field.py: the wave crosses its own length in WAVE_S seconds
const float GLASS_MM = 388.0, ALONG = 0.79;     // the glass's height in mm, and how much of the wave's way runs across it
const vec3 FIELD = ${p3rgb8(20, 60, 160)};
const vec3 WARM = ${p3rgb8(255, 170, 60)} * (0.6 * 3.0);   // mote.frag, at the monitor's headroom of about 3
const vec2 GRID = vec2(18.0, 8.0);              // one mote in each cell

uint pcg(uint v) { uint s = v * 747796405u + 2891336453u; uint w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u; return (w >> 22u) ^ w; }
float hash(vec2 i) { uvec2 q = uvec2(ivec2(i) + 4096); return float(pcg(q.x * 1973u + pcg(q.y))) * (1.0 / 4294967296.0); }
float vnoise(vec2 p) {                          // value noise, 0..1, as lib/noise.glsl's
  vec2 i = floor(p), f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}

// Where mote (cell, its own numbers h) is at time t: its home carried along a slow flow, and a bob.
vec2 mote(vec2 home, vec4 h, float t) {
  float ph = h.w;
  vec2 flow = vec2(sin(0.21 * t + 6.0 * ph + 1.7 * home.y) + 0.5 * sin(0.13 * t + 9.0 * ph),
                   cos(0.17 * t + 5.0 * ph + 1.9 * home.x) + 0.5 * cos(0.11 * t + 7.0 * ph));
  return home + 0.055 * flow + vec2(0.0, 0.03 * sin(t * 0.3 + ph * TAU));
}

vec3 scene(vec2 uv) {
  vec2 p = (uv - 0.5) * vec2(uAspect, 1.0);
  float t = uTime;
  // the field: its haze, the broad band where the room's wave is high, and the slow lamp
  float haze = 0.62 * vnoise(p * 1.4 * 2.0 + vec2(0.0, t * 0.05 * 2.0)) + 0.38 * vnoise(p * 1.4 * 4.0 - vec2(t * 0.05 * 3.0, 0.0));
  vec2 lamp = vec2(0.9 * sin(t * 0.11), 0.25 * sin(t * 0.07));
  float light = 0.05 / (0.02 + dot(p - lamp, p - lamp));
  float swell = 0.5 + 0.5 * sin(TAU * (t / WAVE_S - p.x * GLASS_MM * ALONG / WAVE_MM));
  vec3 c = FIELD * (0.02 * haze * haze * (0.3 + 1.7 * swell) + 0.03 * swell * swell * (0.35 + 0.65 * haze) + 0.004 * light * haze);
  // the motes: each pixel looks at the motes of its own cell and the eight round it
  vec2 size = vec2(uAspect, 1.0) / GRID, cell = floor((p + 0.5 * vec2(uAspect, 1.0)) / size);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 at = cell + vec2(x, y);
    if (at.x < 0.0 || at.y < 0.0 || at.x >= GRID.x || at.y >= GRID.y) continue;
    vec4 h = vec4(hash(at), hash(at + 101.0), hash(at + 211.0), hash(at + 307.0));
    vec2 home = (at + 0.15 + 0.7 * h.xy) * size - 0.5 * vec2(uAspect, 1.0);
    float radius = 0.008 * (0.5 + 1.1 * h.z);   // the scene's 0.004 heights, twice over
    float glint = 0.5 + 0.5 * sin(t * (0.6 + h.w) + h.w * 40.0);
    for (int k = 0; k < 3; k++) {               // its trail: three looks back along its path
      float age = 0.12 * float(k);
      float d = length(p - mote(home, h, t - age)) / radius;
      float core = smoothstep(1.0, 0.0, d);
      c += WARM * (core * core * glint * glint * 1.2 * exp2(-age / 0.35));
    }
  }
  return c;
}`;

export const SCENE = {name: 'THEME', glsl: GLSL};
