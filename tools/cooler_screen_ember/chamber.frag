// The heart's chamber behind the flock: smoke drifting up through it, lit from below by the
// glow of the coals and from within by the embers themselves (uLight, their light spread
// wide). Everything in the loop repeats exactly over it. In the roar, flames leap up from the
// bed with the roar's own shape (uFlare: up as the cooler's lights flare, gone before the
// clip ends), as the fans' flames climb their columns.
#include "common.glsl"
uniform float uS;           // the flock's own time, s
uniform float uP;           // the loop, s
uniform float uCoals;       // the coals' glow: 1 in the loop; it sinks as the knot draws in, flares in the roar
uniform float uFlare;       // 0..1: how hot that flare burns
uniform float uU;           // s into the roar's clip (below 0: the loop)
uniform float uLit;         // how much the embers' own light, spread wide, lights the smoke
uniform sampler2D uLight;
in vec2 uv;
out vec4 fragColor;
void main() {
    vec2 p = (uv - 0.5) * 2.0;
    float s = uS / uP;
    float rise = 4.0 * s;                                   // whole lattice cells a loop
    float w = pfbm(vec3(p.x * 1.1 + 5.0, p.y * 0.9 - rise, s * 2.0), ivec3(0, 2, 2), 2, 0.5);
    float smoke = smoothstep(-0.55, 0.55, pfbm(vec3(p.x * 1.6 + 0.9 * w + 9.0, p.y * 1.3 - 2.0 * rise + 0.8 * w, s * 3.0),
                                               ivec3(0, 4, 3), 2, 0.5));
    float foot = smoothstep(1.15, -1.0, p.y);
    float flick = 0.88 + 0.07 * sin(TAU * 3.0 * s + 1.7 * p.x) + 0.05 * sin(TAU * 7.0 * s - 2.3 * p.x + 1.0);
    // the fire below is not even: brighter places drift along it and change as the loop goes round
    float under = 0.5 + 0.5 * pfbm(vec3(p.x * 1.3 + 2.0, p.y * 0.5 + 4.0, s * 3.0), ivec3(0, 0, 3), 2, 0.5);
    vec3 coals = ember(0.40 + 0.30 * uFlare + 0.10 * under) * (foot * foot) * uCoals * flick * (0.70 + 0.60 * under);
    vec3 lit = texture(uLight, uv).rgb;
    float density = 0.22 + 0.78 * smoke;
    vec3 c = density * (1.0 * coals + uLit * lit) + (0.09 + 0.10 * (1.0 - foot)) * density * ember(0.16);
    // the roar: flames leap up from the bed while it flares, as the fans' flames climb their columns
    if (uFlare > 0.001) {
        float tt = max(uU, 0.0);
        float n = 0.5 + 0.5 * pfbm(vec3(p.x * 2.6 + 31.0, p.y * 1.3 - tt * 1.7, tt * 0.6), ivec3(0), 3, 0.55);
        // how high they climb: from the rim to above the middle, higher on one side than the other
        float reach = -1.0 + 1.1 * uFlare + 0.35 * uFlare * pnoise(vec3(p.x * 1.4 + 7.0, tt * 0.5, 0.5), ivec3(0));
        float body = (reach - p.y) / (0.45 + 0.5 * uFlare) + 2.0 * (n - 0.5);   // above 0: inside the flames
        float f = smoothstep(0.0, 0.22, body);
        float core = smoothstep(0.35, 1.3, body);
        c += 0.9 * ember(0.42 + 0.55 * core + 0.2 * uFlare) * f * (0.55 + 0.65 * n) * uFlare;
    }
    fragColor = vec4(c, 1.0);
}
