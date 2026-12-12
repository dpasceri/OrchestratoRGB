// Every frame, at a quarter of the picture: how hot the fire is at each point of
// the bed now. r: the coals' heat (what the baked pictures are looked up by),
// g: how hard the air is moving there, b a: how far the hot air over the bed bends
// the light from there (picture heights).
// Air arrives in gusts that cross the bed (uGust*); coals flare fast and cool slowly.
#include "lib/noise.glsl"
in vec2 uv;
out vec4 color;
uniform sampler2D uLast;
uniform sampler2D uPos;          // where on the bed each pixel looks: x, z, and 1 where there is bed
uniform float uDt;
uniform float uTime;
uniform vec2 uFold;             // phases of the two breaths in the lights
uniform float uRest;             // the heat of the bed left alone
uniform vec4 uGustA[6];          // where it started (x, z), the way it goes (x, z)
uniform vec4 uGustB[6];          // how far its front has come, strength, length of its tail, half width
uniform vec2 uDrift;             // slow wander of the hot regions (Python keeps it small)
uniform float uLightning;        // phase of the slow veins of glow
uniform vec4 uFlare[2];          // a pocket that has just popped: x, z, strength, radius
uniform float uHazeT;            // the rising air's clock
uniform vec2 uBakeSize;
uniform float uPicH;             // pixels in a picture height

void main() {
    vec4 last = texture(uLast, uv);
    vec4 where = texture(uPos, uv);
    // hot air: it rises in streaks, and what is seen through much of it (the far bed) swims
    vec2 pic = uv * uBakeSize / uPicH;
    vec2 bend = vec2(gnoise(vec3(pic * vec2(15.0, 6.5) - vec2(0.0, uHazeT), uHazeT * 0.3)),
                     gnoise(vec3(pic * vec2(15.0, 6.5) - vec2(0.0, uHazeT) + 31.0, uHazeT * 0.3)));
    bend *= 0.0011 * smoothstep(4.4, 7.5, min(where.a, 20.0));
    if (where.b < 0.02) { color = vec4(uRest, 0.0, bend); return; }
    vec2 p = where.rg / where.b;
    // gusts
    float wind = 0.0;
    for (int i = 0; i < 6; i++) {
        vec4 a = uGustA[i], b = uGustB[i];
        if (b.y <= 0.0) continue;
        vec2 rel = p - a.xy;
        float along = dot(rel, a.zw), across = dot(rel, vec2(-a.w, a.z));
        float ragged = 0.9 * gnoise(p * 0.55 + float(i) * 7.3) + 0.35 * gnoise(p * 1.7 + float(i) * 3.1);
        float s = along + ragged - b.x;                       // > 0: the front has not come yet
        float body = (1.0 - smoothstep(-0.15, 0.45, s)) * exp(min(s, 0.0) / b.z);
        float lane = exp(-across * across / (b.w * b.w));
        wind += b.y * body * lane;
    }
    wind = 0.47 * (1.0 - exp(-wind / 0.47));               // gusts on top of gusts do not add for ever
    // the bed's own slow life: regions that warm and fade over minutes, and thin veins
    // of glow that creep through it
    float region = fbm(vec3(p * 0.23 + uDrift, uTime * 0.013), 3, 0.5) - 0.5;
    float creep = gnoise(vec3(p * 0.8 - uDrift * 3.0, uLightning));
    float vein = pow(clamp(1.0 - abs(creep) * 2.6, 0.0, 1.0), 3.0);
    float gate = smoothstep(0.45, 0.62, fbm(vec3(p * 0.31 + 40.0, uLightning * 0.37), 2, 0.5));
    float flare = 0.0;
    for (int i = 0; i < 2; i++) {
        vec2 away = p - uFlare[i].xy;
        flare += uFlare[i].z * exp(-dot(away, away) / (uFlare[i].w * uFlare[i].w));
    }
    // A draught opens the seams under the crust. As the breath passes
    // the exposed strip cools into ash, letting even the wide cracks rest.
    float wave = 0.6 * sin(uFold.x + 1.84 * p.x + creep * 2.0)
               + 0.4 * sin(uFold.y - 2.36 * p.y + p.x * 0.7);
    float ash = smoothstep(0.06, 0.78, -wave);
    float coal = smoothstep(0.22, 0.92, wave);
    float air = uRest + 0.46 * region + 0.30 * vein * gate + wind + flare
              + (0.25 * coal - 0.34 * ash) * smoothstep(0.05, 0.38, uRest);
    // the coals follow the air: quick to flare, slow to cool
    float heat = last.r;
    float rate = air > heat ? 0.24 : 1.48;
    heat += (air - heat) * (1.0 - exp(-uDt / rate));
    color = vec4(heat, wind, bend * (1.0 + 1.5 * min(wind, 1.0)));
}
