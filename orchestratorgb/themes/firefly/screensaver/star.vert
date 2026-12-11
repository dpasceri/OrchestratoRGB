// The standing stars. Each is made from its number: where it is, how bright (few
// bright ones, many faint), what colour. The whole sky turns about the pole as the
// real one does. Low over the meadow the summer air shakes them all, the brighter
// ones low down into colours.
#include "lib/hash.glsl"
#include "lib/color.glsl"
#include "world.glsl"
#include "sky.glsl"
uniform vec2 uRes;
uniform mat3 uSky;               // the sky's turn since the start
uniform float uTwinkle;          // seconds, wrapped every 64
uniform float uStarCap;
uniform vec4 uStar;              // x: the faintest magnitude drawn, y: peak of a magnitude-0 star, z: a star's radius (picture heights), w: twinkle 0..1
uniform int uField;              // the first this many stars are strewn all over the sky; the rest belong to the Milky Way
uniform sampler2D uMilky;        // its light, and (a) how much its dust hides (milky.frag)
uniform vec4 uMilkyStars;        // x: the faintest magnitude of its own stars; y, z: along its band from MILKY_AT, from and to; w: how far across
uniform float uMilkyKeep;        // a candidate of its own stands where its light reaches this (fewer where it is fainter)
out vec2 vAt;                    // in star radii
flat out vec3 vLight;
flat out float vGlare;

// one star's shaking: a fresh value `rate` times a second, eased from one to the next. The values
// come round every 64 s, as the time does, so the wrap never shows
float shaking(uint id, uint seed, float rate, float offset) {
    float steps = round(rate * 64.0);
    float tw = uTwinkle * steps / 64.0 + offset * steps;
    uint a = uint(floor(tw)), n = uint(steps);
    float b = fract(tw);
    return mix(hash1u(id * 7u + seed + a % n), hash1u(id * 7u + seed + (a + 1u) % n), b * b * (3.0 - 2.0 * b)) - 0.5;
}

void main() {
    uint id = uint(gl_InstanceID);
    vec3 h = hash3u(id * 3u + 101u), g = hash3u(id * 5u + 977u);
    float aspect = uRes.x / uRes.y;
    vec2 s = mix(SKY_LO, SKY_HI, h.xy);
    float faintest = uStar.x, hidden = 0.0;
    if (gl_InstanceID >= uField) {          // one of the Milky Way's: strewn over its band, standing where its light is and the dust is not
        vec3 k = hash3u(id * 11u + 4057u);
        s = MILKY_AT + MILKY_WAY * mix(uMilkyStars.y, uMilkyStars.z, h.x)
          + vec2(MILKY_WAY.y, -MILKY_WAY.x) * ((k.x + k.y - 1.0) * uMilkyStars.w);
        vec4 mw = textureLod(uMilky, skyUV(s), 0.0);
        if (k.z > smoothstep(0.0, uMilkyKeep, dot(mw.rgb, vec3(0.2126, 0.7152, 0.0722)))) {
            gl_Position = vec4(3.0, 3.0, 3.0, 1.0);
            return;
        }
        faintest = uMilkyStars.x;
        hidden = mw.a;
    }
    vec3 dir = uSky * normalize(vec3(s.x / FOCAL, (s.y - HORIZON) / FOCAL, 1.0));
    vec2 c = vec2(FOCAL * dir.x / dir.z, HORIZON + FOCAL * dir.y / dir.z);
    float mag = faintest + 2.0 * log(max(h.z, 1e-5)) / log(10.0);     // counts rise ten times every two magnitudes
    float flux = pow(10.0, -0.4 * mag) * (1.0 - 0.9 * hidden);
    float e = max((c.y - HORIZON) / FOCAL, 0.0);
    // the air: it dims and reddens a star low down, and makes it shake (all of this sky is low: the
    // picture's top is 22 degrees up), the bright ones low down into colours as it splits their light
    float air = exp(-0.11 / (e + 0.035));
    float rate = mix(5.0, 11.0, g.x);
    float shake = shaking(id, 0u, rate, g.y);
    float amount = uStar.w * mix(0.30, 0.85, exp(-e * 5.0));
    flux *= air * (1.0 + 2.0 * amount * shake);
    float kelvin = mix(3300.0, 11000.0, pow(g.z, 0.7));
    vec3 tint = mix(vec3(1.0), blackbody(kelvin), 0.55);
    tint = mix(tint, tint * vec3(1.15, 0.95, 0.7), exp(-e * 9.0));
    float radius = max(uStar.z, 0.62 / uRes.y);
    float peak = uStar.y * flux * (uStar.z * uStar.z) / (radius * radius);
    peak = min(peak, uStarCap);                                       // no star outshines a firefly
    float split = uStar.w * smoothstep(0.30, 0.04, e) * smoothstep(0.03, 0.4, peak);
    if (split > 0.0) {                                                // red and blue no longer shake together
        vec3 hue = vec3(shaking(id, 3001u, rate * 1.3, g.x), shake, shaking(id, 7919u, rate * 1.7, g.z));
        tint *= max(1.0 + 1.6 * split * (hue - shake), 0.0);
    }
    vLight = tint * peak;
    vGlare = min(peak, 40.0) * 0.004;
    float reach = radius * (2.6 + 3.0 * clamp(peak, 0.0, 6.0));
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    vAt = corner * reach / radius;
    if (peak < 0.0004) { gl_Position = vec4(3.0, 3.0, 3.0, 1.0); return; }
    gl_Position = vec4((c + corner * reach) / vec2(aspect, 1.0) * 2.0, 0.0, 1.0);
}
