// The last step: the scene's linear light becomes the signal the screen takes.
// HDR: BT.2020 primaries, PQ curve, 10 bits. SDR and previews: sRGB, 8 bits.
#include "lib/color.glsl"
#include "lib/hash.glsl"
in vec2 uv;
out vec4 color;
uniform sampler2D uScene;
uniform sampler2D uBloom;
uniform float uBloomAmount;
uniform float uFade;          // 0 black .. 1 the scene
uniform float uHeadroom;      // how many times the desktop's white the screen can show
uniform float uReference;     // nits of 1.0
uniform float uLevels;        // 1023 for 10 bits, 255 for 8
uniform int uMode;            // 0 HDR signal, 1 SDR picture, 2 brightness zones, 3 hard clip at white
uniform int uKeepBlack;       // leave exact black off, including after the dither
uniform int uFlip;
uniform int uFrame;

vec3 pq(vec3 nits) {
    vec3 y = pow(clamp(nits / 10000.0, 0.0, 1.0), vec3(0.1593017578125));
    return pow((0.8359375 + 18.8515625 * y) / (1.0 + 18.6875 * y), vec3(78.84375));
}
// noise of one code value, triangular, different every frame: hides the steps between
// neighbouring code values without ever being visible itself
vec3 dither() {
    uvec3 a = pcg3(uvec3(gl_FragCoord.xy, uFrame)), b = pcg3(a + 0x9e3779b9u);
    return (vec3(a) + vec3(b)) * (1.0 / 4294967296.0) - 1.0;
}
void main() {
    vec2 p = uFlip == 1 ? vec2(uv.x, 1.0 - uv.y) : uv;
    vec3 c = textureLod(uScene, p, 0.0).rgb;
    if (uBloomAmount > 0.0) c += uBloomAmount * textureLod(uBloom, p, 0.0).rgb;
    // In the moon's shadow a positive half-step of noise would round
    // even a zero channel up to one. Leave all other pixels dithered.
    if (uKeepBlack != 0 && all(equal(c, vec3(0.0)))) {
        color = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    c *= uFade;
    if (uMode == 0) {
        c = max(mat3(0.6274, 0.0691, 0.0164, 0.3293, 0.9195, 0.0880, 0.0433, 0.0114, 0.8956) * c, 0.0);
        float peak = max(c.r, max(c.g, c.b)), knee = 0.82 * uHeadroom;
        if (peak > knee) {           // the last stretch to the screen's limit bends instead of clipping
            float span = uHeadroom - knee;
            c *= (knee + span * (1.0 - exp(-(peak - knee) / span))) / peak;
        }
        color = vec4(pq(c * uReference) + dither() / uLevels, 1.0);
    } else if (uMode == 2) {
        float y = luma(max(c, 0.0));
        vec3 zone = y < 0.002 ? vec3(0.0) : y < 0.05 ? vec3(0.05, 0.05, 0.30) : y < 0.25 ? vec3(0.0, 0.35, 0.45)
                  : y < 1.0 ? vec3(0.1, 0.6, 0.1) : y < 2.0 ? vec3(0.9, 0.85, 0.1) : y < 0.9 * uHeadroom ? vec3(1.0, 0.45, 0.0)
                  : vec3(1.0, 0.0, 0.6);
        color = vec4(zone, 1.0);
    } else {
        c = max(c, 0.0);
        if (uMode == 1) {            // an SDR picture: highlights roll off toward white, colours kept
            float peak = max(c.r, max(c.g, c.b));
            if (peak > 0.0) c *= (1.0 + peak / (uHeadroom * uHeadroom)) / (1.0 + peak);
        }
        color = vec4(linearToSrgb(min(c, 1.0)) + dither() / uLevels, 1.0);
    }
}
