// Bloom, going down: each level is half the size of the one before, taken with a
// 13-tap filter that does not shimmer when small bright things move.
in vec2 uv;
out vec4 color;
uniform sampler2D uSrc;
uniform vec2 uTexel;          // one texel of uSrc
uniform int uFirst;           // the first step calms single very bright pixels
vec3 tap(vec2 o) { return max(textureLod(uSrc, uv + o * uTexel, 0.0).rgb, 0.0); }
float calm(vec3 c) { return 1.0 / (1.0 + dot(c, vec3(0.2126, 0.7152, 0.0722))); }
void main() {
    vec3 a = tap(vec2(-2, 2)), b = tap(vec2(0, 2)), c = tap(vec2(2, 2));
    vec3 d = tap(vec2(-2, 0)), e = tap(vec2(0, 0)), f = tap(vec2(2, 0));
    vec3 g = tap(vec2(-2, -2)), h = tap(vec2(0, -2)), i = tap(vec2(2, -2));
    vec3 j = tap(vec2(-1, 1)), k = tap(vec2(1, 1)), l = tap(vec2(-1, -1)), m = tap(vec2(1, -1));
    if (uFirst == 1) {
        // five overlapping boxes, each weighted down by its own brightness
        vec3 b0 = (j + k + l + m) * 0.25, b1 = (a + b + d + e) * 0.25, b2 = (b + c + e + f) * 0.25;
        vec3 b3 = (d + e + g + h) * 0.25, b4 = (e + f + h + i) * 0.25;
        float w0 = 0.5 * calm(b0), w1 = 0.125 * calm(b1), w2 = 0.125 * calm(b2), w3 = 0.125 * calm(b3), w4 = 0.125 * calm(b4);
        color = vec4((b0 * w0 + b1 * w1 + b2 * w2 + b3 * w3 + b4 * w4) / (w0 + w1 + w2 + w3 + w4), 1.0);
    } else {
        color = vec4(e * 0.125 + (a + c + g + i) * 0.03125 + (b + d + f + h) * 0.0625 + (j + k + l + m) * 0.125, 1.0);
    }
}
