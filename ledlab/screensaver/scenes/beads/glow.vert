// Light in the pool, part 1: two soft discs per drip on the pool's map.
//   0: the light a falling bead gathers. A bead is a lens: the light from above comes
//      to a point a little way under it, so the disc on the pool shrinks and
//      brightens as the bead comes down, is a spark for a moment, and opens again.
//   1: what a landed bead leaves: its colour, soaking outward and fading.
#include "pool.glsl"
uniform sampler2D uPose;
uniform sampler2D uEvents;
uniform vec3 uCam;
flat out vec4 vSpot;         // radius, light, place on the fade, kind
flat out vec2 vAt;
out vec2 vMap;
void main() {
    int site = gl_InstanceID >> 1, kind = gl_InstanceID & 1;
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    vSpot = vec4(0.0); vAt = vec2(0.0); vMap = vec2(0.0);
    vec4 look = texelFetch(uPose, ivec2(site, 2), 0);
    float radius, light, hue;
    if (kind == 0) {
        vec4 ev = texelFetch(uEvents, ivec2(site, NRING), 0);            // the bead's middle over the pool, its radius, its height
        if (ev.x < 0.0) return;
        float focus = LENS_FOCUS * ev.y;
        radius = ev.y * (abs(ev.x - focus) / focus + 0.07);
        if (radius > 2.2 * ev.y) return;
        light = min(SPOT_LIGHT * ev.y * ev.y / (radius * radius), SPOT_MOST);
        hue = look.x + mix(C_TOP, C_BOT, clamp((Y_CEIL - ev.z) / (Y_CEIL - Y_POOL), 0.0, 1.0));
    } else {
        vec4 ev = texelFetch(uEvents, ivec2(site, 0), 0);                // seconds since the bead landed, its radius
        if (ev.x <= 0.0 || ev.x > STAIN_LIFE) return;
        radius = ev.y * (1.2 + 1.5 * sqrt(ev.x));
        light = STAIN_LIGHT * min(ev.x / 0.4, 1.0) * exp(-ev.x / STAIN_FADE) * smoothstep(STAIN_LIFE, STAIN_LIFE - 2.0, ev.x)
                * ev.y * ev.y / (radius * radius) * min(ev.y / 0.05, 1.5);
        hue = look.x + C_BOT + 0.08;
    }
    vec2 at = texelFetch(uPose, ivec2(site, 0), 0).xy - uCam.xz;
    vec4 clip;
    if (!mapBox(at, radius * (kind == 0 ? 1.0 : 1.6), gl_VertexID, vMap, clip)) return;
    vSpot = vec4(radius, light, hue, float(kind)); vAt = at;
    gl_Position = clip;
}
