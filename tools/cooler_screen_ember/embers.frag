// An ember: in focus a small hot point; out of focus a soft disc, its light spread wider
// and fainter.
#include "common.glsl"
in vec2 vLocal;
in float vHalf;
in float vHeat;
in float vGain;
in float vSharp;
out vec4 fragColor;
void main() {
    float dx = max(abs(vLocal.x) - vHalf, 0.0);
    float d2 = dx * dx + vLocal.y * vLocal.y;
    float point = exp(-d2 * 2.2) + 0.10 * exp(-d2 * 0.45);
    float disc = (1.0 - smoothstep(0.55, 1.0, sqrt(d2) / 2.6)) * 0.42;
    float shape = mix(disc, point, vSharp * vSharp);
    float spread = 1.0 / (1.0 + 0.35 * vHalf);
    fragColor = vec4(ember(vHeat + 0.2 * shape * vSharp) * vGain * shape * spread * 1.6, 1.0);
}
