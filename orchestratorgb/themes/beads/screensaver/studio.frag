// The studio as a small picture: every direction's light, so that a ray which leaves
// the liquid looks its light up once instead of asking every lamp. Laid out as an
// octahedron unfolded into a square (studio.glsl); the lamps are soft boxes far away.
#include "studio.glsl"
in vec2 uv;
out vec4 color;
uniform vec4 uLc[NL];        // each light: the way to its middle, corner roundness
uniform vec4 uLu[NL];        // its "across" axis, half width (as a tangent)
uniform vec4 uLw[NL];        // its "up" axis, half height
uniform vec4 uLe[NL];        // its light, edge softness
uniform float uLf[NL];       // how far it falls off from its middle (0 = even)
void main() {
    vec3 d = fromOcta(uv), sum = vec3(0.0);
    for (int i = 0; i < NL; i++) {
        float c = dot(d, uLc[i].xyz);
        if (c <= 0.03) continue;
        vec2 q = vec2(dot(d, uLu[i].xyz), dot(d, uLw[i].xyz)) / c;
        vec2 size = vec2(uLu[i].w, uLw[i].w);
        float round_ = min(size.x, size.y) * uLc[i].w;
        vec2 a = abs(q) - (size - round_);
        float dist = length(max(a, 0.0)) + min(max(a.x, a.y), 0.0) - round_;
        float e = uLe[i].w * min(size.x, size.y);
        vec2 u = q / size;
        sum += uLe[i].rgb * smoothstep(e, -e, dist) * (1.0 - uLf[i] * min(dot(u, u), 1.0));
    }
    color = vec4(sum, 1.0);
}
