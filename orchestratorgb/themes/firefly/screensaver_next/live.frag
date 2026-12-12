// A plant of the live meadow, per pixel. live.vert has worked out the night's light at
// each point along it; here the ribbon gets its shape across: the edge the moon
// lights, the glint where a blade arcs over, the midrib and veins, a bead of dew,
// and a flower's head where there is one.
// Two pictures come out: the grass itself (light times cover, to be laid over what
// is behind), and how near the nearest blade at each pixel is, so that a firefly
// knows whether it is behind it (fly.frag).
#include "lib/hash.glsl"
#include "night.glsl"
in float vD;
in float vHw;
in float vS;
in float vTh;
in vec2 vHead;
in vec3 vMoon;
in vec3 vFly;
in vec3 vDew;
flat in vec3 vAir;
flat in vec3 vKind;
flat in uint vId;
layout(location = 0) out vec4 color;
layout(location = 1) out vec4 cover;
uniform vec4 uLiveLook;          // w: dew on the blades
uniform float uDewGlint;         // how many times brighter a bead is while it throws the moon straight back

void main() {
    int kind = int(vKind.x + 0.5);
    float hw = vHw, a;
    vec3 c;
    if (vHead.x >= 0.0) {
        // a flower's head, in its own frame: q.x across (-1..1), q.y from where it starts (0) to its top (1)
        vec2 q = vec2(vHead.y, vHead.x);
        float px = 1.0 / max(hw, 0.5), moon, fly;                       // (a pixel, in half widths)
        if (kind == 3) {
            // wild carrot: a shallow bowl of small pale clusters, on rays from the stalk's top
            const float N = 14.0, TALL = 0.70;                          // (the head is 0.7 half widths tall)
            vec2 at = vec2(q.x, q.y * TALL);
            float low = 0.10 + 0.22 * q.x * q.x, top = 0.20 + 0.34 * sqrt(max(1.0 - q.x * q.x / 0.86, 0.0));
            a = 0.0; moon = 0.02; fly = 0.3;
            if (hw < 13.0) {                                            // far off its clusters run together: a pale cap
                a = clamp((at.y - low) / px + 0.5, 0.0, 1.0) * clamp((top - at.y) / px + 0.5, 0.0, 1.0)
                  * clamp((0.93 - abs(q.x)) / px + 0.5, 0.0, 1.0) * 0.85;
                moon = 0.10 + 0.14 * smoothstep(low, top, at.y); fly = 0.75;
            }
            else for (float n = 0.0; n < N; n++) {
                vec2 h = hash2u(vId * 31u + uint(n) * 7u + 3u);
                float cx = ((n + 0.25 + 0.5 * h.x) / N * 2.0 - 1.0) * 0.86;
                float foot = 0.15 + 0.22 * cx * cx, crown = 0.18 + 0.34 * sqrt(max(1.0 - cx * cx / 0.86, 0.0));
                vec2 at0 = vec2(cx, mix(foot, crown, 0.25 + 0.75 * h.y));
                float r = 0.075 + 0.045 * fract(h.x * 7.0);
                vec2 d = at - at0;
                float blob = clamp((r - length(d)) / px + 0.5, 0.0, 1.0);
                vec2 base = vec2(cx, foot);
                float ray = clamp(0.45 - length(at - base * clamp(dot(at, base) / dot(base, base), 0.0, 1.0)) / px, 0.0, 1.0) * 0.8;
                if (blob > 0.0) {                                       // the moon is beyond: it catches the clusters' tops
                    moon = max(moon, blob * (0.07 + 0.22 * smoothstep(-0.8, 1.0, d.y / r) * (0.6 + 0.4 * h.y)));
                    fly = max(fly, blob * (0.60 + 0.35 * h.x));
                }
                a = max(a, max(blob, ray));
            }
        } else if (kind == 4) {
            // a dandelion clock: a globe of down with a dark seed at its heart
            vec2 d = vec2(q.x, q.y * 2.0 - 1.0);
            float r = length(d);
            float spoke = hash1u(vId * 13u + uint((atan(d.y, d.x) + 3.1416) * 5.5));
            float seed = clamp((0.17 - r) / px + 0.5, 0.0, 1.0);
            a = smoothstep(1.0, 0.62, r) * mix(0.46 + 0.26 * spoke, 0.9, seed);
            moon = mix(0.07 + 0.16 * smoothstep(0.25, 0.9, r), 0.02, seed);
            fly = mix(1.0, 0.3, seed);
        } else if (kind >= 6) {
            // a tall grass in flower: an open plume of hair-fine branches, each ending in a few husks
            const float LONG = 5.0;                                     // (the head is five half widths long)
            vec2 at = vec2(q.x, q.y * LONG);
            moon = 0.05; fly = 0.4;
            if (hw < 9.0) {                                             // far off: a soft tassel, thick along its axis
                float wide = 0.10 + 0.72 * pow(sin(3.14159 * clamp(q.y, 0.0, 1.0)), 0.6) * (1.0 - 0.45 * q.y);
                float soft = clamp(1.0 - abs(q.x) / wide, 0.0, 1.0);
                float strand = 0.55 + 0.45 * hash1u(vId * 29u + uint(q.y * 9.0 + (q.x > 0.0 ? 20.0 : 0.0)));
                a = soft * soft * strand * 0.8 * smoothstep(0.0, 0.08, q.y);
                moon = 0.10 + 0.12 * soft; fly = 0.7;
            } else {
                a = clamp(0.6 - abs(at.x) * hw, 0.0, 1.0) * 0.8;        // its axis
                for (float n = 0.0; n < 12.0; n++) {
                    vec3 h = hash3u(vId * 37u + uint(n) * 5u + 9u);
                    vec2 from = vec2(0.0, (0.03 + 0.90 * (n + h.x) / 12.0) * LONG);
                    float reach = (1.0 - 0.78 * from.y / LONG) * (0.65 + 0.5 * h.y);
                    vec2 arm = vec2((mod(n, 2.0) < 1.0 ? -0.82 : 0.82) * reach, reach * (0.35 + 0.6 * h.z)), d = at - from;
                    float t = clamp(dot(d, arm) / dot(arm, arm), 0.0, 1.0);
                    float branch = clamp(0.5 - length(d - arm * t) * hw, 0.0, 1.0) * 0.6;
                    float husk = 0.0;
                    for (float k = 0.0; k < 3.0; k++) {
                        vec2 e = (d - arm * (1.0 - 0.24 * k)) * hw;     // (pixels)
                        e = vec2(dot(e, normalize(arm)), dot(e, normalize(vec2(-arm.y, arm.x))));
                        husk = max(husk, clamp(1.0 - length(e / vec2(0.075 * hw + 0.6, 0.032 * hw + 0.45)), 0.0, 1.0));
                    }
                    husk = min(1.0, 2.2 * husk);
                    if (husk > 0.3) { moon = max(moon, 0.22 * husk); fly = max(fly, 0.85 * husk); }
                    a = max(a, max(branch, husk));
                }
            }
        } else {
            // a daisy shut for the night: a pale bud in its green cup
            vec2 d = vec2(q.x, q.y * 2.0 - 1.0);
            float r = length(d);
            a = clamp((0.95 - r) / px + 0.5, 0.0, 1.0);
            float petal = smoothstep(-0.35, 0.05, d.y);
            moon = mix(0.02, 0.05 + 0.16 * smoothstep(0.3, 0.95, r) * step(0.0, d.x * vKind.z), petal);
            fly = mix(0.35, 0.80, petal);
        }
        a *= min(1.0, 2.5 * hw / (1.0 + hw));
        if (a <= 0.0) discard;
        c = MOONLIGHT * (vMoon.x * moon) + vFly * fly;
    } else {
        if (kind == 2 && vS > 0.80)                                     // the seed head's awns
            hw *= 0.5 + 0.95 * hash1u(vId * 977u + uint(vS * 260.0));
        if (kind == 8)                                                  // a broad leaf's outline: a stalk, then the blade, a wavy edge
            hw *= max(0.06, pow(sin(3.14159 * pow(vS, 0.8)), 0.85) * (1.0 - 0.25 * vS) * (0.93 + 0.07 * sin(vS * 41.0 + float(vId & 7u))));
        a = clamp(0.5 + hw - abs(vD), 0.0, 1.0) * min(1.0, 2.0 * hw / (0.5 + hw));
        if (a <= 0.0) discard;
        float across = clamp(vD / max(hw, 0.5), -1.0, 1.0), wide = abs(across);
        // the lit edge: never thinner than a pixel and a half, so it does not bead along the blade; a blade
        // too narrow to have two edges is all edge
        float band = max(0.30, 1.5 / max(hw, 1.0));
        float rim = smoothstep(1.0 - band, 1.0, wide);
        rim = mix(rim * sqrt(rim) * (across * vKind.z >= 0.0 ? 1.0 : 0.22), 0.30, smoothstep(2.2, 0.8, hw));
        float glint = exp(-25.0 * (vTh - 1.0) * (vTh - 1.0)) * (1.0 - 0.7 * wide);
        // the midrib and the veins take a firefly's light their own way; it falls on the side the firefly is on
        float grain = (1.0 - 0.25 / (1.0 + 31.0 * across * across)) * (0.86 + 0.28 * hash1u(vId * 53u + uint((across + 1.0) * 3.5)))
                    * (0.75 + 0.5 * across * across) * (1.0 + 0.45 * across * vDew.z);
        if (kind == 8) {                                                // a broad leaf: its midrib a groove, veins running out from it
            glint = exp(-6.0 * (vTh - 1.0) * (vTh - 1.0)) * (0.55 + 0.45 * hash1u(vId * 7u + uint(vS * 11.0 - wide * 2.0)));
            grain = (1.0 - 0.45 * exp(-across * across / 0.004)) * (0.80 + 0.20 * sin(vS * 46.0 - wide * 9.0)) * (1.0 + 0.35 * across * vDew.z);
        }
        c = MOONLIGHT * (vMoon.x + vMoon.y * rim + vMoon.z * glint) + vFly * (kind >= 2 && kind <= 7 ? 1.0 : grain);
        // A blade leans into the moving band of blue at its rim.
        float silver = smoothstep(0.64, 1.0, vS) * rim;
        c += vec3(0.14, 0.45, 0.66) * (silver * vMoon.y);
        if (kind == 1 && uLiveLook.w > 0.0) {                           // dew: small beads that throw a point of light back
            float cell = vS * 34.0;
            uint bead = vId * 131u + uint(cell) * 7u + 3u;
            if (hash1u(bead) < 0.020 * uLiveLook.w) {
                vec3 h = hash3u(bead + 77u);
                vec2 d = vec2((fract(cell) - 0.5) * 2.0, across - (h.x * 1.4 - 0.7));
                float dew = (0.35 + 0.65 * h.y) * smoothstep(1.0, 0.2, length(d * vec2(1.0, 1.6)));
                // and now and then the moon itself, when the blade it sits on leans just so: as the wind
                // moves the grass these come and go, a glitter that runs with the gusts
                float aim = (vTh - (0.10 + 1.3 * h.z)) / 0.05;
                c += dew * (MOONLIGHT * (vDew.x * (1.0 + uDewGlint * exp(-aim * aim))) + p3(HOT_P3) * vDew.y);
            }
        }
    }
    color = vec4(c + vAir, 1.0) * a;
    float solid = step(0.5, a);
    cover = vec4(vKind.y * solid, 0.0, 0.0, solid);
}
