// The standing sky. The stars live in a box a little larger than the picture (in
// picture heights from the middle, as the sky stands at the start); the whole box
// turns about the pole as the real sky does. The Milky Way is a band across that box.
#ifndef FIREFLY_SKY
#define FIREFLY_SKY
const vec2 SKY_LO = vec2(-0.5 * (ASPECT + 0.5), HORIZON - 0.03), SKY_HI = vec2(0.5 * (ASPECT + 0.5), 0.62);
vec2 skyUV(vec2 s) { return (s - SKY_LO) / (SKY_HI - SKY_LO); }
const vec2 MILKY_AT = vec2(0.30, 0.06);                 // a point on the band's middle line, just behind the far wood
const vec2 MILKY_WAY = vec2(-0.7071, 0.7071);           // the way it runs: up and to the left
const float MILKY_CORE = 0.155;                         // its bulge, along the band from MILKY_AT: rising out of the wood
const float MILKY_HALF = 0.25;                          // the half width of its bright body (picture heights)
const vec3 MILKY_ARMS = vec3(0.72, 0.92, 1.0);          // the colour of its light: the arms' cool white
const vec3 MILKY_GOLD = vec3(1.0, 0.96, 0.74);          // the bulge's old gold
const vec3 MILKY_ROSE = vec3(1.0, 0.36, 0.52);          // the glowing gas of its nurseries
// x: along the band from MILKY_AT (picture heights), y: across it
vec2 milkyAt(vec2 s) { vec2 d = s - MILKY_AT; return vec2(dot(d, MILKY_WAY), dot(d, vec2(MILKY_WAY.y, -MILKY_WAY.x))); }
#endif
