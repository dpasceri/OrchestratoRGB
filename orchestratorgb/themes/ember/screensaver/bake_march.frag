// Bake, once: where each pixel's line of sight meets the coal bed.
// Out: the point (xyz) and its distance along the camera's axis (a); the sky is a = FAR.
#include "scene.glsl"
out vec4 color;
uniform vec2 uBakeSize;
uniform float uPicH;            // pixels in one picture height
const float FAR = 1e4;
const float T_MAX = 26.0;

void main() {
    vec2 p = (gl_FragCoord.xy - 0.5 * uBakeSize) / uPicH;
    vec3 ro = uCamPos, rd = camRay(p);
    color = vec4(0.0, 0.0, 0.0, FAR);
    float t = 0.0;
    if (ro.y > Y_TOP) {
        if (rd.y >= 0.0) return;
        t = (Y_TOP - ro.y) / rd.y;
    }
    bool hit = false;
    for (int i = 0; i < 420; i++) {
        vec3 q = ro + rd * t;
        float d = mapFine(q);
        if (d < 0.00022 * t) { hit = true; break; }
        t += d * (gD1 > 0.2 ? 0.85 : 0.5);
        if (t > T_MAX || (q.y > Y_TOP && rd.y > 0.0)) break;
    }
    if (!hit) return;
    vec3 q = ro + rd * t;
    color = vec4(q, camDepth(q));
}
