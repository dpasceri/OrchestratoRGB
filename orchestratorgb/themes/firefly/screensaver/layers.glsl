// The meadow's slabs of grass as the frame's shaders read them: slab 0 is the
// nearest. Each is a picture drawn once (blade.vert); the wind is a sideways lean
// of that picture that grows with height above the slab's root line.
#ifndef FIREFLY_LAYERS
#define FIREFLY_LAYERS
uniform sampler2D uSlab[NL];
uniform vec4 uBand[NL];          // x: uv.y where the slab's picture starts, y: 1 / its height in uv, z: metres of sway -> uv.x,
                                 // w: how much the moon's sheen runs over it with a gust
uniform sampler2D uWind;         // a row per slab: r sway at a blade's tip (m), g the far root line there (uv.y),
                                 // b 1 / a blade's height (uv), a the near root line
uniform sampler2D uAir0;         // small: r high cloud; g b a: how much mist and haze lies within slabs 5, 6, 7 on this line of sight
uniform sampler2D uAir1;         // r g b: within slabs 8, 9, 10; a: between the last slab and the far wood
uniform int uLive;               // 1: slabs LIVE_K0 .. LIVE_K1 - 1 are no pictures: that grass is drawn live (live.vert), into
uniform sampler2D uLayer;        //    a picture of its own (light times cover; cover) that is as wide as the frame and
uniform float uLayerTop;         //    runs from its bottom edge up to this uv.y,
uniform sampler2D uCover;        //    and beside it how near the nearest blade at each pixel is (LIVE_Z0 / metres; 0: none)
bool liveSlab(int k) { return uLive > 0 && k >= LIVE_K0 && k < LIVE_K1; }

// a slab at uv: (moon, firefly, dew, cover), the first three already times cover.
// `through` gets how far through the slab's depth this spot of its ground is (0 near edge .. 1 far),
// `gust` the sway of the grass there (metres at a blade's tip).
vec4 slab(int k, vec2 uv, out float through, out float gust) {
    vec4 band = uBand[k];
    float v = (uv.y - band.x) * band.y;
    through = 1.0; gust = 0.0;
    if (v >= 1.0) return vec4(0.0);
    float u = (uv.x + MARGIN) / (1.0 + 2.0 * MARGIN);
    vec4 wind = textureLod(uWind, vec2(u, (float(k) + 0.5) / float(NL)), 0.0);
    through = clamp((uv.y - wind.a) / max(wind.g - wind.a, 1e-4), 0.0, 1.0);
    gust = wind.r;
    if (v <= 0.0) return vec4(0.0, 0.0, 0.0, 1.0);
    float s = clamp((uv.y - wind.g) * wind.b, 0.0, 3.0);
    float lean = wind.r * band.z * min(s * sqrt(s), 0.6 + 0.9 * s);
    return textureLod(uSlab[k], vec2(u - lean, v), 0.0);
}
vec4 slab(int k, vec2 uv) { float through, gust; return slab(k, uv, through, gust); }

// the mist and haze this line of sight has gone through by the time it is `through`
// of the way through slab k (k = NL: all of it, as far as the wood)
float airBefore(int k, float through, vec4 a0, vec4 a1) {
    float air[7] = float[7](a0.g, a0.b, a0.a, a1.r, a1.g, a1.b, a1.a);
    float sum = 0.0;
    for (int j = 5; j < min(k, 12); j++) sum += air[j - 5];
    if (k >= 5 && k < NL) sum += air[k - 5] * through;
    return sum;
}
#endif
