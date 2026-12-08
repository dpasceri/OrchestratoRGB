// Under a slab's blades: the body of the meadow there, solid up to the top of the
// thatch along the slab's far edge. Drawn once, before the blades.
#include "lib/noise.glsl"
#include "world.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;
uniform vec2 uBakeBand;
uniform vec2 uZ;
void main() {
    float aspect = uRes.x / uRes.y;
    vec2 p = vec2((uv.x * (1.0 + 2.0 * MARGIN) - MARGIN - 0.5) * aspect, mix(uBakeBand.x, uBakeBand.y, uv.y) - 0.5);
    float x = p.x * uZ.y / FOCAL;
    float thatch = 0.04 + 0.06 * vnoise(vec2(x * 2.3, uZ.y));
    float top = project(vec3(x, ground(x, uZ.y) + thatch, uZ.y)).y;
    float a = clamp((top - p.y) * uRes.y + 0.5, 0.0, 1.0);
    // not bare earth: the meadow's own mass, taking light about as its blades do
    float streak = vnoise(vec2(p.x * uRes.y * 0.33, p.y * uRes.y * 0.035));
    float fine = vnoise(vec2(p.x * uRes.y * 0.9, p.y * uRes.y * 0.11 + 9.0));
    color = vec4(0.012 * fine * fine, 0.20 * (0.3 + streak) * (0.5 + fine), 0.0, 1.0) * a;
}
