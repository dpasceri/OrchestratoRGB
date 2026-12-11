#include "lib/noise.glsl"
struct Mote { float x, y, size, phase; };
layout(std430, binding = 0) readonly buffer Motes { Mote motes[]; };
uniform vec2 uRes;
uniform float uTime;
out vec2 local;            // -1..1 across the sprite
out float glint;
void main() {
    Mote m = motes[gl_InstanceID];
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    float aspect = uRes.x / uRes.y;
    // where the mote is: its home, carried along a slow flow (in picture heights)
    vec2 home = (vec2(m.x, m.y) - 0.5) * vec2(aspect, 1.0);
    vec2 pos = home + 0.08 * curl(home * 1.5 + m.phase * 7.0, uTime * 0.05)
             + vec2(0.0, 0.03 * sin(uTime * 0.3 + m.phase * 6.2832));
    float radius = 0.004 * m.size;                               // in picture heights: same look at any size
    local = corner;
    glint = 0.5 + 0.5 * sin(uTime * (0.6 + m.phase) + m.phase * 40.0);
    gl_Position = vec4((pos + corner * radius) / vec2(aspect, 1.0) * 2.0, 0.0, 1.0);
}
