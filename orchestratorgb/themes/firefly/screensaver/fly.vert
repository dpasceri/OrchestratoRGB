// A firefly as the lens sees it. Far ones are points; near ones, closer than the
// lens holds sharp, open into soft discs with the same light spread thinner.
// After the fireflies, in the same draw, come the motes of the night air: seeds and
// midges drifting on the breeze, too small to see until one turns in the moon's
// light or a firefly flashes beside it. They are points like the far fireflies and
// are hidden by the same grass (fly.frag).
#include "lib/hash.glsl"
#include "world.glsl"
#include "flies.glsl"
uniform vec2 uRes;
uniform int uCount;              // how many of this draw are fireflies; the rest are motes
uniform vec2 uClock;             // the scene's time: its whole seconds, and the part of a second (clock() in __init__.py)
uniform vec4 uMote;              // x: how brightly a mote takes a firefly's light, y: the moon's (already times the night),
                                 // z: its size (m), w: metres a second the air carries it
uniform sampler2D uLight0;       // the fireflies' light, a channel per slab of depth (splat.vert)
uniform sampler2D uLight1;
uniform sampler2D uLight2;
uniform float uZ[NL + 1];
uniform vec4 uLens;              // x: how fast near ones open into discs, y: beyond this (m) they are points,
                                 // z: a point's radius (picture heights), w: the radius of its glare
uniform vec2 uDisc;              // an out-of-focus disc: its brightness when its radius is y (picture heights); bigger ones are fainter
uniform vec4 uShine;             // x: a point's peak at the distance y (m), z: how fast they dim with distance, w: seconds of trail
out vec2 vAt;                    // from the firefly, picture heights
out vec2 vTail;                  // where it was a moment ago, from where it is
flat out vec4 vShape;            // x: disc radius, y: point radius, z: peak, w: glare peak
flat out vec3 vDepth;            // x: the slab it is in, y: how far through that slab, z: metres away
flat out vec2 vCentre;
flat out float vWarm;            // each one's own shade: 0 the greenest .. 1 the most yellow
flat out vec4 vMote;             // a mote's own colour (a: 1), for a firefly a: 0

// The motes keep time in double precision. A float holds a time of hours only to a few milliseconds, and the
// way a mote has come grows for as long as the scene runs: in a float its place would go in steps of a pixel
// and more. So the time is put back together from its two parts, and of each angle and each way across only
// the part of a turn or of a width left over is taken back into a float.
const float SPAN = 0.53 * ASPECT / FOCAL;    // half the width a mote crosses, for each metre it is away
const float SWAY = 0.4;                      // metres its depth sways to and fro
double clock() { return double(uClock.x) + double(uClock.y); }
float turned(double t, float rate) { return 6.2831853 * float(fract(t * double(rate / 6.2831853))); }   // `rate` radians a second, t in: 0 .. a turn

// How far across a mote has come, in widths of the span it crosses: the air carries it `pace` metres a second,
// and the span is wider the farther off it is, while its depth sways (z = depth + SWAY sin(rate t + start)).
// So the way is pace / (2 SPAN z) summed over the time, here worked out whole: a part that grows evenly, and a
// little that sways with the depth (the sum of 1 / (a + b sin u) over u is (u + 2 atan(r cos u, 1 + r sin u)) / c,
// with c = sqrt(a² - b²) and r = b / (a + c)). Not the pace times the time over the span's width at the
// moment: the sway swings that to and fro ever wider, and half an hour in the nearest tenth would run at
// eight times their pace (the median), half of them backwards.
float across(double t, float depth, float pace, float rate, float start) {
    float c = sqrt(depth * depth - SWAY * SWAY), r = SWAY / (depth + c), u = turned(t, rate) + start;
    float even = float(fract(t * double(pace / (2.0 * SPAN * c))));
    float bend = atan(r * cos(u), 1.0 + r * sin(u)) - atan(r * cos(start), 1.0 + r * sin(start));
    return even + pace / (SPAN * rate * c) * bend;
}

void mote(uint id) {
    vec3 h = hash3u(id * 7u + 13u), g = hash3u(id * 13u + 71u);
    double t = clock();
    float depth = mix(7.5, 72.0, h.y), rate = 0.23 * (0.5 + g.z), start = 6.2832 * g.x;
    float z = depth + SWAY * sin(turned(t, rate) + start);
    float halfw = SPAN * z;
    // carried across by the air, and back in at the other side out of sight; bobbing as it goes
    float x = (fract(h.x + across(t, depth, uMote.w * (0.5 + g.x), rate, start)) * 2.0 - 1.0) * halfw;
    float up = 0.25 + 2.6 * h.z * h.z + 0.22 * sin(turned(t, 0.3 + 0.5 * g.y) + 6.2832 * g.z);
    vec3 w = vec3(x, ground(x, z) + up, z);
    vec2 c = project(w), suv = c / vec2(ASPECT, 1.0) + 0.5;
    int k = 0;
    while (k < NL - 1 && z >= uZ[k + 1]) k++;
    vec4 l = k < 4 ? textureLod(uLight0, suv, 0.0) : k < 8 ? textureLod(uLight1, suv, 0.0) : textureLod(uLight2, suv, 0.0);
    float lit = l[k & 3];
    float turn = 0.5 + 0.5 * sin(turned(t, 0.7 + 2.0 * g.y) + 6.2832 * h.x);   // it turns: now and then it catches the moon
    turn *= turn; turn *= turn;
    float mine = uMote.x * lit * (0.35 + 0.65 * g.z), moon = uMote.y * turn;
    float size = uMote.z * (0.6 + 0.8 * g.x) * FOCAL / z, point = max(size, 0.7 / uRes.y);
    float peak = (mine + moon) * size * size / (point * point);
    if (peak < 0.0015) { gl_Position = vec4(3.0, 3.0, 3.0, 1.0); return; }
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    vAt = corner * (2.6 * point + 1.0 / uRes.y); vTail = vec2(0.0); vCentre = c; vWarm = 0.0;
    vShape = vec4(0.0, point, peak, 0.0);
    vDepth = vec3(float(k), (z - uZ[k]) / (uZ[k + 1] - uZ[k]), z);
    vMote = vec4((p3(LEAF_P3) * mine + vec3(0.62, 0.78, 1.0) * moon) / max(mine + moon, 1e-6), 1.0);
    gl_Position = vec4((c + vAt) / vec2(ASPECT, 1.0) * 2.0, 0.0, 1.0);
}

void main() {
    if (gl_InstanceID >= uCount) { mote(uint(gl_InstanceID - uCount)); return; }
    vMote = vec4(0.0);
    Fly f = flies[gl_InstanceID];
    float glow = f.lamp.w * f.more.w;
    vec3 w = flyWorld(f);
    if (glow < 0.002 || w.z < 0.9) { gl_Position = vec4(3.0, 3.0, 3.0, 1.0); return; }
    vec2 c = project(w);
    float aspect = uRes.x / uRes.y;
    float disc = uLens.x * max(0.0, 1.0 / w.z - 1.0 / uLens.y);
    float point = max(uLens.z, 0.8 / uRes.y);                        // never smaller than a pixel can hold steady
    float r = sqrt(disc * disc + point * point);
    float flux = glow * pow(uShine.y / w.z, uShine.z);
    // the bare law thins a disc's light by its area; a lens that has let a point burn out keeps more: no
    // point is brighter than a disc its size would be
    float peak = min(uShine.x * flux * uLens.z * uLens.z / (r * r), uDisc.x * sqrt(uDisc.y / r) * glow);
    float glare = uShine.x * flux * 0.012 * min(1.0, uLens.z / r * 1.5);     // glare is a point's: a disc has none
    vec2 before = project(w - f.vel.xyz * uShine.w) - c;
    before *= clamp(2.0 * point / r, 0.0, 1.0);                       // a disc does not smear
    float reach = r * 1.25 + uLens.w * 5.0 * sqrt(clamp(glare * 12.0, 0.05, 1.0)) + 2.0 / uRes.y;
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    vec2 lo = min(vec2(0.0), before) - reach, hi = max(vec2(0.0), before) + reach;
    vec2 at = mix(lo, hi, corner * 0.5 + 0.5);
    vAt = at; vTail = before; vCentre = c;
    vWarm = f.home.w > 0.5 && f.home.w < 1.5 ? 0.0 : fract(f.more.y * 13.7);      // the ones in the grass are the greenest
    vShape = vec4(disc, point, peak, glare);
    int k = 0;
    while (k < NL && w.z >= uZ[k + 1]) k++;
    float through = k < NL ? (w.z - uZ[k]) / (uZ[k + 1] - uZ[k]) : 1.0;
    if (w.z < uZ[0]) { k = -1; through = 0.0; }
    vDepth = vec3(float(k), through, w.z);
    gl_Position = vec4((c + at) / vec2(aspect, 1.0) * 2.0, 0.0, 1.0);
}
