// A firefly's light where it falls on the live grass: drawn into a small map of that
// ground (live.glsl), a patch round the spot the firefly is over. The grass reads
// it plant by plant, so a flash lights the blades that are truly beside it and no
// others, however they lie on the picture.
#include "world.glsl"
#include "live.glsl"
#include "flies.glsl"
uniform vec2 uPoolM;             // x: metres at which the light has fallen to half, y: metres the patch runs out to
out vec2 vAt;                    // this corner's place on the map
flat out vec4 vFly;              // x, z (metres), its height over the ground, its light
void main() {
    Fly f = flies[gl_InstanceID];
    float glow = f.lamp.w * f.more.w, z = f.pos.z, reach = uPoolM.y;
    if (glow < 0.003 || z < ZG0 || z > ZG1 + reach) { gl_Position = vec4(3.0, 3.0, 3.0, 1.0); return; }
    vec2 c = groundUV(f.pos.x, z);
    float near = max(z - reach, 0.6 * ZG0);
    vec2 half_ = vec2(reach * (1.0 + abs(f.pos.x) / z) * FOCAL / (near * ASPECT * GW), reach / (near * LOGZG));
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    vAt = c + corner * half_;
    vFly = vec4(f.pos.x, z, f.pos.y, glow);
    gl_Position = vec4(vAt * 2.0 - 1.0, 0.0, 1.0);
}
