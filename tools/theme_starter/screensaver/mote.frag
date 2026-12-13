#include "lib/color.glsl"
in vec2 local;
in float glint;
out vec4 color;
uniform float uDt;
uniform float uHeadroom;
void main() {
    float d = length(local);
    float core = smoothstep(1.0, 0.0, d);
    // drawn into a trail that keeps what it is given: scale by dt so a faster frame
    // rate does not pile up more light
    vec3 warm = p3rgb8(255.0, 170.0, 60.0) * (0.6 * uHeadroom);
    color = vec4(warm * core * core * glint * glint * uDt * 12.0, 1.0);
}
