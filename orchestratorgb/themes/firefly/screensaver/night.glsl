// The night's own lights, for everything that takes them (scene.frag, live.frag).
#ifndef FIREFLY_NIGHT
#define FIREFLY_NIGHT
#include "world.glsl"
const vec3 MOONLIGHT = vec3(0.50, 0.70, 1.0);          // on grass and leaves
const vec3 MOON_DISC = vec3(0.84, 0.91, 1.0);
const vec3 ZENITH = vec3(0.00105, 0.00260, 0.0496);    // (4, 9, 60) in the wide gamut: the theme's sapphire
const vec3 LOWSKY = vec3(0.0020, 0.0100, 0.0230);      // toward the theme's teal, where the air is thick
const vec3 MISTCOL = vec3(0.0040, 0.0090, 0.0150);
const vec3 TWILIGHT = vec3(0.0016, 0.0130, 0.0170);
uniform float uFlyGain;
uniform vec2 uFrontCurve;        // under x of the swarm alight nothing glows (the scattered blinking between waves); from y up, all of it
// what glows with a wave of flashes: nothing while the swarm only blinks here and there
float crest(float alight) { return min(alight, 0.9) * smoothstep(uFrontCurve.x, uFrontCurve.y, alight); }
// a firefly's light come back off a leaf: greener and deeper where it is faint
vec3 flyOn(float light, float take) { return p3(mix(LEAF_P3, FLY_P3, clamp(light, 0.0, 1.0))) * (light * take * uFlyGain); }
#endif
