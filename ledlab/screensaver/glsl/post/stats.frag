// Measures a frame for the tools: each output texel sums one block of the scene.
#include "lib/color.glsl"
in vec2 uv;
out vec4 color;                // r: summed brightness, g: pixels above white, b: pixels near the limit, a: brightest
uniform sampler2D uScene;
uniform sampler2D uBloom;
uniform float uBloomAmount;
uniform float uHeadroom;
uniform int uBlock;
void main() {
    ivec2 base = ivec2(gl_FragCoord.xy) * uBlock, size = textureSize(uScene, 0);
    vec2 bloomScale = 1.0 / vec2(size);
    vec4 sum = vec4(0.0);
    for (int y = 0; y < uBlock; y++) for (int x = 0; x < uBlock; x++) {
        ivec2 q = base + ivec2(x, y);
        if (q.x >= size.x || q.y >= size.y) continue;
        vec3 c = texelFetch(uScene, q, 0).rgb;
        if (uBloomAmount > 0.0) c += uBloomAmount * textureLod(uBloom, (vec2(q) + 0.5) * bloomScale, 0.0).rgb;
        float l = luma(max(c, 0.0));
        sum.r += l; sum.g += float(l > 1.0); sum.b += float(l > 0.9 * uHeadroom); sum.a = max(sum.a, max(c.r, max(c.g, c.b)));
    }
    color = sum;
}
