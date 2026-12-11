// The fire's light at a point of the air over the bed, for the things there that have no
// light of their own and show only by it (the smoke, the ash). The bed lights them from
// below, dull red: its glow is read in wider and wider averages, the nearest part of it
// counting less with height, the whole wide bed counting as much high up as low down (a
// bed far wider than the picture is high lights the air over it nearly evenly). Each
// flame lights them from where it stands, orange, falling off fast.
#ifndef EMBER_FIRELIGHT
#define EMBER_FIRELIGHT
uniform sampler2D uBed;         // the bed's glow, with its smaller copies (bed.frag)
uniform vec2 uSpan;             // the bake's width and height, picture heights
uniform vec4 uLamp[6];          // a flame as a lamp: x, y on the picture (picture heights from its centre), how bright it is now
const float BED_LIGHT = 2.6;
const float LAMP_LIGHT = 0.0014;

vec3 fireLight(vec2 at) {       // at: 0..1 across the bake
    vec2 p = (at - 0.5) * uSpan;
    vec3 lit = BED_LIGHT * (0.22 * textureLod(uBed, at - vec2(0.0, 0.03 / uSpan.y), 3.0).rgb
                          + 0.30 * textureLod(uBed, at - vec2(0.0, 0.10 / uSpan.y), 4.5).rgb
                          + 0.95 * textureLod(uBed, vec2(at.x, 0.30), 6.5).rgb);
    const vec3 flameLight = vec3(1.08, 0.50, 0.10);
    for (int k = 0; k < 6; k++) {
        if (uLamp[k].z <= 0.0) continue;
        vec2 d = p - uLamp[k].xy;
        lit += flameLight * (LAMP_LIGHT * uLamp[k].z / (dot(d, d) + 0.006));
    }
    return lit;
}
#endif
