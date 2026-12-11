// A flame on the picture. flame_sim.frag keeps the gas; here it becomes light:
// added to what is behind it, never an outline. Just over the fuel the gas is not
// yet alight (a dark gap), then a faint blue-violet root, a yellow body, and orange
// to red where it has nearly burnt out. Gas from one point of the seam shows as a
// fine streak, so the flame's grain runs the way it streams.
#include "lib/noise.glsl"
#include "lib/color.glsl"
uniform sampler2D uFlames;            // the tiles, side by side, with their smaller copies (for the lens's blur)
uniform float uFlameT;
uniform vec4 uFlameBase[6];           // foot on the picture (x, y in picture heights), size of one lump there, the lens's blur there
uniform vec4 uFlameTile[6];           // the tile's width (lumps), a random number, its distance, above 0 while there is gas in it

vec4 flameGas(int k, vec2 t, float lod) {
    vec2 at = vec2((float(k) + t.x) / 6.0, t.y);
    if (lod > 0.75) return textureLod(uFlames, at, lod);
    // close to: smooth between the texels (a cubic, four reads), so no grid shows
    vec2 size = vec2(textureSize(uFlames, 0));
    vec2 st = at * size - 0.5, i = floor(st), f = st - i;
    vec2 w0 = (1.0 - f) * (1.0 - f) * (1.0 - f) / 6.0, w1 = (4.0 - 6.0 * f * f + 3.0 * f * f * f) / 6.0;
    vec2 w2 = (1.0 + 3.0 * f + 3.0 * f * f - 3.0 * f * f * f) / 6.0, w3 = f * f * f / 6.0;
    vec2 g0 = w0 + w1, g1 = w2 + w3;
    vec2 h0 = (i - 0.5 + w1 / g0 + 0.5) / size, h1 = (i + 1.5 + w3 / g1 + 0.5) / size;
    return g0.y * (g0.x * textureLod(uFlames, vec2(h0.x, h0.y), 0.0) + g1.x * textureLod(uFlames, vec2(h1.x, h0.y), 0.0))
         + g1.y * (g0.x * textureLod(uFlames, vec2(h0.x, h1.y), 0.0) + g1.x * textureLod(uFlames, vec2(h1.x, h1.y), 0.0));
}

// the gas of flame k at the picture point p, for the air over it (air_gas.frag): how much is
// still to burn (0: none), and how long ago it left the seam (seconds)
vec2 flameFuel(vec2 p, int k) {
    vec4 base = uFlameBase[k], tile = uFlameTile[k];
    vec2 q = (p - base.xy) / base.z;
    vec2 t = vec2(q.x / tile.x + 0.5, (q.y / tile.x + 0.2) * 0.5);
    if (t.x <= 0.0 || t.x >= 1.0 || t.y <= 0.0 || t.y >= 1.0) return vec2(0.0);
    return textureLod(uFlames, vec2((float(k) + t.x) / 6.0, t.y), max(log2(max(base.w / base.z / tile.x * 128.0, 1.0)), 1.0)).rg;
}

// the flame k at the picture point p (picture heights from the centre)
vec3 flameAt(vec2 p, int k) {
    vec4 base = uFlameBase[k], tile = uFlameTile[k];
    vec2 q = (p - base.xy) / base.z;                              // lumps from the middle of the seam
    vec2 t = vec2(q.x / tile.x + 0.5, (q.y / tile.x + 0.2) * 0.5);       // 0.2: flame_sim.frag's FOOT
    if (t.x <= 0.0 || t.x >= 1.0 || t.y <= 0.0 || t.y >= 1.0) return vec3(0.0);
    float texels = base.w / base.z / tile.x * 128.0;             // the lens's blur, in the tile's texels
    vec4 gas = flameGas(k, t, log2(max(texels, 1.0)));
    float fuel = gas.r, age = gas.g, born = uFlameT - age, seed = tile.y;
    if (fuel < 0.002) return vec3(0.0);
    // it shines by how much is burning there: thick in the middle of a tongue, thinning to
    // nothing at its sides and as the last of the fuel goes. No edge is drawn anywhere.
    float light = 1.3 * (1.0 - exp(-2.4 * fuel * fuel));
    // streaks: fine in focus, lost in blur
    float keep = 1.0 / (1.0 + 0.15 * texels * texels);
    float streak = gnoise(vec2(gas.b * 75.0 + seed * 7.0, born * 7.0)) * 0.6 + gnoise(vec2(gas.b * 170.0 - seed, born * 16.0)) * 0.4;
    light *= 1.0 + 0.7 * keep * streak;
    // ... and broader ribbons, brighter and fainter, that the blur leaves: the body is never one flat tone
    light *= 0.72 + 0.56 * smoothstep(-0.6, 0.6, gnoise(vec2(gas.b * 27.0 + seed * 3.0, born * 4.5))) / (1.0 + 0.01 * texels * texels);
    const vec3 yellow = vec3(1.2249 - 0.2247 * 0.52, -0.0420 + 1.0419 * 0.52, 0.07) * 2.4;
    const vec3 orange = vec3(1.2249 - 0.2247 * 0.19, -0.0420 + 1.0419 * 0.19, 0.003) * 2.1;
    const vec3 red = vec3(1.2249 - 0.2247 * 0.03, -0.0420 + 1.0419 * 0.03, 0.0) * 0.9;
    const vec3 violet = vec3(0.16, 0.20, 1.0);
    vec3 warm = fuel > 0.22 ? mix(orange, yellow, smoothstep(0.22, 0.60, fuel)) : mix(red, orange, smoothstep(0.03, 0.22, fuel));
    float alight = smoothstep(0.008, 0.026, age);                // the gap, then the body
    float root = smoothstep(0.002, 0.008, age) * (1.0 - smoothstep(0.010, 0.030, age));
    return warm * light * alight + violet * (0.11 * root * fuel * fuel);
}
