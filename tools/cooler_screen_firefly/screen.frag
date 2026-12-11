// One picture for the cooler's screen in the firefly theme: the wallpaper's moon (its face as
// the screen saver's own bake lit it: moon_relief.frag, moon_light.frag, in the reworked
// firefly scene) in the night sky round it, and whatever of the night crosses it.
//
// p is a point of the screen in screen radii from its middle, y up: the round glass the owner
// sees is p within 1. Light is linear, 1.0 the desktop's white, as the screen saver draws it
// (finish.frag turns it into the screen's picture).
//
// What crosses it is a band across the glass whose middle stands xc from the cooler's middle, in
// radii of the pump's ring of lights as the lights measure (the glass's own edge is uScreenR of
// those): a cloud and a veil are the lights' own (firefly.look.cloud), crossing the glass when they
// cross the ring round it; wisps are the glass's own, too thin to take the moon's light off the
// towers. The band says where the sky is covered; what covers it is heaps and creases, or fibres.
#include "lib/noise.glsl"
in vec2 uv;
out vec4 o;
uniform vec2 uRes;               // the size drawn at (dots)
uniform sampler2D uFace;         // the moon lit (moon_light.frag), over the bake's square
uniform vec4 uLook;              // its level of detail here, how many radii the bake reaches, the middle of its light (radii)
uniform vec3 uMoon;              // where its middle is, its radius (screen radii)
uniform vec3 uTint;              // its colour (the scene's MOON_TINT)
uniform float uPeak;             // its brightest highland (the scene's MOON_PEAK)
uniform vec4 uAureole;           // its light in the air round it (the scene's AUREOLE): near glow, its width, wide glow, its width
uniform vec2 uSun;               // on the glass, from the moon toward the sun under the horizon (the scene's SUN_DIR)
uniform vec3 uSkyDeep;           // the night away from the moon: the tower's own sky
uniform vec3 uSkyGlow;           // the moon's light in the air all round its disc, at its edge
uniform float uSkyGlowReach;     // how far that reaches (moon radii past the edge, e-folding)
uniform vec3 uDusk;              // the last of the dusk, on the sun's side
uniform vec4 uStars;             // stars in the sky round it: cells across the glass, share of cells with one, brightness, size (dots drawn)
uniform float uScreenR;          // the glass's edge, in the lights' radii (the pump's ring)
uniform vec4 uCloud;             // xc (lights' radii), its depth, width (lights' radii), 0 none
uniform vec4 uCloudLook;         // which one (a seed), how far it has turned over, kind: 0 cloud, 1 veil, 2 wisps; its wind's tilt
uniform vec4 uMeteor;            // 0 none / 1 its streak / 2 its train; s the train has stood; way (1: right to left); a seed
uniform vec3 uMeteorColour;      // firefly.look.METEOR, as light
uniform vec3 uUnlit;             // what lies in front of the moon's unlit side: the night's own deepest blue
uniform vec2 uGlare;             // the crescent's glare in the air in front of the disc: how much, how far (moon radii)
uniform sampler2D uBehind;       // the moon's light on its disc alone, over uBehindReach radii, with its mip levels (behind.frag)
uniform vec2 uBehindAt;          // how many radii it reaches; its level of detail for one moon radius' spread
uniform vec4 uForward;           // how much of the moon's light a thin cloud throws forward, spread 1/8, 1/4, 1/2, 1 radius
uniform float uCorona;           // 0: the glow is the moon's own colour; 1: a veil's even drops colour its edge (a corona)
uniform float uDim;              // the whole picture's light: 1, less while night falls on a change of theme
uniform float uWide;             // how much of the wallpaper's haze light (its lobe round the crescent) a cloud gives

// billowed noise: rounded heaps with creases between them, as a cumulus's face is
float billow(vec3 p, int octaves, float gain) {
    float sum = 0.0, amp = 0.5, total = 0.0;
    for (int i = 0; i < octaves; i++) {
        sum += amp * abs(gnoise(p)); total += amp;
        p = p * 2.03 + vec3(31.4, 47.1, 12.9); amp *= gain;
    }
    return sum / total;
}

// a cloud bank's thickness (optical depth) at q, in its own frame (screen radii, its middle at 0): its outline
// bends and swells down the glass, `most` is how much of the sky it covers at its middle; inside it, heaps with
// creases. Wisps are the same stuff drawn out along the wind (`stretch`) and covering less.
float cloudDepth(vec2 q, float W, float seed, float turn, float most, vec2 wind, float stretch) {
    q = vec2(dot(q, wind) / stretch, dot(q, vec2(-wind.y, wind.x)));   // drawn out along the wind (1: not at all)
    float bend = 0.12 * q.y + 0.28 * (fbm(vec2(q.y * 0.6 + seed, seed * 0.37), 3, 0.5) - 0.5);
    float swell = 1.0 + 0.5 * (fbm(vec2(q.y * 0.9 - seed * 0.6, 3.1 + seed), 3, 0.5) - 0.5);
    float cover = most * exp(-pow((q.x + bend) / (W * swell / stretch), 2.0));
    // what it is made of: heaps with creases, pushed about by moving air; the more it covers, the more of it is cloud
    vec3 s = vec3(q * 1.3 + seed, turn * 0.4);
    vec2 w = q + 0.32 * (vec2(fbm(s, 4, 0.5), fbm(s + vec3(9.1, 3.3, 1.7), 4, 0.5)) - 0.5);
    float heaps = billow(vec3(w * 2.1 + seed * 1.7, turn * 0.8), 6, 0.55);
    float rho = heaps - (0.62 - 0.52 * cover);
    float d = smoothstep(0.0, 0.16, rho);
    return 7.5 * d * (0.35 + 2.2 * clamp(rho, 0.0, 0.5)) * smoothstep(0.02, 0.25, cover);
}

// a veil's thickness: a thin sheet, drawn out in faint fibres along the wind
float veilDepth(vec2 q, float W, float seed, float turn, vec2 wind) {
    vec2 a = vec2(dot(q, wind), dot(q, vec2(-wind.y, wind.x)));
    float bend = 0.05 * sin(a.x * 1.7 + seed);
    float fibre = fbm(vec3(a.x * 0.8, (a.y + bend) * 7.0, turn * 0.4 + seed), 4, 0.55);
    float sheet = fbm(vec3(a * vec2(0.7, 1.4) + seed + 4.0, turn * 0.25), 4, 0.5);
    float band = exp(-pow(q.x / W, 2.0));
    return 1.2 * band * (0.30 + 1.2 * smoothstep(0.3, 0.8, sheet)) * (0.85 + 0.3 * smoothstep(0.3, 0.75, fibre));
}

// a shooting star across the top of the glass: its streak, or the train it leaves
vec3 meteor(vec2 p) {
    float way = uMeteor.z;                                   // 1: it runs right to left (the case's front to its rear)
    float y0 = 0.50 + 0.05 * (uMeteor.w - 1.5);
    vec2 dir = normalize(vec2(-way, -0.16));                 // falling a little as it goes
    vec2 at = vec2(0.0, y0);
    float along = dot(p - at, dir), off = dot(p - at, vec2(-dir.y, dir.x));
    if (uMeteor.x < 1.5) {
        // the streak: in the tenth of a second this picture stands for, its head crossed the whole glass;
        // it brightens toward the way it went and ends in its head, a thread of white in a wide glow
        float run = smoothstep(-1.05, 0.55, along) * (1.0 - smoothstep(0.78, 0.86, along));
        float core = exp(-pow(off / 0.010, 2.0)), glow = exp(-pow(off / 0.045, 2.0)), wide = exp(-pow(off / 0.12, 2.0));
        float head = exp(-pow((along - 0.80) / 0.05, 2.0)) * exp(-pow(off / 0.03, 2.0));
        return uMeteorColour * (run * (3.2 * core + 0.75 * glow + 0.10 * wide) + 2.5 * head)
             + vec3(0.9) * run * core * smoothstep(0.0, 0.7, along);
    }
    // the train: what the air keeps of it, spreading, bending in the high wind and fading
    float a = uMeteor.y, wide = 0.012 + 0.030 * a;
    float run = smoothstep(-0.95, -0.15, along) * (1.0 - smoothstep(0.45, 0.82, along));
    float drift = 0.018 * a * sin(along * 6.0 + uMeteor.w);
    float fade = exp(-a / 0.18) * (1.0 - smoothstep(0.30, 0.42, a));     // gone by the last picture of it
    return uMeteorColour * run * exp(-pow((off - drift) / wide, 2.0)) * 1.4 * fade * (0.012 / wide);
}

// stars in the sky round the moon: one now and then in a cell of a grid over the glass
vec3 stars(vec2 p, float rMoon) {
    vec2 g = (p + 1.0) * 0.5 * uStars.x;
    vec2 cell = floor(g);
    vec3 h = hash33(vec3(cell, 7.0));
    if (h.x > uStars.y) return vec3(0.0);
    vec2 at = cell + 0.15 + 0.7 * h.yz;
    float d = length(g - at) / uStars.x * 2.0 * 0.5 * uRes.x;        // dots drawn
    float mag = pow(hash13(vec3(cell, 11.0)), 3.0);
    float s = uStars.w * (0.7 + 0.8 * mag);
    vec3 tint = mix(vec3(0.80, 0.88, 1.15), vec3(1.15, 1.0, 0.82), hash13(vec3(cell, 13.0)));
    return tint * uStars.z * (0.25 + 1.6 * mag) * exp(-d * d / (s * s)) * smoothstep(1.0, 1.08, rMoon);
}

void main() {
    vec2 p = uv * 2.0 - 1.0;
    vec2 m = (p - uMoon.xy) / uMoon.z;                       // moon radii from its middle
    float r = length(m);
    vec3 light = uTint * uPeak;                              // the brightest of its lit face
    float dl = length(m - uLook.zw);                         // moon radii from the middle of its light (the crescent's)

    // the sky: the tower's night, the dusk on the sun's side, the moon's light in the air all round its disc,
    // and close round the crescent the light it scatters (the wallpaper's aureole), and a few stars
    vec3 sky = uSkyDeep + uDusk * smoothstep(-0.3, 1.1, dot(p, uSun))
             + uSkyGlow * exp(-max(r - 1.0, 0.0) / uSkyGlowReach);
    vec3 air = light * (uAureole.x / pow(1.0 + dl * dl / (uAureole.y * uAureole.y), 1.5)
                        + uAureole.z / (1.0 + dl * dl / (uAureole.w * uAureole.w)));
    vec3 behind = sky + air + stars(p, r);

    // the moon: its face as the bake lit it; its unlit side gives nothing (as the wallpaper's). This glass
    // is no OLED: its black is a grey glow, so what lies in front of that side is the night's own deepest
    // blue, and close to the crescent the glare of its light in the air
    if (r < 1.03) {
        float disc = clamp((1.0 - r) * uMoon.z * 0.5 * uRes.y + 0.5, 0.0, 1.0);
        vec3 day = textureLod(uFace, m / (2.0 * uLook.y) + 0.5, uLook.x).rgb * light;
        float rl = dl / uGlare.y;
        vec3 front = uUnlit + light * uGlare.x / pow(1.0 + rl * rl, 1.5);
        behind = mix(behind, day + front, disc);
    }
    // a shooting star burns in our own air: in front of the moon, behind any cloud
    if (uMeteor.x > 0.5) behind += meteor(p);

    // what crosses it
    vec3 c = behind;
    float tau = 0.0;
    float kind = uCloudLook.z;
    vec2 wind = normalize(vec2(1.0, uCloudLook.w));
    if (uCloud.y > 0.0) {
        float Xc = uCloud.x / uScreenR, W = uCloud.z / uScreenR;
        vec2 q = vec2(p.x - Xc, p.y);
        tau = uCloud.y * (kind < 0.5 ? cloudDepth(q, W, uCloudLook.x, uCloudLook.y, uCloud.w, wind, 1.0)
                        : kind < 1.5 ? veilDepth(q, W, uCloudLook.x, uCloudLook.y, wind)
                                     : cloudDepth(q, W, uCloudLook.x, uCloudLook.y, uCloud.w, wind, 2.2));
    }
    if (tau > 0.0) {
        float T = exp(-tau);
        // A cloud takes the moon's light from behind and throws it forward through its drops in a glow that
        // follows the crescent's own arc, close and bright, wider and fainter: its thin parts shine silver
        // with it, its thick heaps go dark, but never black.
        vec2 bu = m / (2.0 * uBehindAt.x) + 0.5;
        float l1 = uBehindAt.y - 3.0;
        vec3 s1 = textureLod(uBehind, bu, l1).rgb, s2 = textureLod(uBehind, bu, l1 + 1.0).rgb;
        vec3 s3 = textureLod(uBehind, bu, l1 + 2.0).rgb, s4 = textureLod(uBehind, bu, l1 + 3.0).rgb;
        // a veil's even drops colour the glow's edge (a corona): close in a bluish white, then a fringe of
        // red-brown where only the wider spreads reach, and past it a little blue-green
        vec3 t1 = mix(vec3(1.0), vec3(0.92, 1.0, 1.12), uCorona), t3 = mix(vec3(1.0), vec3(1.30, 0.86, 0.62), uCorona);
        vec3 t4 = mix(vec3(1.0), vec3(0.70, 1.02, 1.05), uCorona);
        vec3 fwd = uForward.x * s1 * t1 + uForward.y * s2 + uForward.z * s3 * t3 + uForward.w * s4 * t4;
        float lit = (1.0 - T) * (0.03 + 0.97 * exp(-0.6 * tau));          // thin parts shine; a thick heap lets little through
        float near = clamp(dot(fwd, vec3(0.3, 0.6, 0.1)) / max(uForward.x, 1e-3), 0.0, 1.0);
        vec3 tone = mix(vec3(0.80, 0.92, 1.15), vec3(1.0), near);          // warm by the crescent, cooler grey away from it
        vec3 glow = light * tone * fwd * lit;
        // and the light it scatters further out, all over the disc and the sky beside it (the wallpaper's haze lobe)
        float lobe = 1.0 / (1.0 + dl * dl / 1.6) + 0.10 / (1.0 + dl * dl / 10.0);
        vec3 ring = mix(vec3(1.0), mix(vec3(0.86, 0.97, 1.16), vec3(1.25, 0.92, 0.66), smoothstep(0.9, 2.0, dl)), uCorona);
        glow += light * tone * ring * (0.024 * uWide) * lobe * lit;
        vec3 amb = vec3(0.003, 0.006, 0.022) * (1.0 - T);                   // the night sky's own light on it: slate blue
        c = behind * T + glow + amb;
    }
    o = vec4(c * uDim, 1.0);
}
