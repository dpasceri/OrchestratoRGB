// Every frame, twice as fine as the air's own grid: what the air carries. r: smoke,
// g: heat (what lifts the air, air_move.frag, and bends the light that passes through it).
// Both ride the air, thin away, and are fed where the picture says so: the bed warms the
// air over its glowing places, a flame is hot gas and leaves smoke where it burns out, and
// here and there a point of a log smoulders and lets a thread of smoke go.
#include "flame.glsl"
#include "air.glsl"
in vec2 uv;
out vec4 color;
uniform sampler2D uGas;
uniform sampler2D uVel;         // the air's velocity, picture heights a second
uniform sampler2D uHeat;        // the bed's heat (heat.frag): r how hot, g the wind there
uniform sampler2D uPos;         // b: 1 where there is bed
uniform vec2 uSpan;             // the grid's width and height, picture heights
uniform float uDt;
uniform vec2 uWind[5];          // the gusts at five places across the bed: push to the right, strength
uniform vec4 uSmoker[8];        // a smouldering point: x, y on the picture (picture heights from its centre), how strongly it smokes now, the thread's radius there
const float SMOKE_S = 7.0;      // seconds for smoke to thin away
const float HEAT_S = 1.5;       // ... and for hot air to cool
const float SPREAD = 1.6;       // how fast smoke spreads into its neighbouring cells, a second
const float BED_HEAT = 0.16;    // how fast the glowing bed warms the air over it

// What the air is given on its way from the picture point `a` to `b` (picture heights from the
// centre), tried at `steps` places along it: its smoke and heat are raised to what each place
// gives off. Only the flames and smouldering points whose reach the way crosses are looked at.
void feed(vec2 a, vec2 b, int steps, inout float smoke, inout float heat) {
    vec2 lo = min(a, b), hi = max(a, b);
    for (int k = 0; k < 6; k++) {
        if (uFlameTile[k].w <= 0.0) continue;
        vec4 base = uFlameBase[k];
        float wide = uFlameTile[k].x * base.z;                    // the tile's width on the picture
        if (hi.x < base.x - 0.5 * wide || lo.x > base.x + 0.5 * wide || hi.y < base.y - 0.2 * wide || lo.y > base.y + 1.8 * wide) continue;
        float soot = 0.0;
        for (int n = 1; n <= steps; n++) {
            vec2 burning = flameFuel(mix(a, b, float(n) / float(steps)), k);
            float fuel = burning.x;
            if (fuel <= 0.0) continue;
            heat = max(heat, 0.9 * smoothstep(0.0, 0.3, fuel));
            // where the last of the gas burns out, a little of it leaves as smoke (from the flame's
            // upper part: its foot stands clear)
            soot = max(soot, smoothstep(0.0, 0.07, fuel) * (1.0 - smoothstep(0.09, 0.30, fuel)) * smoothstep(0.10, 0.22, burning.y));
        }
        // ... in streaks, not as a sheet
        if (soot > 0.0) smoke = max(smoke, 0.10 * soot * smoothstep(0.1, 0.7, gnoise(vec3(b * vec2(46.0, 9.0) + float(k) * 7.0, uFlameT * 2.2))));
    }
    for (int i = 0; i < 8; i++) {
        vec4 s = uSmoker[i];
        float reach = 3.5 * s.w;                                  // (beyond it the thread is under a hundred-thousandth)
        if (s.z <= 0.0 || hi.x < s.x - reach || lo.x > s.x + reach || hi.y < s.y - reach || lo.y > s.y + reach) continue;
        for (int n = 1; n <= steps; n++) {
            vec2 d = mix(a, b, float(n) / float(steps)) - s.xy;
            float g = s.z * exp(-dot(d, d) / (s.w * s.w));
            smoke = max(smoke, g);
            heat = max(heat, 0.30 * g);
        }
    }
}

void main() {
    vec2 mid = airVel(uVel, uv - 0.5 * uDt * airVel(uVel, uv) / uSpan);
    vec2 from = uv - uDt * mid / uSpan;
    vec4 gas = vec4(0.0);
    if (from.x > 0.0 && from.x < 1.0 && from.y > 0.0 && from.y < 1.0) {
        gas = max(airRead(uGas, from), 0.0);
        // smoke spreads into the air round it: a thread widens as it climbs
        vec2 texel = 1.0 / vec2(textureSize(uGas, 0));
        vec4 round = 0.25 * (textureLod(uGas, from + vec2(texel.x, 0.0), 0.0) + textureLod(uGas, from - vec2(texel.x, 0.0), 0.0)
                           + textureLod(uGas, from + vec2(0.0, texel.y), 0.0) + textureLod(uGas, from - vec2(0.0, texel.y), 0.0));
        gas = mix(gas, round, 1.0 - exp(-uDt * SPREAD));
    }
    vec2 p = (uv - 0.5) * uSpan;
    float across = clamp(p.x * 1.45 + 2.0, 0.0, 3.999);
    float wind = mix(uWind[int(across)].y, uWind[int(across) + 1].y, fract(across));
    // (a gust tears smoke apart: it thins far faster in moving air)
    float smoke = gas.r * exp(-uDt * (1.0 / SMOKE_S + 2.2 * wind)), heat = gas.g * exp(-uDt / HEAT_S);
    float cover = clamp(textureLod(uPos, uv, 0.0).b, 0.0, 1.0);
    vec4 bed = textureLod(uHeat, uv, 0.0);
    heat += BED_HEAT * cover * (0.1 + smoothstep(0.35, 1.1, bed.r)) * uDt;
    // The air that is here now crossed several cells in this one step when a gust blows. It is fed at
    // every place it passed, not only where it stopped: fed at its stopping places alone, a thin
    // source leaves a row of separate puffs behind it, one a frame, that shows as a comb in the smoke.
    int passed = clamp(int(ceil(length((uv - from) * vec2(textureSize(uGas, 0))) / 1.5)), 1, 5);
    feed((from - 0.5) * uSpan, p, passed, smoke, heat);
    // it leaves the picture's top and sides into open air, never piling up against them
    vec2 edge = smoothstep(vec2(0.0), vec2(0.03), min(uv, 1.0 - uv) * vec2(uSpan.x / uSpan.y, 1.0));
    float open = min(edge.x, uv.y > 0.5 ? edge.y : 1.0);
    color = vec4(smoke * mix(exp(-uDt / 0.15), 1.0, open), heat, 0.0, 1.0);
}
