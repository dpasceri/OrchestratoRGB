// Colour. The working space everywhere is LINEAR light with sRGB/Rec.709 primaries,
// where 1.0 is the desktop's white (about 203 nits) and brighter is allowed: an HDR
// monitor shows values up to `headroom` (about 3 on this one), an SDR one rolls them off.
// Components may go slightly negative: that is how colours outside sRGB (the deep
// reds and greens this OLED can show) are written. Use fromP3() to author them.
#ifndef LIB_COLOR
#define LIB_COLOR
float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }

vec3 srgbToLinear(vec3 c) { return mix(c / 12.92, pow((max(c, 0.0) + 0.055) / 1.055, vec3(2.4)), step(0.04045, c)); }
vec3 linearToSrgb(vec3 c) { c = max(c, 0.0); return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }
// a colour written the way designers write it: 0..255 sRGB
vec3 rgb8(float r, float g, float b) { return srgbToLinear(vec3(r, g, b) / 255.0); }

// A colour given in linear Display-P3 (the OLED's own primaries, more saturated than
// sRGB) brought into the working space. fromP3(vec3(1, 0, 0)) is a red no sRGB screen shows.
vec3 fromP3(vec3 c) { return mat3(1.2249, -0.0420, -0.0197, -0.2247, 1.0419, -0.0786, 0.0, 0.0, 1.0979) * c; }
vec3 toP3(vec3 c) { return mat3(0.8225, 0.0332, 0.0171, 0.1774, 0.9669, 0.0724, 0.0, 0.0, 0.9108) * c; }
// the same designer colour, but meaning the P3 primaries: more vivid on this monitor
vec3 p3rgb8(float r, float g, float b) { return fromP3(srgbToLinear(vec3(r, g, b) / 255.0)); }

// Oklab: mix colours here and the path between them stays vivid and even
vec3 toOklab(vec3 c) {
    vec3 lms = mat3(0.4122214708, 0.2119034982, 0.0883024619, 0.5363325363, 0.6806995451, 0.2817188376,
                    0.0514459929, 0.1073969566, 0.6299787005) * c;
    lms = sign(lms) * pow(abs(lms), vec3(1.0 / 3.0));
    return mat3(0.2104542553, 1.9779984951, 0.0259040371, 0.7936177850, -2.4285922050, 0.7827717662,
                -0.0040720468, 0.4505937099, -0.8086757660) * lms;
}
vec3 fromOklab(vec3 c) {
    vec3 lms = mat3(1.0, 1.0, 1.0, 0.3963377774, -0.1055613458, -0.0894841775,
                    0.2158037573, -0.0638541728, -1.2914855480) * c;
    lms = lms * lms * lms;
    return mat3(4.0767416621, -1.2684380046, -0.0041960863, -3.3077115913, 2.6097574011, -0.7034186147,
                0.2309699292, -0.3413193965, 1.7076147010) * lms;
}
vec3 mixOklab(vec3 a, vec3 b, float t) { return fromOklab(mix(toOklab(a), toOklab(b), t)); }

// The colour of a glowing body at `kelvin` (1000..12000), normalised to luminance 1:
// 1500 = deep ember red, 1900 = candle, 2700 = warm lamp, 6500 = daylight white.
vec3 blackbody(float kelvin) {
    float t = clamp(kelvin, 1000.0, 12000.0) / 100.0;
    float r = t <= 66.0 ? 1.0 : clamp(1.29293618606 * pow(t - 60.0, -0.1332047592), 0.0, 1.0);
    float g = t <= 66.0 ? clamp(0.39008157876 * log(t) - 0.63184144378, 0.0, 1.0)
                        : clamp(1.12989086089 * pow(t - 60.0, -0.0755148492), 0.0, 1.0);
    float b = t >= 66.0 ? 1.0 : (t <= 19.0 ? 0.0 : clamp(0.54320678911 * log(t - 10.0) - 1.19625408914, 0.0, 1.0));
    vec3 c = srgbToLinear(vec3(r, g, b));
    return c / max(luma(c), 1e-4);
}

// A palette from stops: `stops[i]` at position i / (n - 1), smoothly joined in Oklab
vec3 ramp4(vec3 a, vec3 b, vec3 c, vec3 d, float t) {
    t = clamp(t, 0.0, 1.0) * 3.0;
    return t < 1.0 ? mixOklab(a, b, t) : t < 2.0 ? mixOklab(b, c, t - 1.0) : mixOklab(c, d, t - 2.0);
}
#endif
