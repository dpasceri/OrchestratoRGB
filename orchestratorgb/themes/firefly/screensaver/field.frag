// The breeze over the live grass, once a frame on a small map of that ground
// (live.glsl): each plant reads it where it stands.
//   r  the sway at a blade's tip (m)      g  the gust alone 0..1
//   b  the cat's paw 0..1                 a  how the wind's way swings, -1..1
#include "world.glsl"
#include "live.glsl"
#include "breeze.glsl"
in vec2 uv;
out vec4 color;
void main() {
    vec2 at = groundXZ(uv);
    vec3 b = breeze(at.x, at.y);
    float swing = gnoise(vec2(at.x * 0.11 - uTime * 0.19, at.y * 0.13 + uTime * 0.06));
    color = vec4(b, swing);
}
