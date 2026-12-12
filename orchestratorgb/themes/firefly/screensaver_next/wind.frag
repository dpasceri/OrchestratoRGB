// The breeze for the slabs of grass that are pictures, worked out once a frame on a
// tiny picture: a row per slab, across the meadow's width (breeze.glsl).
#include "world.glsl"
#include "breeze.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;               // the whole picture
uniform float uZmid[NL];
uniform float uZfar[NL];
uniform float uZnear[NL];
void main() {
    int k = int(gl_FragCoord.y);
    float aspect = uRes.x / uRes.y;
    float sx = (uv.x * (1.0 + 2.0 * MARGIN) - MARGIN - 0.5) * aspect;
    float zm = uZmid[k], zf = uZfar[k];
    float sway = breeze(sx * zm / FOCAL, zm).x;
    float xf = sx * zf / FOCAL;
    float rootline = project(vec3(xf, ground(xf, zf) + 0.04, zf)).y + 0.5;
    float xn = sx * uZnear[k] / FOCAL;
    float nearline = project(vec3(xn, ground(xn, uZnear[k]) + 0.09, uZnear[k])).y + 0.5;     // (the top of the thatch of the slab in front)
    color = vec4(sway, rootline, zm / (FOCAL * 0.5), nearline);
}
