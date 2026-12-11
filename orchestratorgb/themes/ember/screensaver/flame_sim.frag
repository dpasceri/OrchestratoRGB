// Every frame: the flames' gas, one small tile per flame. Each texel holds the gas
// that is there now: r how much of it is still to burn (it leaves the seam with about 1
// and is spent at 0),
// g how long ago it left the seam (seconds), b which point of the seam it left from
// (lumps). The gas is carried up by its own rising, faster the higher it gets, and
// pushed about by eddies that grow with height; nothing here is a drawn shape.
#include "lib/noise.glsl"
in vec2 uv;
out vec4 color;
uniform sampler2D uLast;
uniform float uDt;
uniform float uFlameT;               // the flames' clock (wrapped; flames are out when it wraps)
uniform vec4 uTileA[6];              // how strongly the seam burns now (0..1), how high its gas burns (lumps), lean, the tile's width (lumps)
uniform vec4 uTileB[6];              // a random number, speed the gas leaves the seam at (lumps a second), half length of the seam, how hard the air blows on it (0..1)
const float TILES = 6.0;
const float FOOT = 0.2;               // the seam lies this far up the tile (in tile widths): room under it for the lens's blur

void main() {
    float fx = uv.x * TILES;
    int k = min(int(fx), 5);
    float tx = fract(fx);
    vec4 A = uTileA[k], B = uTileB[k];
    float wide = A.w, seed = B.x, speed = B.y;
    vec2 p = vec2((tx - 0.5) * wide, (uv.y * 2.0 - FOOT) * wide);  // lumps from the middle of the seam
    // the gas's own motion: it rises faster the higher it is (it is lighter than the air),
    // is drawn in toward its middle low down, and is thrown about more and more as it climbs
    float rise = speed * (0.7 + 2.2 * p.y);
    float ride = (p.y - 1.2 * speed * uFlameT);
    float eddy = 0.55 * gnoise(vec3(p.x * 9.0 + seed, ride * 5.0, uFlameT * 2.5 + seed))
               + 0.30 * gnoise(vec3(p.x * 21.0 - seed, ride * 11.0, uFlameT * 4.0))
               + 0.45 * gnoise(vec3(p.x * 3.0 + seed * 2.0, ride * 2.2, uFlameT * 1.6));
    float eddyUp = gnoise(vec3(p.x * 13.0 + 7.0, ride * 7.0 + seed, uFlameT * 3.0));
    float wild = (0.10 + 3.6 * p.y) * (1.0 + 1.6 * B.w);
    vec2 vel = vec2(speed * wild * eddy - 1.2 * speed * p.x * exp(-p.y * 5.0) + A.z * speed * (0.2 + 1.6 * p.y),
                    rise * (1.0 + 0.25 * wild * eddyUp));
    vec2 from = p - vel * uDt;
    vec2 fromTile = vec2(from.x / wide + 0.5, (from.y / wide + FOOT) * 0.5);
    vec4 gas = vec4(0.0);
    if (fromTile.x > 0.0 && fromTile.x < 1.0 && from.y > 0.0)
        gas = textureLod(uLast, vec2((float(k) + fromTile.x) / TILES, fromTile.y), 0.0);
    float fuel = gas.r, age = gas.g + uDt, seamX = gas.b;
    // it burns at a steady rate, so it shines nearly to the end and then is gone: by the
    // time it has climbed A.y it is spent. Gas from some moments and some points of the
    // seam burns faster: where that gas is under slower gas, the flame tears and its tip
    // goes on alone.
    float high = max(A.y, 0.03);
    float climb = log((0.7 + 2.2 * high) / 0.7) / (2.2 * speed);              // seconds to reach that height
    float born = uFlameT - age;
    // (some of that unevenness belongs to the gas itself, some to where it is now, so a
    // tear is ragged and slanted, never a clean cut across)
    float early = 0.5 + 0.5 * (0.5 * gnoise(vec2(seamX * 42.0 + seed * 3.0, born * 11.0))
                             + 0.5 * gnoise(vec3(p.x * 22.0 + seed, ride * 10.0, uFlameT * 3.0)));
    fuel = max(fuel - uDt / climb * (0.40 + 0.85 * early * early), 0.0);
    // the seam: gas leaves it in one or two pockets that wander along it, in quick puffs
    float band = speed * 0.7 * uDt + 2.5 * wide / 256.0;
    if (p.y >= 0.0 && p.y < band) {
        float since = p.y / (speed * 0.7), then = uFlameT - since;
        float source = 0.0;
        for (int i = 0; i < 2; i++) {
            float fi = float(i);
            float at = B.z * 1.6 * gnoise(vec2(then * 0.33 + fi * 9.1, seed + fi));
            float size = (0.034 + 0.016 * fi) * (1.0 + 0.35 * B.w);
            // the first pocket burns as long as the seam does; the second comes and goes beside it
            float on = i == 0 ? 0.8 + 0.2 * gnoise(vec2(then * 0.9, seed + 2.0))
                              : smoothstep(0.0, 0.4, gnoise(vec2(then * 0.7 + 5.3, seed + 2.0)) + 0.6 * B.w);
            source += on * exp(-(p.x - at) * (p.x - at) / (size * size));
        }
        float puff = 0.70 + 0.30 * gnoise(vec2(then * 13.0, seed + 5.0));
        source = (1.0 - exp(-1.3 * source)) * 1.25 * puff * A.x;          // two pockets side by side run together, but never to a flat top
        if (source > fuel) { fuel = source; age = since; seamX = p.x; }
    }
    fuel *= smoothstep(0.0, 0.07, tx) * smoothstep(1.0, 0.93, tx) * smoothstep(1.0, 0.94, uv.y) * step(0.0, p.y);
    color = vec4(fuel, age, seamX, 1.0);
}
