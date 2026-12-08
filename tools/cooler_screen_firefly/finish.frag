// The last step of a picture for the cooler's screen: the drawn light (linear, 1.0 the
// desktop's white, drawn at twice the screen's dots) brought down to the screen's 480 dots
// and turned into its 8-bit sRGB the way the screen saver's own previews turn light into a
// picture (post/encode.frag, its SDR way: highlights roll off toward white, colours kept),
// without the dither (on a still picture it is only noise for the JPEG to carry).
#include "lib/color.glsl"
in vec2 uv;
out vec4 color;
uniform sampler2D uLight;        // the drawn light, twice the size of this target
uniform vec2 uTexel;             // one dot of uLight, in its uv
uniform float uHeadroom;         // the white point of the roll-off (encode.frag's uHeadroom)
uniform float uOutside;          // past the visible circle (radius 1 from the middle): this much of the light is kept

void main() {
    vec2 h = 0.5 * uTexel;
    vec3 c = 0.25 * (textureLod(uLight, uv + vec2(-h.x, -h.y), 0.0).rgb + textureLod(uLight, uv + vec2(h.x, -h.y), 0.0).rgb
                   + textureLod(uLight, uv + vec2(-h.x, h.y), 0.0).rgb + textureLod(uLight, uv + vec2(h.x, h.y), 0.0).rgb);
    c = max(c, 0.0);
    float peak = max(c.r, max(c.g, c.b));
    if (peak > 0.0) c *= (1.0 + peak / (uHeadroom * uHeadroom)) / (1.0 + peak);
    vec2 p = uv * 2.0 - 1.0;
    c *= mix(1.0, uOutside, smoothstep(1.0, 1.02, length(p)));     // the screen's corners are never seen
    color = vec4(linearToSrgb(min(c, 1.0)), 1.0);
}
