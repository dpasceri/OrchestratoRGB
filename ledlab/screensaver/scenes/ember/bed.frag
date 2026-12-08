// Every frame, very small: how the bed glows now, region by region (not its cracks):
// the light that the smoke over it is seen by. Its smaller copies are the same light
// from further and further away.
#include "glow.glsl"
in vec2 uv;
out vec4 color;
uniform sampler2D uHeat;
uniform sampler2D uPos;
void main() {
    vec2 t = 1.0 / vec2(textureSize(uHeat, 0));
    vec3 sum = vec3(0.0);
    for (int y = 0; y < 2; y++) for (int x = 0; x < 2; x++) {
        vec2 at = uv + (vec2(x, y) - 0.5) * 2.0 * t;
        float cover = clamp(textureLod(uPos, at, 0.0).b, 0.0, 1.0);
        // (the colour of the whole glowing region, red coal and gold cracks together; far brighter in a roar)
        float H = textureLod(uHeat, at, 0.0).r;
        vec3 glow = emberGlow(0.42 * H + 0.42);
        sum += cover * glow / luma(glow) * (0.030 + 0.17 * smoothstep(0.38, 1.1, H) * smoothstep(0.2, 1.1, H));
    }
    color = vec4(0.25 * sum, 1.0);
}
