#include "lib/noise.glsl"
#include "lib/color.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;
uniform float uTime;
void main() {
    vec2 p = (uv - 0.5) * vec2(uRes.x / uRes.y, 1.0);          // centred, 1.0 = the picture's height
    float haze = fbm(vec3(p * 1.4, uTime * 0.05), 4, 0.5);
    vec2 lamp = vec2(0.9 * sin(uTime * 0.11), 0.25 * sin(uTime * 0.07));
    float light = 0.05 / (0.02 + dot(p - lamp, p - lamp));
    color = vec4(p3rgb8(20.0, 60.0, 160.0) * (0.02 * haze * haze + 0.004 * light * haze), 1.0);
}
