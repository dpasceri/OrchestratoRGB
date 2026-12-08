// One plant of the live meadow as it stands THIS frame: a ribbon along its midrib,
// which leans as it grew and bends to the wind where it stands (field.frag), each
// plant a moment sooner or later than its neighbours and with a quiver of its own.
// A stalk carries its head at the end of the ribbon. The fireflies' light is read
// where each point of it is (pool.*), so a flash lights the blades beside it.
// Plants come from the farthest to the nearest, so nearer grass covers farther grass.
#include "lib/hash.glsl"
#include "night.glsl"
#include "live.glsl"
layout(std430, binding = 0) readonly buffer Plants { Plant plants[]; };
uniform vec2 uRes;               // the whole picture, in pixels
uniform int uFirst;              // the first plant of this draw
uniform int uSeg;                // pieces its ribbon is drawn in: 2 * (uSeg + 1) vertices (far plants take fewer)
uniform float uLayerTop;         // the live grass's picture runs from the frame's bottom edge up to this uv.y
uniform sampler2D uField;        // the wind over this ground
uniform sampler2D uPool;         // the fireflies' light over it
uniform sampler2D uAir0;         // r high cloud; g b: mist within slabs 5, 6
uniform sampler2D uFront0;       // how much of the swarm is alight, slab by slab (splat.vert)
uniform sampler2D uFront1;
uniform vec4 uQuiver;            // four phases (radians), wrapped by __init__.py
uniform vec2 uMoonUV;            // where the moon is on the picture
uniform float uZ[NL + 1];
uniform vec4 uLiveLook;          // x: how far the wind bends a blade (1 = as far as the slabs lean), y: how much the tips
                                 // quiver, z: how much of a firefly's light the nearest grass gives back, w: dew
uniform vec2 uSheen;             // the moon on the grass: in still air, and how much more per metre of sway
uniform float uSkyGain;
uniform float uMoonGain;
uniform float uMistGain;
uniform float uLiveMoon;         // the moon on a blade here, for 1 on a slab's
uniform vec3 uSwarmGlow;
// The night's light is worked out here, at each point along the plant; live.frag only shapes it across the ribbon.
out float vD;                    // pixels across from the midrib (signed)
out float vHw;                   // the ribbon's true half width here, in pixels
out float vS;                    // 0 at the root .. 1 at the tip
out float vTh;                   // how far it has bent over here (radians from upright)
out vec2 vHead;                  // in a flower's head: x 0 where it starts .. 1 its top, y across in half widths; x < 0: not in one
out vec3 vMoon;                  // the moon on it, as amounts of moonlight: all over; on its lit edge; in the glint where it arcs over
out vec3 vFly;                   // what comes back of the fireflies' light, a passing wave's glow and the sky's
out vec3 vDew;                   // x: the moon in a bead of dew, y: a firefly in it; z: which side the fireflies' light is on (-1 left .. 1 right)
flat out vec3 vAir;              // the mist's own glow in front of it
flat out vec3 vKind;             // x: what it is (live.glsl), y: how near it is (LIVE_Z0 / metres), z: the sign of vD on the moon's side
flat out uint vId;

const vec2 MOON_DIR = vec2(0.55, 0.835);

float th0, th1, thw, cap;
vec2 aDir, wBend, wQuiver;
bool stalk;
// how far from upright the midrib is at s, and which way (a vector on the ground: its length is the angle)
vec2 leanAt(float s) {
    s = min(s, cap);
    return aDir * (th0 + th1 * s * sqrt(s)) + vec2(0.2 * s, 0.0) + wBend * (stalk ? s : sqrt(s)) + wQuiver * (s * s);
}
vec3 dirOf(vec2 lean) {
    float th = length(lean), k = th > 1e-4 ? sin(th) / th : 1.0;
    return vec3(lean.x * k, cos(th), lean.y * k);
}

void main() {
    uint id = uint(gl_InstanceID + uFirst);
    Plant P = plants[id];
    int kind = int(P.kind.x + 0.5);
    vec3 root = P.root.xyz;
    float H = P.root.w, az = P.form.z, w0 = P.form.w, head = P.kind.y;
    th0 = P.form.x; th1 = P.form.y;
    stalk = kind >= 2 && kind <= 7;
    bool headed = kind >= 3 && kind <= 7, broad = kind == 8;

    // the wind where it stands
    vec4 wnd = textureLod(uField, groundUV(root.x - (P.own.z - 0.5) * 0.8, root.z), 0.0);
    float sway = wnd.r * P.own.w;                                          // metres at the tip of a blade half a metre long
    vec2 wDir = normalize(vec2(1.0, 0.45 * wnd.a));
    thw = uLiveLook.x * 3.0 * sway * sqrt(H / 0.5) * (stalk ? 0.75 : broad ? 0.6 : 1.0);
    int qa = int(P.kind.w * 3.999), qb = (qa + 1 + int(P.kind.z * 2.999)) & 3;
    float ph = 6.2832 * P.own.z;
    float quiver = 0.6 * sin(uQuiver[qa] + ph) + 0.4 * sin(uQuiver[qb] + 2.7 * ph);
    float thq = uLiveLook.y * (0.010 + 0.11 * wnd.g + 0.05 * wnd.b) * quiver * (stalk ? 0.6 : 1.0);
    aDir = vec2(cos(az), sin(az));
    wBend = wDir * thw;
    wQuiver = (wDir * 0.5 + vec2(-wDir.y, wDir.x) * (P.kind.z * 2.0 - 1.0)) * thq;

    // where along it this vertex is: a blade evenly; the thatch in half as many pieces; a stalk up to
    // its head, then the head
    int SEG = uSeg, j = gl_VertexID >> 1;
    int stem = SEG - (kind == 2 && SEG >= 8 ? 4 : 2);                       // pieces of a stalk below its head
    float side = float(gl_VertexID & 1) * 2.0 - 1.0;
    float hs = kind == 2 ? 0.80 : headed ? 1.0 - head * (kind == 3 ? 0.70 : kind == 4 ? 2.0 : kind == 5 ? 2.6 : 5.0) / H : 1.0;
    vec3 nod = kind == 7 ? vec3(wDir.x, -0.3, wDir.y) * (0.15 + 0.75 * P.kind.z + 4.0 * sway) : vec3(0.0);   // a reed's plume hangs over, downwind
    cap = headed ? hs : 1.0;                                             // a flower's head is stiff
    float s;
    if (kind == 0) { j = min(j, SEG / 2); s = float(j) / float(SEG / 2); }
    else if (kind == 1 || broad) s = float(j) / float(SEG);
    else if (kind == 2) s = j <= stem ? hs * float(j) / float(stem) : hs + (1.0 - hs) * float(j - stem) / float(SEG - stem);
    else s = j <= stem ? hs * float(j) / float(stem) : j == stem + 1 ? hs : 1.0;
    bool inHead = headed && j > stem;

    // the midrib up to here
    vec3 rel = vec3(0.0);
    int steps = min(j, headed ? stem : SEG);
    float ds = min(s, cap) / float(max(steps, 1));
    for (int q = 0; q < steps; q++) rel += dirOf(leanAt((float(q) + 0.5) * ds)) * ds;
    vec2 lean = leanAt(s);
    vec3 dir = dirOf(lean);
    if (inHead) {                                                           // a head holds itself nearer upright than its stalk
        dir = normalize(mix(dir, vec3(0.0, 1.0, 0.0), kind == 3 ? 0.65 : kind >= 6 ? 0.0 : 0.25) + nod);
        rel += dir * (s - hs);
    }
    vec3 world = root + rel * H;
    vec2 p = project(world);
    vec2 tangent = normalize(vec2(dir.x - world.x / world.z * dir.z, dir.y - (world.y - CAM_H) / world.z * dir.z) + vec2(0.0, 1e-4));
    vec2 normal = vec2(tangent.y, -tangent.x);

    // how wide: a blade is narrow at the sheath, widest a third up, a long taper to the point
    float profile = (0.55 + 0.45 * smoothstep(0.0, 0.3, s)) * pow(max(1.0 - s, 0.0), 0.65);
    float face = mix(0.22, 1.0, abs(aDir.y));                               // a blade leaning sideways is seen edge on
    float halfm = 0.5 * w0 * profile * face;
    vHead = vec2(-1.0, 0.0);
    if (kind == 2) {                                                        // the seed head: a spindle at the top of its stalk
        float u = clamp((s - 0.80) / 0.20, 0.0, 1.0);
        halfm = 0.5 * w0 * (1.0 + 4.2 * pow(sin(3.14159 * pow(u, 0.8)), 0.7) * step(0.80, s)) * (j >= SEG ? 0.0 : 1.0);
        face = 1.0;
    } else if (headed) {
        halfm = inHead ? head : 0.5 * w0;
        face = 1.0;
    } else if (broad) {                                                     // a broad leaf: a stalk's width at the foot, then its blade
        face = mix(0.5, 1.0, abs(aDir.y));
        halfm = 0.5 * w0 * face;                                            // (live.frag cuts its outline out of this)
    }
    float hw = halfm * FOCAL / world.z * uRes.y;                            // pixels
    float geom = max(hw, 0.5) + (inHead ? 1.0 : 0.6);                       // (a pixel whose middle lies farther out is not covered at all)
    if (inHead) vHead = vec2((s - hs) / (1.0 - hs), side * geom / max(hw, 0.5));
    p += normal * side * geom / uRes.y;

    vD = side * geom; vHw = hw; vS = s; vTh = length(lean);
    vKind = vec3(float(kind), LIVE_Z0 / root.z, dot(normal, MOON_DIR) >= 0.0 ? 1.0 : -1.0);
    vId = id;

    // the light it stands in: the fireflies' where this point of it is
    vec4 pool = textureLod(uPool, groundUV(world.x, world.z), 0.0);
    float take = uLiveLook.z * mix(1.0, 1.0 / 0.6, smoothstep(LIVE_Z0, 12.0, root.z));    // (the nearest grass gives less back)
    float lit = max(mix(pool.r, pool.g, clamp((world.y - root.y - 0.1) / 0.5, 0.0, 2.2)), 0.0) * take;
    lit *= 1.0 + 0.25 * max(pool.a / max(pool.g, 1e-4), 0.0);                // from beyond, it comes through the blade
    vec2 suv = project(root + vec3(0.0, 0.5 * H, 0.0)) / vec2(ASPECT, 1.0) + 0.5;
    vec4 f0 = textureLod(uFront0, suv, 0.0), f1 = textureLod(uFront1, suv, 0.0), air0 = textureLod(uAir0, suv, 0.0);
    float wave[8] = float[8](f0.r, f0.g, f0.b, f0.a, f1.r, f1.g, f1.b, f1.a);
    int k = LIVE_K0;
    while (k < LIVE_K1 - 1 && root.z >= uZ[k + 1]) k++;
    float through = clamp((root.z - uZ[k]) / (uZ[k + 1] - uZ[k]), 0.0, 1.0);
    float alight = through < 0.5 ? mix(wave[k - 1], wave[k], 0.5 + through) : mix(wave[k], wave[k + 1], through - 0.5);
    float mist = air0.g * clamp((root.z - uZ[5]) / (uZ[6] - uZ[5]), 0.0, 1.0) + air0.b * clamp((root.z - uZ[6]) / (uZ[7] - uZ[6]), 0.0, 1.0);
    float moonAmt = exp(-1.5 * textureLod(uAir0, uMoonUV, 0.0).r);
    float sheen = uSheen.x + uSheen.y * sway * mix(1.9, 1.2, smoothstep(11.0, 20.0, root.z));
    float fog = exp(-mist), moonK = uMoonGain * moonAmt * fog;
    vec3 back = (flyOn(lit, 1.0) + p3(LEAF_P3) * (uSwarmGlow.y * crest(alight) * mix(0.6, 1.0, smoothstep(LIVE_Z0, 12.0, root.z)))
                 + MOONLIGHT * (0.02 * uMoonGain * moonAmt) + ZENITH * (0.03 * uSkyGain)) * fog;
    vAir = MISTCOL * (uMistGain * (0.4 + 0.6 * moonAmt) * (1.0 - fog));
    vDew = vec3(2.5 * moonK, lit * 6.0 * uFlyGain * fog, pool.b / max(pool.g, 1e-4));
    if (inHead) {                                                           // a flower's head: live.frag knows how it takes them
        vMoon = vec3(moonK * (kind == 7 ? 0.9 + 1.3 * P.own.x : 1.0), 0.0, 0.0);
        vFly = back;
    } else if (stalk) {                                                     // a stalk, and a seed head on it
        vMoon = vec3(0.03, 0.20 + (kind == 2 ? 0.30 * step(0.80, s) : 0.0), 0.0) * (moonK * sheen * uLiveMoon);
        vFly = back * (kind == 2 && s >= 0.80 ? 0.55 : 0.3);
    } else {
        float up = smoothstep(0.05, 0.6, s), keen = P.own.x * P.own.x;       // most blades barely catch the moon; a few do
        keen *= keen;                                                       // (fewer than in the slabs: there is more grass here, and no more moon)
        vMoon = up * vec3(0.008 + 0.05 * keen, 0.85 * keen, 1.6 * keen * abs(aDir.y)) * (moonK * sheen * uLiveMoon * (kind == 0 ? 0.45 : 1.0));
        vFly = back * ((0.10 + 0.90 * P.own.y * P.own.y) * mix(0.10, 1.0, smoothstep(0.0, 0.75, s))      // dark down in the thatch
                       * (kind == 0 ? 0.7 : 1.0));
        if (broad) {                                                        // a broad leaf is glossy: it takes the moon as a sheen across it
            vMoon = up * vec3(0.003 + 0.004 * keen, 0.07 * keen, 0.50 * keen * face) * (moonK * mix(1.0, sheen, 0.5));
            vFly = back * (0.22 + 0.40 * P.own.y) * mix(0.35, 1.0, smoothstep(0.0, 0.5, s));
        }
    }

    gl_Position = vec4(p.x / ASPECT * 2.0, (p.y + 0.5) / uLayerTop * 2.0 - 1.0, 0.0, 1.0);
}
