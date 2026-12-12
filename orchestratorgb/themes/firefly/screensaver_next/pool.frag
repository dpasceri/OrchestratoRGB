//   r  the light on the thatch (0.1 m up)      g  on the blades' tips (0.6 m up)
//   b a  which way it comes from at the tips: across (+ from the right), and in depth (+ from beyond)
#include "world.glsl"
#include "live.glsl"
in vec2 vAt;
flat in vec4 vFly;
out vec4 color;
uniform vec2 uPoolM;
void main() {
    vec2 d = vFly.xy - groundXZ(vAt);
    float d2 = dot(d, d), r2 = uPoolM.x * uPoolM.x;
    float edge = clamp(1.0 - d2 / (uPoolM.y * uPoolM.y), 0.0, 1.0);
    float low = vFly.z - 0.1, high = vFly.z - 0.6;
    float glow = vFly.w * edge * edge;
    float tips = glow * r2 / (r2 + d2 + high * high);
    color = vec4(glow * r2 / (r2 + d2 + low * low), tips, tips * d * inversesqrt(d2 + 0.01));
}
