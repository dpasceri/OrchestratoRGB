// The night itself, every frame: from the nearest grass back to the sky. Each slab
// of grass, the trees and the mist take the moon's light and whatever light the
// fireflies near them are giving (the light pictures made by splat.vert). The
// fireflies themselves and the stars are drawn on top afterwards; alpha carries
// how much of the sky shows through here, for the stars.
#include "lib/noise.glsl"
#include "night.glsl"
#include "layers.glsl"
#include "live.glsl"
#include "sky.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;
uniform float uCanopy;          // upper bound on grass coverage beyond the two foreground slabs
uniform sampler2D uLight0;       // the fireflies' light on slabs 0-3
uniform sampler2D uLight1;       // 4-7
uniform sampler2D uLight2;       // 8-10, and (a) on the far wood
uniform sampler2D uFront0;       // how much of the swarm is alight at each spot, slab by slab as the light pictures
uniform sampler2D uFront1;       // (about 1 = all of it at once): a wave of flashes going by stands up out of it
uniform sampler2D uFront2;
uniform float uVeil;             // how much of a wave's glow the air takes where there is no mist at all (0..1)
uniform vec3 uSwarmGlow;         // how brightly the mist glows under a wave, the grass tops, the trees' leaves
uniform sampler2D uTreesFar;
uniform sampler2D uStand;
uniform vec2 uTreeBand;          // uv.y where the tree pictures start, 1 / their height
uniform vec4 uMoon;              // xy where (picture heights), z radius, w its light 0..1
uniform vec2 uSun;               // on the picture, toward the sun below the horizon: the lit limb
uniform float uMoonPeak;         // the lit limb's brightness
uniform sampler2D uMoonTex;      // its face, lit, over the bake's square (moon_light.frag)
uniform vec4 uMoonLook;          // x: the level of detail to read that at, y: how many radii the square reaches,
                                 // zw: the middle of the moon's light (its crescent's), in radii from the disc's middle
uniform vec3 uMoonTint;          // its colour
uniform vec4 uAureole;           // its light in the air round it: near glow and its width, wide glow and its width
uniform float uMoonHazeAmount;   // thin haze drifting past it: how much (0: none)
uniform vec3 uMoonHaze;          // where that haze's drift has got to (picture heights), and how far it has changed
uniform vec2 uMoonBands;         // its bands: where (along the wind) the first lies, and how far apart they are
uniform vec2 uMoonWind;          // the way it is drawn out and drifts (unit)
uniform float uNight;            // the whole night up or down at once (sky, moonlight, mist, the land): not the fireflies
uniform float uSkyGain;          // (this, uMoonGain and uMistGain arrive already times uNight)
uniform float uMoonGain;
uniform float uMistGain;
uniform sampler2D uPool;         // the fireflies' light on the live grass's ground (pool.frag)
uniform vec4 uLiveLook;          // z: how much of that light the nearest live grass gives back
uniform float uZ[NL + 1];        // the slabs' depths (m)
uniform mat3 uSky;               // the sky's turn since the start
uniform sampler2D uMilky;        // rgb: the Milky Way's light, over the stars' box (milky.frag)
uniform float uMilkyGain;        // how bright its light is where milky.frag says 1
uniform float uTake[NL];         // how much of a firefly's light each slab's grass gives back (the nearest, soft ones less)
uniform float uVignette;         // how much darker the picture's corners are (0 = not at all)
uniform vec2 uSheen;             // the moon on the grass: in still air, and how much more per metre of sway as a gust lays it over

float light[12];                 // the fireflies' pools of light, per slab (11: on the far wood): filled in main
float wave[12];                  // how much of the swarm is alight, per slab
// either of those on slab k's ground `through` of the way through it: eased into the
// neighbouring slabs', so no line shows where slabs meet
float easeLight(int k, float through) {
    return through < 0.5 ? mix(light[max(k - 1, 0)], light[k], 0.5 + through)
                         : mix(light[k], light[min(k + 1, NL - 1)], through - 0.5);
}
float easeWave(int k, float through) {
    return through < 0.5 ? mix(wave[max(k - 1, 0)], wave[k], 0.5 + through)
                         : mix(wave[k], wave[min(k + 1, NL - 1)], through - 0.5);
}

void main() {
    float aspect = uRes.x / uRes.y;
    vec2 p = (uv - 0.5) * vec2(aspect, 1.0);
    vec4 l0 = textureLod(uLight0, uv, 0.0), l1 = textureLod(uLight1, uv, 0.0), l2 = textureLod(uLight2, uv, 0.0);
    light = float[12](l0.r, l0.g, l0.b, l0.a, l1.r, l1.g, l1.b, l1.a, l2.r, l2.g, l2.b, l2.a);
    vec4 f0 = textureLod(uFront0, uv, 0.0), f1 = textureLod(uFront1, uv, 0.0), f2 = textureLod(uFront2, uv, 0.0);
    wave = float[12](f0.r, f0.g, f0.b, f0.a, f1.r, f1.g, f1.b, f1.a, f2.r, f2.g, f2.b, f2.a);
    vec4 air0 = textureLod(uAir0, uv, 0.0), air1 = textureLod(uAir1, uv, 0.0);
    float within[7] = float[7](air0.g, air0.b, air0.a, air1.r, air1.g, air1.b, air1.a);
    float veil = textureLod(uAir0, uMoon.xy / vec2(aspect, 1.0) + 0.5, 0.0).r;       // the cloud over the moon just now
    float moonAmt = uMoon.w * exp(-1.5 * veil);
    vec3 moonlight = MOONLIGHT * (uMoonGain * moonAmt);
    vec3 skylight = ZENITH * 0.03 * uSkyGain;                                        // what the open sky gives the grass
    vec3 air = MISTCOL * uMistGain * (0.4 + 0.6 * moonAmt);                          // what a depth of mist glows with
    vec3 flyGlow = p3(LEAF_P3) * (0.35 * uFlyGain);                                  // and with a firefly in it
    vec3 wash = p3(LEAF_P3);                                                         // the colour a whole wave of them lays on things

    vec3 acc = vec3(0.0);
    float T = 1.0, before = 0.0;                 // `before`: the mist and haze passed through so far
    // Above the baked bands and the live grass, a ray with no firefly
    // light needs only the close stems, the stand, the wood and the sky.
    // The six light textures are nonnegative. A single lit channel,
    // including a distant tree insect's halo, takes the complete path.
    if (uv.y > uCanopy && all(equal(l0+l1+l2+f0+f1+f2, vec4(0.0)))) {
        for (int k = 0; k < 2 && T > 0.004; ++k) {
            float through, gust;
            vec4 s = slab(k, uv, through, gust);
            if (s.a > 0.0) {
                vec3 c = (moonlight * 0.02 + skylight) * s.g
                       + moonlight * s.r * (uSheen.x + uSheen.y * gust * uBand[k].w);
                c += s.b * (moonlight * 2.5);
                acc += T * c;
                T *= 1.0 - s.a;
            }
        }
        before = within[0] + within[1] + within[2] + within[3];
        float v = (uv.y - uTreeBand.x) * uTreeBand.y;
        if (T > 0.004 && v > 0.0) {
            vec4 tree = textureLod(uStand, vec2(uv.x, v), 0.0);
            float fog = exp(-before);
            acc += T * (moonlight * 0.5 * tree.r * fog + tree.a * (1.0 - fog) * air);
            T *= 1.0 - tree.a;
        }
        before += within[4];
        before += within[5];
    } else for (int k = 0; k < NL && T > 0.004; k++) {
        if (liveSlab(k)) {
            // the live grass, all of it at once: its blades as they stand this frame, then under them
            // the body of the meadow, solid up to the thatch along its far edge
            vec3 behind = vec3(0.0);
            for (int n = LIVE_K0; n < LIVE_K1; n++) {            // (the air among it: as behind a slab, below)
                float mine = n >= 5 ? within[n - 5] : 0.0;
                float veil = 1.0 - exp(-mine), thin = uVeil * smoothstep(1.5, 5.0, float(n));
                behind += flyGlow * light[n] * veil + wash * (uSwarmGlow.x * crest(wave[n]) * (thin + (1.0 - thin) * veil));
                before += mine;
            }
            if (uv.y < uLayerTop) {
                vec4 grass = textureLod(uLayer, vec2(uv.x, uv.y / uLayerTop), 0.0);
                acc += T * grass.rgb;
                T *= 1.0 - grass.a;
                float edge = textureLod(uWind, vec2((uv.x + MARGIN) / (1.0 + 2.0 * MARGIN), (float(LIVE_K1) - 0.5) / float(NL)), 0.0).g;
                float body = clamp((edge - uv.y) * uRes.y + 0.5, 0.0, 1.0);
                if (body * T > 0.002) {
                    float z = 12.0, x = 0.0;                      // where this pixel's ground is
                    for (int i = 0; i < 3; i++) {
                        x = p.x * z / FOCAL;
                        z = clamp(FOCAL * (CAM_H - ground(x, z)) / max(HORIZON - p.y, 1e-3), LIVE_Z0, LIVE_Z1);
                    }
                    float streak = vnoise(vec2(p.x * 713.0, p.y * 76.0)), fine = vnoise(vec2(p.x * 1944.0, p.y * 238.0 + 9.0));
                    float g = 0.20 * (0.3 + streak) * (0.5 + fine);
                    float lit = textureLod(uPool, groundUV(x, z), 0.0).r * uLiveLook.z * mix(1.0, 1.0 / 0.6, smoothstep(LIVE_Z0, 12.0, z));
                    float mist = 0.0;                             // the mist it lies under, as far off as it is
                    for (int n = 5; n < LIVE_K1; n++) mist += within[n - 5] * clamp((z - uZ[n]) / (uZ[n + 1] - uZ[n]), 0.0, 1.0);
                    float fog = exp(-mist);
                    acc += T * body * (((moonlight * 0.02 + skylight) * g + moonlight * (0.012 * fine * fine * uSheen.x) + flyOn(lit, g)) * fog
                                       + (1.0 - fog) * air);
                }
                T *= 1.0 - body;
            }
            acc += T * behind;
            k = LIVE_K1 - 1;
            continue;
        }
        float through, gust;
        vec4 s = slab(k, uv, through, gust);
        float mine = k >= 5 ? within[k - 5] : 0.0;
        float near = easeLight(k, through), far = crest(easeWave(k, through));
        if (s.a > 0.0) {
            float lit = near * uTake[k];
            vec3 c = (moonlight * 0.02 + skylight) * s.g + moonlight * s.r * (uSheen.x + uSheen.y * gust * uBand[k].w) + flyOn(lit, s.g)
                   + wash * (uSwarmGlow.y * far * uTake[k] * s.g);                    // a wave's glow over the grass tops
            c += s.b * (moonlight * 2.5 + p3(HOT_P3) * (lit * 6.0 * uFlyGain));       // dew
            float fog = exp(-before - mine * through);
            float veilHere = 1.0 - exp(-mine * through);
            float thinHere = uVeil * smoothstep(1.5, 5.0, float(k));
            acc += T * (c * fog + s.a * ((1.0 - fog) * air + flyGlow * near * veilHere
                                         + wash * (uSwarmGlow.x * far * through * (thinHere + (1.0 - thinHere) * veilHere))));
            T *= 1.0 - s.a;
        }
        // behind this slab: the mist its fireflies hang in; and under a wave, the low air itself
        // takes the glow, mist or no (a veil along the grass tops, travelling with the front)
        float veil = 1.0 - exp(-mine), thin = uVeil * smoothstep(1.5, 5.0, float(k));    // (none of it close to the lens)
        acc += T * (flyGlow * light[k] * veil + wash * (uSwarmGlow.x * crest(wave[k]) * (thin + (1.0 - thin) * veil)));
        before += mine;
        if (k == 8 && T > 0.004) {                                                   // the stand on the knoll
            float v = (uv.y - uTreeBand.x) * uTreeBand.y;
            if (v > 0.0) {
                vec4 s2 = textureLod(uStand, vec2(uv.x, v), 0.0);
                float fog = exp(-before);
                vec3 lit = flyOn(0.5 * (light[8] + light[9]), 0.32 * s2.g * s2.g) + wash * (uSwarmGlow.z * crest(max(wave[8], wave[9])) * s2.g * s2.g);
                acc += T * ((moonlight * 0.5 * s2.r + lit) * fog + s2.a * (1.0 - fog) * air);
                T *= 1.0 - s2.a;
            }
        }
    }
    if (T > 0.004) {                                                                 // the far wood
        float v = (uv.y - uTreeBand.x) * uTreeBand.y;
        if (v > 0.0) {
            vec4 s2 = textureLod(uTreesFar, vec2(uv.x, v), 0.0);
            float fog = exp(-before);
            vec3 lit = flyOn(light[11], 0.32 * s2.g * s2.g) + wash * (uSwarmGlow.z * crest(max(wave[10], wave[11])) * s2.g * s2.g);
            acc += T * ((moonlight * 0.4 * s2.r + lit) * fog + s2.a * (1.0 - fog) * air);
            T *= 1.0 - s2.a;
        }
    }
    float starT = 0.0;
    if (T > 0.004) {                                                                 // the sky
        float e = max((p.y - HORIZON) / FOCAL, 0.0);
        vec3 c = mix(LOWSKY, ZENITH * (1.0 - 0.9 * e), 1.0 - exp(-e * 5.5)) * uSkyGain;
        vec2 dm = p - uMoon.xy;
        float d = length(dm);
        // the last of the dusk, low down under the young moon where the sun went
        float west = p.x - (uMoon.x + 0.35 * uSun.x);
        c += TWILIGHT * uSkyGain * (exp(-e * 6.5) * exp(-west * west / 0.9));
        // the Milky Way, where it stands now; the air dims it low down as it does the stars
        if (uMilkyGain > 0.0) {
            vec3 was = transpose(uSky) * vec3(p.x / FOCAL, (p.y - HORIZON) / FOCAL, 1.0);
            vec3 glow = textureLod(uMilky, skyUV(vec2(FOCAL * was.x / was.z, HORIZON + FOCAL * was.y / was.z)), 0.0).rgb;
            c += glow * (uMilkyGain * exp(-0.11 / (e + 0.035)));
        }
        // the moon's light in the air round it: a wide glow over this part of the sky; and close round it
        // the light its crescent scatters in the haze, centred on the crescent (not the disc) and falling
        // off steeply, as round a real one in summer air
        c += MOONLIGHT * (uNight * moonAmt) * (0.0011 * exp(-d / 0.28));
        float dl = length(p - uMoon.xy - uMoon.z * uMoonLook.zw) / uMoon.z;      // moon radii from the middle of its light
        vec3 moonLight = uMoonTint * (uMoonPeak * moonAmt * uMoon.w);
        c += moonLight * (uAureole.x / pow(1.0 + dl * dl / (uAureole.y * uAureole.y), 1.5)
                          + uAureole.z / (1.0 + dl * dl / (uAureole.w * uAureole.w)));
        // thin haze drifting past, in bands with clear sky between: unseen in the dark sky, it shows only
        // where the moon lights it, its fibres glowing as they pass close by (the light it scatters
        // falls off steeply away from the crescent), and in front of the disc it lifts the dark side
        // while it passes. A band takes about a minute to cross the moon; some minutes go by between two.
        float haze = 0.0;
        vec3 hazeLight = vec3(0.0);
        if (dl < 10.0 && uMoonHazeAmount > 0.0) {
            vec2 h = p + uMoonHaze.xy;                                               // (it drifts against uMoonHaze)
            vec2 q = vec2(dot(h, uMoonWind), dot(h, vec2(-uMoonWind.y, uMoonWind.x)));  // along the wind, across it
            // it comes in ragged bands across the wind, uMoonBands.y apart or so, each its own width,
            // strength and run of patches; the one numbered 0 is over the moon MOON_BANDS[0] s in
            float u = (q.x - uMoonBands.x) / uMoonBands.y
                    + 0.38 * (vnoise(vec2(q.y * 4.0, 1.7)) - 0.5) + 0.16 * (vnoise(vec2(q.y * 11.0, 5.3)) - 0.5);
            float k = floor(u + 0.5);
            vec3 own = k == 0.0 ? vec3(0.5, 0.5, 1.0) : hash3u(uint(int(k) + 4096));
            float across = abs(u - k - 0.16 * (own.y - 0.5));
            float run = k == 0.0 ? 1.0 : smoothstep(0.30, 0.62, vnoise(vec2(q.y * 3.5, k * 7.3 + 0.5)));
            float bands = (0.55 + 0.45 * own.z) * run * smoothstep(0.08 + 0.07 * own.x, 0.015, across);
            if (bands > 0.0) {
                float bend = 0.030 * sin(q.x * 6.0 + q.y * 4.0) + 0.025 * (vnoise(vec2(q.x * 5.0, q.y * 2.0)) - 0.5);
                vec2 f = vec2(q.x * 9.0, (q.y + bend) * 95.0);                          // silky fibres, bent as they run
                float fibre = fbm(f + vec2(0.0, uMoonHaze.z * 0.35), 4, 0.62);
                float body = fbm(vec2(q.x * 3.0, q.y * 9.0) + vec2(5.0, uMoonHaze.z * 0.2), 3, 0.5);
                // in front of the disc the fibres have only black behind them, so they stand out there far
                // more than over the sky beside it and read as stripes on the moon itself (a banded planet),
                // and they would dim the crescent in stripes: over the disc the haze keeps only a trace of
                // them and lies as one even veil (0.54: about what they give on the whole)
                float silk = mix(0.35 + 0.65 * smoothstep(0.36, 0.76, fibre), 0.54, 0.8 * smoothstep(1.06, 0.96, d / uMoon.z));
                haze = bands * silk * smoothstep(0.30, 0.68, body) * uMoonHazeAmount;
                float lobe = (1.0 / (1.0 + dl * dl / 1.6) + 0.10 / (1.0 + dl * dl / 10.0)) * smoothstep(10.0, 6.5, dl);
                hazeLight = moonLight * (0.024 * haze * lobe);
            }
        }
        float cl = air0.r;
        starT = exp(-3.2 * cl) * smoothstep(0.0, 0.10, e) * exp(-1.5 * haze);
        // the moon: its face as the bake lit it, and the rest of its disc black. The disc stands in front
        // of all the sky's own light (its glow, the Milky Way, the stars and the moon's own glow in the
        // air), so its unlit side gives nothing at all: on this screen, pixels switched off right beside
        // the brightest limb in the sky. Only what drifts in front of it, cloud or haze, can lift it.
        // (Earthshine laid over the sky would be brighter than the sky round it, so there is none: the
        // dark side stays dark, for the contrast between the lit moon and its shadow.)
        vec2 m = dm / uMoon.z;
        float rr = length(m), disc = 0.0;
        vec3 day = vec3(0.0);
        if (rr < 1.05) {
            disc = clamp((1.0 - rr) * uMoon.z * uRes.y + 0.5, 0.0, 1.0);
            day = textureLod(uMoonTex, m / (2.0 * uMoonLook.y) + 0.5, uMoonLook.x).rgb * uMoonTint
                * (uMoonPeak * disc * uMoon.w * exp(-0.6 * haze));
            c *= 1.0 - disc;
            starT *= 1.0 - disc;
        }
        // thin cloud, in front of it all: it takes the moon's light, and the lit limb shines through it;
        // close round the crescent the cloud throws its light on forward, and glows
        vec3 cloud = ZENITH * uSkyGain * 0.25 + uNight * (vec3(0.0028, 0.0042, 0.0066)
                   + MOONLIGHT * uMoon.w * (0.012 / (1.0 + pow(d / 0.07, 2.0)) + 0.0030 * exp(-d / 0.40)))
                   + uMoonTint * (uMoonPeak * uMoon.w) * (0.020 / (1.0 + dl * dl / 2.0) + 0.0025 / (1.0 + dl * dl / 16.0));
        c = mix(c, cloud, 1.0 - exp(-1.7 * cl)) + (day + hazeLight) * exp(-1.2 * cl);
        acc += T * c;
    }
    // the lens gives its corners a little less light
    color = vec4(acc * (1.0 - uVignette * dot(p, p) / (0.25 * aspect * aspect + 0.25)), T * starT);
}
