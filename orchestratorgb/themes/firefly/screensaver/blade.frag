// What a plant keeps for the night, per pixel (all times its cover, so the slab can
// be laid over what is behind it):
//   r  how it takes the moon: the lit edge, the glint where it arcs over
//   g  how it takes a firefly's light
//   b  dew: small beads that throw a point of light back
//   a  how much of the pixel it covers
#include "lib/hash.glsl"
in float vD;
in float vHw;
in float vS;
in float vTh;
in float vFace;
in float vMoonSide;
in vec4 vRnd;
flat in int vKind;
flat in uint vId;
out vec4 color;
uniform float uDew;           // 1 where the slab is sharp enough for a bead of dew to be a point, else 0
uniform float uMoonShare;     // far slabs are clumps, not blades: they take less of the moon

void main() {
    float hw = vHw;
    if (vKind == 2 && vS > 0.80)                                       // the seed head's awns
        hw *= 0.5 + 0.95 * hash1u(vId * 977u + uint(vS * 260.0));
    float a = clamp(0.5 + hw - abs(vD), 0.0, 1.0) * min(1.0, 2.0 * hw / (0.5 + hw));
    if (a <= 0.0) discard;
    float across = clamp(vD / max(hw, 0.5), -1.0, 1.0);
    float thin = smoothstep(2.2, 0.8, hw);                             // too narrow to have two edges: all edge

    // the lit edge: never thinner than a pixel and a half, so it does not bead along the blade or
    // crawl when the wind leans the picture
    float band = max(0.30, 1.5 / max(hw, 1.0));
    float rim = pow(smoothstep(1.0 - band, 1.0, abs(across)), 1.5) * mix(0.22, 1.0, step(0.0, across * vMoonSide));
    rim = mix(rim, 0.30, thin);
    float glint = exp(-pow((vTh - 1.0) / 0.2, 2.0)) * vFace * (1.0 - 0.7 * abs(across));
    float up = smoothstep(0.05, 0.6, vS);
    float keen = vRnd.x * vRnd.x;                                      // most blades barely catch it; a few do
    float moon = up * (0.012 + keen * (0.05 + 0.85 * rim) + 1.6 * keen * glint) * uMoonShare;
    if (vKind == 0) moon *= 0.45;
    if (vKind == 2) moon = (0.03 + 0.30 * rim * step(0.80, vS) + 0.20 * rim) * uMoonShare;

    float rib = 1.0 - 0.25 * exp(-pow(across / 0.18, 2.0));
    float vein = 0.86 + 0.28 * hash1u(vId * 53u + uint((across + 1.0) * 3.5));
    float fly = (0.10 + 0.90 * vRnd.y * vRnd.y) * mix(0.10, 1.0, smoothstep(0.0, 0.75, vS))      // dark down in the thatch
              * rib * vein * (0.75 + 0.5 * across * across);
    if (vKind == 0) fly *= 0.7;
    if (vKind == 2) fly = vS > 0.80 ? 0.55 : 0.3;

    float dew = 0.0;
    if (vKind == 1 && uDew > 0.0) {
        float cell = floor(vS * 34.0);
        vec3 h = hash3u(vId * 131u + uint(cell) * 7u + 3u);
        if (h.x < 0.014 * uDew) {
            vec2 d = vec2((fract(vS * 34.0) - 0.5) * 2.0, across - (h.y * 1.4 - 0.7));
            dew = (0.35 + 0.65 * h.z) * smoothstep(1.0, 0.2, length(d * vec2(1.0, 1.6)));
        }
    }
    color = vec4(min(moon, 1.0), min(fly, 1.0), dew, 1.0) * a;
}
