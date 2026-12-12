#include "world.glsl"
#include "layers.glsl"
in vec2 vAt;
in vec2 vTail;
flat in vec4 vShape;
flat in vec3 vDepth;
flat in vec2 vCentre;
flat in float vWarm;
flat in vec4 vMote;
out vec4 color;
uniform vec2 uRes;
uniform vec4 uMoon;
uniform vec4 uLens;
uniform sampler2D uTreesFar;
uniform sampler2D uStand;
uniform vec2 uTreeBand;
void main() {
    float disc = vShape.x, point = vShape.y, peak = vShape.z;
    // the short trail: how far this pixel is from where the firefly has just been
    float along = clamp(dot(vAt, vTail) / max(dot(vTail, vTail), 1e-12), 0.0, 1.0);
    float d = length(vAt - vTail * along);
    float fade = (1.0 - along) * (1.0 - along);
    float light = peak * exp(-d * d / (point * point)) * fade;         // in focus: a point
    if (disc > point) {
        // out of focus, as a lens draws a point of light: a disc that is not solid, a
        // little brighter toward its rim, its edge cut soft; and squeezed toward the
        // picture's edge, where the lens's own barrel shades it
        float soft = max(0.11 * disc, point);
        float body = 1.0 - smoothstep(disc - soft, disc + soft, d);
        vec2 eye = vAt + normalize(vCentre + 1e-5) * disc * 0.42 * dot(vCentre, vCentre);
        body *= 1.0 - smoothstep(disc * 1.02 - soft, disc * 1.02 + soft, length(eye));
        float q = d / disc;
        float rim = 0.60 + 0.40 * smoothstep(0.35, 0.95, q) - 0.08 * exp(-pow((q - 0.55) / 0.12, 2.0));
        light = mix(light, peak * body * rim, smoothstep(1.0, 2.2, disc / point));
    }
    float h = d / uLens.w;
    light += vShape.w * fade / pow(1.0 + h * h, 1.5) * clamp(1.0 - d / (uLens.w * 5.0 + disc), 0.0, 1.0);
    if (light < 2e-5) discard;

    // what stands between it and the lens
    vec2 uv = gl_FragCoord.xy / uRes;
    // Motes are the last, additive pass. Leave the disc to the moon.
    vec2 dm = (uv - 0.5) * vec2(uRes.x / uRes.y, 1.0) - uMoon.xy;
    if (dot(dm, dm) < uMoon.z * uMoon.z) discard;
    float through = 1.0;
    int k = int(vDepth.x);
    for (int n = 0; n < k && n < NL; n++) if (!liveSlab(n)) through *= 1.0 - slab(n, uv).a;
    if (k >= 0 && k < NL && !liveSlab(k)) through *= 1.0 - slab(k, uv).a * vDepth.y;
    if (uLive > 0 && vDepth.z > LIVE_Z0 && uv.y < uLayerTop) {
        // the live grass: beyond all of it, what its blades leave open; among it, hidden where a blade is nearer
        vec2 at = vec2(uv.x, uv.y / uLayerTop);
        if (vDepth.z >= LIVE_Z1 || LIVE_Z0 / vDepth.z < textureLod(uCover, at, 0.0).r - 0.004)
            through *= 1.0 - textureLod(uLayer, at, 0.0).a;
    }
    if (k >= 5) {
        through *= exp(-airBefore(k, vDepth.y, textureLod(uAir0, uv, 0.0), textureLod(uAir1, uv, 0.0)));
        float v = (uv.y - uTreeBand.x) * uTreeBand.y;
        if (vDepth.z > 66.0 && v > 0.0) through *= 1.0 - textureLod(uStand, vec2(uv.x, v), 0.0).a;
        if (vDepth.z > 118.0 && v > 0.0) through *= 1.0 - textureLod(uTreesFar, vec2(uv.x, v), 0.0).a;
    }
    float hot = clamp(light / 3.0, 0.0, 1.0);
    vec3 tint = vMote.a > 0.5 ? vMote.rgb : p3(mix(FLY_P3, HOT_P3, clamp(hot * .83 + .54 * vWarm + .14, 0.0, 1.0)));
    color = vec4(tint * (light * through), 0.0);
}
