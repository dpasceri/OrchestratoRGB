// The pool's rings, part 1: a box on the pool's map round each landing whose rings
// are still running. One instance per landing a drip can have (NRING each).
#include "pool.glsl"
uniform sampler2D uPose;
uniform sampler2D uEvents;   // per drip, per landing: seconds since, the body's radius, its speed
uniform vec3 uCam;
flat out vec4 vRing;         // seconds since, radius, speed
flat out vec2 vAt;           // the landing, from the eye
out vec2 vMap;
void main() {
    int site = gl_InstanceID / NRING, k = gl_InstanceID - site * NRING;
    vec4 ev = texelFetch(uEvents, ivec2(site, k), 0);
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    vRing = ev; vAt = vec2(0.0); vMap = vec2(0.0);
    if (ev.x <= 0.0 || ev.x >= RING_LIFE) return;
    vec2 at = texelFetch(uPose, ivec2(site, 0), 0).xy - uCam.xz;
    vec4 clip;
    float reach = max(RING_SPEED * ev.x + 1.3 * ev.y, ev.x < 4.0 * CROWN_FADE ? (2.0 + CROWN_SPEED * ev.x / ev.y) * ev.y : 0.0);
    if (!mapBox(at, reach, gl_VertexID, vMap, clip)) return;
    vAt = at;
    gl_Position = clip;
}
