// The Milky Way's light, drawn ONCE over the stars' box (sky.glsl): the glow of the
// stars too faint and too many to draw, gathered in lumpy clouds of every size; the
// dust that parts it, in broken lanes and dark clouds, reddening the light that comes
// through their thin edges; the old gold of its bulge, rising out of the far wood; and
// the rose of a few nurseries of new stars beside it. The stars that can be drawn are
// star.vert's: they stand where this light is bright and the dust thin.
//   rgb  its light, about 1 at the bright clouds of its arms      a  how much the dust hides there, 0..1
#include "lib/noise.glsl"
#include "world.glsl"
#include "sky.glsl"
in vec2 uv;
out vec4 color;
void main() {
    vec2 s = mix(SKY_LO, SKY_HI, uv), m = milkyAt(s);
    vec2 warp = vec2(fbm(s * 2.1 + 7.0, 3, 0.5), fbm(s * 2.1 + 31.0, 3, 0.5)) - 0.5;
    // nothing in it is straight: its middle wanders, its width swells and thins, its edges are ragged
    float across = m.y - 0.12 * (fbm(vec2(m.x * 1.4, 4.0), 3, 0.5) - 0.5) - 0.06 * warp.x;
    float core = m.x - MILKY_CORE;
    float wide = MILKY_HALF * (0.72 + 0.6 * fbm(vec2(m.x * 1.7 + 3.0, 8.0), 2, 0.5)) * (1.0 + 0.40 * exp(-core * core / 0.12));
    float ragged = across * (1.0 + 0.45 * (fbm(s * 5.0 + 50.0, 4, 0.55) - 0.5));
    float body = 0.62 * exp(-ragged * ragged / (wide * wide)) + 0.38 * exp(-abs(ragged) / (1.7 * wide));
    float bulge = exp(-(core * core / 0.10 + across * across / 0.065));              // the round swell of its middle
    float bright = (0.40 + 0.40 * smoothstep(0.80, -0.05, m.x)) * body + 1.5 * bulge;
    // star clouds: lumps of every size, the big ones standing apart
    float big = smoothstep(0.30, 0.78, fbm(s * 3.4 + warp * 0.9 + 3.0, 5, 0.55));
    float lumps = smoothstep(0.28, 0.80, fbm(s * 10.0 + warp * 1.2 + 17.0, 4, 0.58));
    float grain = fbm(s * 34.0 + 11.0, 3, 0.6);
    float clouds = (0.22 + 1.25 * big * big) * (0.55 + 0.75 * lumps) * (0.80 + 0.40 * grain);
    // the dust: a lane along its middle, off to one side and broken into long pieces; dark clouds
    // strung along it with sharp edges, thickest over the bulge; and a few lone globules
    float lane = across + 0.045 - 0.20 * (fbm(vec2(m.x * 1.6, 2.0) + warp * 0.6, 3, 0.5) - 0.5);
    float pieces = smoothstep(0.40, 0.56, fbm(vec2(m.x * 3.2 + 5.0, 1.0), 3, 0.55) + 0.12 * bulge);
    float laneW = 0.016 + 0.05 * fbm(vec2(m.x * 4.0 + 9.0, 3.0), 3, 0.55);
    float rift = exp(-pow(lane / laneW, 2.0)) * pieces;
    float near = exp(-across * across / (1.4 * wide * wide));
    float dark = smoothstep(0.56, 0.68, fbm(vec2(m.x * 3.2, across * 8.5) + warp * 1.2 + 40.0, 5, 0.58)) * near * (0.55 + 0.6 * bulge);
    float specks = smoothstep(0.71, 0.76, fbm(s * 16.0 + 77.0, 4, 0.55)) * near;
    float dust = clamp(0.92 * rift + 0.85 * dark + 0.65 * specks, 0.0, 1.0);
    // its light: cool in the arms, gold toward the bulge, and reddened where it comes through thin dust
    float glow = bright * clouds * (1.0 - 0.90 * dust);
    float warm = clamp(1.4 * bulge + 0.20 * smoothstep(0.55, -0.1, m.x) + 1.4 * dust * (1.0 - dust), 0.0, 1.0);
    vec3 light = glow * mix(MILKY_ARMS, MILKY_GOLD, warm);
    // a few nurseries of new stars beside the bulge: knots of glowing gas
    float rose = smoothstep(0.66, 0.78, fbm(s * 13.0 + warp * 1.5 + 63.0, 4, 0.6)) * exp(-pow((core - 0.10) / 0.16, 2.0))
               * exp(-pow((across + 0.07) / (0.7 * wide), 2.0)) * (1.0 - dust);
    light += 0.55 * rose * MILKY_ROSE;
    color = vec4(light, dust);
}
