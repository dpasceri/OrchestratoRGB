// Who is in front, part 2: the eye's ray against this one part, exactly. Writes which
// drip and part the pixel sees and how much of the pixel its outline covers; the
// depth test keeps the nearest.
#include "geo.glsl"
uniform vec2 uRes;
flat in ivec2 vWho;
out vec4 color;
void main() {
    vec2 p = (gl_FragCoord.xy / uRes - 0.5) * vec2(uRes.x / uRes.y, 1.0);
    vec4 hd = pose(vWho.x, 0), s0 = pose(vWho.x, HEAD + 2 * vWho.y);
    float disc;
    float t = eyePart(vec3(uCam.x - hd.x, uCam.y, uCam.z - hd.y), eyeRay(p), s0, pose(vWho.x, HEAD + 2 * vWho.y + 1).x, disc);
    float cover = clamp(0.5 + disc / max(fwidth(disc), 1e-30), 0.0, 1.0);
    if (cover <= 0.0 || t > 1e8) discard;
    gl_FragDepth = t / 16.0;
    color = vec4(float(vWho.x) / 255.0, float(vWho.y + 1) / 255.0, cover, 1.0);
}
