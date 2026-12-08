// Who is in front, part 1: a box on the picture round each round part of each drip.
// One instance per part (drip = instance / MSEG); the fragment shader finds the exact
// surface inside the box.
#include "geo.glsl"
uniform vec2 uRes;
flat out ivec2 vWho;
void main() {
    int site = gl_InstanceID / MSEG, j = gl_InstanceID - site * MSEG;
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    vWho = ivec2(site, j);
    if (float(j) >= pose(site, 1).x) return;
    vec4 hd = pose(site, 0), s0 = pose(site, HEAD + 2 * j);
    float C = pose(site, HEAD + 2 * j + 1).x, L = s0.y - s0.x;
    float widest = max(C, C + s0.w * L + s0.z * L * L);                  // its greatest radius squared: at an end, or between
    if (s0.z < 0.0) { float yv = -s0.w / (2.0 * s0.z); if (yv > 0.0 && yv < L) widest = max(widest, C - s0.w * s0.w / (4.0 * s0.z)); }
    float rad = sqrt(max(widest, 0.0)) * 1.01 + 1e-4;
    // the box round it in the room, and the box round that on the picture
    vec3 mid = vec3(hd.x, 0.5 * (s0.x + s0.y), hd.y) - uCam, half_ = vec3(rad, 0.5 * L, rad);
    vec2 lo = vec2(1e9), hi = vec2(-1e9);
    for (int i = 0; i < 8; i++) {
        vec3 q = toPicture(mid + half_ * (vec3(i & 1, (i >> 1) & 1, i >> 2) * 2.0 - 1.0));
        if (q.z < 0.1) return;
        lo = min(lo, q.xy); hi = max(hi, q.xy);
    }
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    vec2 p = mix(lo - 1.5 / uRes.y, hi + 1.5 / uRes.y, corner);
    gl_Position = vec4(p / vec2(0.5 * uRes.x / uRes.y, 0.5), 0.0, 1.0);
}
