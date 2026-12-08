// The moon lit, drawn ONCE when the scene starts (the frame reads this picture, mip by mip, as
// the disc stands on the screen): the sun's light on moon_relief.frag's ground. Each place
// takes it by its own slope, so near the terminator, where the sun stands low, the crater walls
// that face it blaze and the far ones go black; and a walk toward the sun over the ground says
// whether anything stands between, so crater floors fill with shadow and, past the terminator,
// peaks and rims still catch the last light on black. The moon gives light back mostly straight
// back toward the sun (lunar-Lambert), so its lit limb does not darken as a plaster ball's would.
//   rgb  its light, about 1 for the bright highlands at the lit limb (the frame scales it)
#include "moon.glsl"
in vec2 uv;
out vec4 o;
uniform sampler2D uRelief;       // moon_relief.frag
uniform float uTexel;            // one of the bake's texels, in radii
uniform float uLommel;           // lunar-Lambert's weight of the Lommel-Seeliger part
uniform float uLimbLight;        // what the brightest highland at the lit limb gives, to make that 1
uniform float uReliefScale;      // how many times higher than the real moon's its ground is drawn

float heightAt(vec2 m) { return textureLod(uRelief, bakeUV(m), 0.0).r * (1e-3 * uReliefScale); }
vec3 pointAt(vec2 m) { return sphereAt(m) * (1.0 + heightAt(m)); }

void main() {
    vec2 m = bakeM(uv);
    vec4 relief = textureLod(uRelief, uv, 0.0);
    vec3 n = sphereAt(m), L = uMoonSun;
    float h0 = relief.r * (1e-3 * uReliefScale), r = length(m);

    // the ground's own slope (near the limb the picture squeezes the ground: ease back to the sphere)
    vec3 normal = n;
    if (r < 0.985) {
        float e = uTexel;
        vec3 g = normalize(cross(pointAt(m + vec2(e, 0.0)) - pointAt(m - vec2(e, 0.0)),
                                 pointAt(m + vec2(0.0, e)) - pointAt(m - vec2(0.0, e))));
        normal = normalize(mix(g, n, smoothstep(0.93, 0.985, r)));
    }

    // shadow: walk toward the sun along the ground; the sun is up here while it stands above the
    // highest the ground rises on the way, seen from here (the moon's curve falls away beneath)
    vec3 t = L - n * dot(n, L);
    float tl = length(t), lit = 1.0;
    if (tl > 1e-4) {
        t /= tl;
        float tanSun = dot(n, L) / tl, worst = -1e3, s = 0.6 * uTexel;
        for (int i = 0; i < 44 && s < 0.26; i++) {
            vec3 q = n * cos(s) + t * sin(s);
            if (q.z < 0.03) break;                   // round the limb: the bake knows nothing there
            float hq = heightAt(q.xy);
            worst = max(worst, ((1.0 + hq) * cos(s) - (1.0 + h0)) / ((1.0 + hq) * sin(s)));
            s *= 1.12;
        }
        lit = smoothstep(-0.005, 0.005, tanSun - worst);    // the sun's own half width, about
    }

    float mu0 = max(dot(normal, L), 0.0) * lit, mu = max(normal.z, 0.05);
    float light = ((1.0 - uLommel) * mu0 + 2.0 * uLommel * mu0 / (mu0 + mu)) / uLimbLight;
    // colour: the highlands a warm grey; the seas' basalt a little blue where titanium makes it so
    vec3 tint = mix(vec3(1.02, 1.0, 0.97), mix(vec3(1.03, 0.99, 0.94), vec3(0.93, 0.99, 1.09), relief.a), relief.b);
    o = vec4(tint * relief.g * light, 1.0);
}
