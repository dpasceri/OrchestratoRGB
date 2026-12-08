// The embers. Each is drawn as a short streak from where it was a moment ago to where it
// is now, so a fast one is a streak and a slow one a point.
//
// Where an ember is comes from its place in the flock: the flock is a thin sheet of embers
// in three dimensions, folding, curling and tumbling, seen from the front (where the sheet
// turns edge-on the embers crowd into bright bands, where it faces you they spread into a
// veil: the way a murmuration's dark bands come about), and waves of agitation run through
// it, bunching the embers into bands that travel. A few loose embers fly their own loops
// round it.
// In the roar's clip (uU >= 0) each is drawn into the knot, bursts out of it at uWind, hangs,
// and is gathered back to its place in the flock by uEnd.
#include "common.glsl"
uniform float uS;           // the flock's own time, s (0 .. uP)
uniform float uS0;          // ... a streak's length before
uniform float uU;           // s into the roar's clip; below 0: the loop
uniform float uU0;          // ... a streak's length before
uniform float uP;           // the loop, s
uniform float uWind;        // s into the clip that the knot bursts
uniform float uEnd;         // s into the clip that every ember is back in the flock
uniform float uWidth;       // an ember's half width in focus, picture units (the picture is -1..1)
uniform float uFocus;       // the depth in focus
uniform float uDof;         // how much wider an ember grows for each unit of depth out of focus
uniform float uKnot;        // the knot's radius
uniform float uGain;        // how bright one ember is
out vec2 vLocal;            // where in the streak, in half widths
out float vHalf;            // the streak's half length, in half widths
out float vHeat;
out float vGain;
out float vSharp;           // 1 in focus, toward 0 far out of it

mat3 rotX(float a) { float c = cos(a), s = sin(a); return mat3(1, 0, 0, 0, c, s, 0, -s, c); }
mat3 rotY(float a) { float c = cos(a), s = sin(a); return mat3(c, 0, -s, 0, 1, 0, s, 0, c); }
mat3 rotZ(float a) { float c = cos(a), s = sin(a); return mat3(c, s, 0, -s, c, 0, 0, 0, 1); }
float smoother(float x) { x = clamp(x, 0.0, 1.0); return x * x * x * (x * (x * 6.0 - 15.0) + 10.0); }
float rnd(uint id, uint k) { return hash1u(id * 7919u + k * 104729u + 13u); }

// the flock at its own time t: an ember's place h (x, y in a disc, z through the slab)
vec3 flockAt(vec3 h, float t) {
    float s = t / uP;
    float a = TAU * s;
    vec3 q = vec3(h.x * 0.90, h.y * 0.54, h.z * 0.035);
    // waves of agitation run through the flock: where one passes the embers crowd into a band
    q.x += 0.11 * sin(5.5 * q.x - 3.0 * a + 0.4);
    q.y += 0.07 * sin(7.0 * q.y + 3.0 * q.x - 4.0 * a + 1.0);
    // the sheet folds and curls
    q.z += 0.38 * sin(2.6 * q.x + 2.0 * a) + 0.26 * sin(3.2 * q.y - a + 0.7) + 0.45 * q.x * q.x * sin(a + 1.3)
         + 0.20 * sin(4.2 * q.x - 3.0 * a + 0.9) + 0.12 * sin(5.0 * q.y + 2.0 * q.x + 4.0 * a);
    vec3 wq = q * 1.3;
    q += 0.18 * vec3(pnoise(vec3(wq.xy + 3.1, s * 2.0), ivec3(0, 0, 2)),
                     pnoise(vec3(wq.yz + 11.7, s * 2.0), ivec3(0, 0, 2)),
                     pnoise(vec3(wq.zx + 23.9, s * 2.0), ivec3(0, 0, 2)));
    q = rotZ(0.5 * sin(a + 0.4) + a) * rotX(1.1 * sin(a + 2.1) + 0.25 * sin(3.0 * a)) * rotY(1.0 * sin(2.0 * a + 0.3)) * q;
    q.xy += vec2(0.10 * sin(a + 0.3), 0.08 * sin(2.0 * a + 1.1) + 0.04);
    return q;
}

// a loose ember: its own loop round the flock, a whole number of turns a loop
vec3 looseAt(uint id, float t) {
    float a = TAU * t / uP;
    float n1 = 1.0 + floor(3.0 * rnd(id, 20u)), n2 = 1.0 + floor(2.0 * rnd(id, 21u));
    float p1 = TAU * rnd(id, 22u), p2 = TAU * rnd(id, 23u);
    float rx = 0.28 + 0.30 * rnd(id, 24u), ry = 0.22 + 0.28 * rnd(id, 25u);
    return vec3(rx * sin(n1 * a + p1), ry * sin(n2 * a + p2) + 0.05, 0.5 * sin(n1 * a + p2));
}

struct Ember { vec3 at; float heat; float gain; float soft; };     // soft: how much further out of focus than its depth makes it

Ember emberAt(uint id, float t, float u) {
    vec3 r = hash3u(id * 2654435761u + 977u);
    bool loose = rnd(id, 9u) < 0.015;
    float rad = pow(r.x, 0.55), ang = TAU * r.y;
    vec3 h = vec3(rad * cos(ang), rad * sin(ang), 2.0 * r.z - 1.0);
    vec3 calm = loose ? looseAt(id, t) : flockAt(h, t);
    float n = floor((1.0 + 3.0 * rnd(id, 1u)) * uP);             // a whole number of flickers a loop
    float flick = 0.5 + 0.5 * sin(TAU * n * t / uP + TAU * rnd(id, 2u));
    Ember e;
    e.at = calm;
    e.soft = 0.0;
    e.heat = 0.72 + 0.30 * rnd(id, 3u) + 0.10 * flick;
    e.gain = uGain * (0.35 + 0.80 * rnd(id, 4u)) * (0.55 + 0.45 * flick) * (loose ? 1.3 : 1.0);
    if (u < 0.0) return e;
    // its place in the knot: anywhere in a ball (seen from the front, thickest in the middle), spinning ever faster
    float ka = TAU * rnd(id, 5u), kz = 2.0 * rnd(id, 6u) - 1.0;
    vec3 dir = vec3(sqrt(1.0 - kz * kz) * cos(ka), sqrt(1.0 - kz * kz) * sin(ka), kz);
    float spin = 1.4 * min(u, uWind) + 0.45 * min(u, uWind) * min(u, uWind);
    vec3 knot = rotZ(spin) * (dir * uKnot * pow(0.05 + 0.95 * rnd(id, 7u), 1.0 / 3.0));
    if (u < uWind) {
        float from = 0.85 * rnd(id, 8u);
        float w = smoother((u - from) / (uWind - 0.12 - from));
        vec3 drawn = rotZ(2.4 * w * w) * calm;                   // swept round as it is drawn in
        e.at = mix(drawn, knot, w);
        e.heat += 0.14 * w;
        e.gain *= 1.0 - 0.70 * w;
        return e;
    }
    // the burst: out along its line from the knot, fast, then hanging and rising
    float tau = u - uWind;
    float speed = 0.50 + 1.00 * rnd(id, 10u);                     // the faster half are flung out past the rim
    float out_ = 1.25 * speed * (1.0 - exp(-tau / 0.36));
    vec3 line = normalize(dir + 0.25 * vec3(rnd(id, 11u), rnd(id, 12u), rnd(id, 13u)) - 0.125);
    vec3 flung = knot + line * vec3(1.0, 1.0, 0.45) * out_;            // flung mostly across the screen, less toward you
    flung.y += 0.07 * tau;
    flung = rotZ(0.3 * (1.0 - exp(-tau / 1.2))) * flung;
    float g0 = uWind + 1.5 + 0.9 * rnd(id, 14u), g1 = uEnd - 0.35 - 0.6 * rnd(id, 15u);
    float g = smoother((u - g0) / (g1 - g0));
    vec3 back = rotZ(-1.2 * (1.0 - g) * (1.0 - g)) * calm;
    e.at = mix(flung, back, g);
    // flung out, it cools as it hangs, dimmer and redder, and drifts out of focus; a third of
    // them hang on bright and sharp until they set off back; gathered back, each glows again
    // and settles into focus as it arrives
    bool bright = rnd(id, 30u) < 0.33;
    float cool = (bright ? 0.15 : 1.0) * (1.0 - exp(-tau / 1.6));
    float lit = g * g * g;
    e.heat += (0.08 * exp(-tau / 0.5) - 0.20 * cool) * (1.0 - lit);
    e.gain *= mix(1.0 + 0.3 * exp(-tau / 0.5) - 0.60 * exp(-tau / 0.12) - 0.50 * cool, 1.0, lit);
    e.soft = 0.45 * (1.0 - lit) * smoother((tau - 0.6) / 1.2) * (bright ? smoother((u - g0) / 0.6) : 1.0);
    return e;
}

vec2 seen(vec3 p) { return p.xy / max(0.25, 1.0 - 0.30 * p.z); }    // a little nearer, a little larger

void main() {
    uint id = uint(gl_InstanceID);
    Ember now = emberAt(id, uS, uU);
    Ember was = emberAt(id, uS0, uU0);
    vec2 b = seen(now.at), a = seen(was.at);
    float near = 1.0 / max(0.25, 1.0 - 0.30 * now.at.z);
    vec2 d = b - a;
    float len = length(d);
    vec2 along_ = len > 1e-6 ? d / len : vec2(1.0, 0.0);
    vec2 across_ = vec2(-along_.y, along_.x);
    float w0 = uWidth * (0.6 + 0.8 * rnd(id, 16u)) * near;
    float w = w0 + uDof * (abs(now.at.z - uFocus) * (1.0 + 1.5 * now.soft) + 0.10 * now.soft);
    vSharp = w0 / w;
    float half_len = 0.5 * len;
    vec2 c = vec2((gl_VertexID & 1) == 0 ? -1.0 : 1.0, (gl_VertexID & 2) == 0 ? -1.0 : 1.0);
    float along = half_len + 3.0 * w, across = 3.0 * w;
    gl_Position = vec4(0.5 * (a + b) + along_ * c.x * along + across_ * c.y * across, 0.0, 1.0);
    vLocal = c * vec2(along, across) / w;
    vHalf = half_len / w;
    float depth = clamp(0.5 + 0.5 * now.at.z, 0.0, 1.0);
    vHeat = now.heat - 0.08 * (1.0 - depth);
    // only the round is ever seen: an ember out in the corners is not drawn (it would cost the JPEG for nothing)
    vGain = now.gain * (0.6 + 0.5 * depth) * vSharp * vSharp * (1.0 - smoothstep(1.0, 1.08, length(b)));
}
