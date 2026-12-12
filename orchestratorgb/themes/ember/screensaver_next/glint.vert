// A glint on the picture: a grain of char on the bed's surface that glows when the place
// it sits on is roused. Each has its own threshold: with the air still only a few show,
// here and there, in the warm regions; a breath lights a scatter of them along its front;
// in a roar the dark faces of the logs are sown with them. Each wavers by itself, and
// they cool as the place cools. The lens spreads the ones out of focus thin.
#include "glow.glsl"
struct Glint { vec4 at; vec4 rnd; };
layout(std430, binding = 0) readonly buffer Glints { Glint glints[]; };
uniform vec2 uRes;
uniform vec2 uBakeSize;
uniform vec2 uShift;
uniform float uMargin;
uniform float uFocal;
uniform vec3 uLens;             // blur at infinity, focus distance, widest blur (picture heights, lumps, picture heights)
uniform sampler2D uHeat;        // r: how hot the bed is there now, g: the wind there
uniform float uRest;            // the bed's heat left alone
uniform float uWaver;           // a wrapped phase, 0..2 pi
uniform float uPower;           // a glint's light: this many pixels at full brightness (at 2160 lines)
out vec2 vAt;                   // pixels from its middle
out float vRadius;
out vec3 vColor;

void main() {
    Glint g = glints[gl_InstanceID];
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    vAt = vec2(0.0); vRadius = 1.0; vColor = vec3(0.0);
    if (g.at.z <= 0.0) return;
    vec4 heat = textureLod(uHeat, g.at.xy, 0.0);
    // how roused the place is, against this grain's own threshold
    float roused = 1.7 * (heat.r - uRest) + 1.5 * heat.g;
    float waver = sin(uWaver * floor(3.0 + 6.0 * g.rnd.z) + 6.2832 * g.rnd.w) * sin(uWaver * floor(2.0 + 4.0 * g.rnd.w) + 6.2832 * g.rnd.z);
    float T = 0.22 + 0.8 * (roused - (0.28 + 5.0 * g.rnd.x)) + 0.14 * waver;
    if (T <= -0.3) return;
    T = min(T, 0.62 + 0.30 * g.rnd.y);                        // red to orange: never the gold of the open cracks
    float px = uRes.y;
    float blur = min(abs(uLens.x * (1.0 - uLens.y / g.at.z)), uLens.z) * px;
    float core = 0.0010 * g.at.w * uFocal / g.at.z * px;         // a grain a few thousandths of a lump across
    float radius = sqrt(blur * blur + core * core) + 0.5;
    float scale = px / 2160.0;
    float share = min(uPower * scale * scale * g.at.w * g.at.w / (3.14159 * radius * radius), 1.0);
    if (share < 0.004) return;
    vColor = min(emberGlow(T), vec3(1.3)) * share * smoothstep(-0.3, 0.1, T);
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    vAt = corner * (2.2 * radius + 1.0);
    vRadius = radius;
    vec2 centre = g.at.xy * uBakeSize - uMargin - uShift;
    gl_Position = vec4((centre + vAt) / (0.5 * uRes) - 1.0, 0.0, 1.0);
}
