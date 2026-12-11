#include "lib/shape.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;
uniform float uTime;
uniform float uLevels[6];
uniform int uCount;
void main() {
    float aspect = uRes.x / uRes.y;
    vec2 p = (uv - 0.5) * vec2(aspect, 1.0);
    // the row drifts a little so nothing bright sits on the same pixels
    p -= 0.03 * vec2(sin(uTime * 0.21), cos(uTime * 0.17));
    bool pair = uCount <= 2;                     // two big discs side by side: left against right
    // small on purpose: an OLED reaches its peak only on small bright areas, like the sparks
    float gap = pair ? 0.30 : 0.32, radius = pair ? 0.10 : 0.085;
    vec3 c = vec3(0.0);
    for (int i = 0; i < uCount; i++) {
        vec2 centre = vec2((float(i) - 0.5 * float(uCount - 1)) * gap, pair ? 0.0 : 0.05);
        c += vec3(uLevels[i]) * edge(sdCircle(p - centre, radius));
        if (pair) continue;
        for (int d = 0; d <= i; d++) {           // i + 1 small dots: the disc's number
            vec2 dot_at = centre + vec2((float(d) - 0.5 * float(i)) * 0.036, -0.16);
            c += vec3(0.5) * edge(sdCircle(p - dot_at, 0.010));
        }
    }
    color = vec4(c, 1.0);
}
