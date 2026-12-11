// The cooler's screen in beads: a soap film stretched across the cooler's ring, as if the
// ring of lights round the screen were a bubble wand. tools/cooler_screen_beads.py draws every
// picture with this; orchestratorgb/themes/beads/cooler_screen.py says which picture shows when.
//
// The film's colour is its thickness read as a soap film shows it: bands of colour, one for
// each order of its interference, laid over the beads' fade from teal at the top (thin) to
// pink at the bottom (thick), as the lights' poured fade stands. Its swirls are that thickness
// carried by three sets of slow vortices that wind up and unwind again, so the film comes back
// to itself every LOOP seconds, and its bands slide down one band a loop as it drains.
// A drop that strikes the top of the ring brings its colour in: a glossy drop of thicker liquid
// falls through the film, the bands ringing round it, while two streams of it run down the rim
// with the lights' rivulets, and the wet rim at the bottom swells into a bead that lets go with
// the lights' bead. The heavy drop comes in bigger; then the film holds its breath (its swirls
// all but stop: the drawing holds uTau) and dims from the top while its bead swells and takes the
// light (dimmed, never black: the project's rule for lights; what is dimmed draws its colours in
// toward royal and violet); the shock from below runs up through the dimmed film as a glowing
// ridge of liquid and draws a fresh film up behind it, at the loop's own time (uTauFresh). A
// heavy slot that rests dims all of the film at once, as the lights hush, to the same dimmed film.
//
// Units: p is the picture's place, the round screen's middle at 0 and its edge at 1, y up.
// Colours are linear light until the last line.
#include "lib/color.glsl"
#include "lib/noise.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;
uniform float uTau;       // s into the film's own loop (LOOP): the film as it stands (held still while the machine holds its breath)
uniform float uTauFresh;  // ... and the fresh film the shock draws up, at the loop's own time
uniform float uAge;       // s since the drop struck the top of the ring (< -0.5: no drop)
uniform float uDropC;     // the drop's place in the fade (teal 0.06, pink 1)
uniform float uBig;       // 1 a drop, more for the heavy one
uniform float uSide;      // which way its head leans (-1 left, 1 right)
uniform float uKeep;      // how much of the drop's push and colour is still in the film (1 .. 0)
uniform float uBeadGrow;  // the bead in the bottom of the rim: 0 none .. 1 grown
uniform float uBeadSlide; // how far it has fallen since it let go (0 while it hangs)
uniform float uBeadR;     // its radius when grown
uniform float uBeadC;     // its place in the fade
uniform float uBeadGlow;  // how much of the film's light it has taken (0 .. 1)
uniform float uQuiver;    // how far it quivers (0 none)
uniform float uQuivT;     // the quiver's clock, in turns
uniform float uDrain;     // how far the film has dimmed from the top: 0 none .. 1 all
uniform float uDim;       // how bright the dimmed film stays (never black)
uniform float uFade;      // how far the whole film has dimmed at once (a heavy slot that rests, as the lights hush): 0 .. 1
uniform float uHush;      // how bright the film stands (the machine holding its breath)
uniform float uShockY;    // the shock's front rising through the film (< -1.5: none)
uniform float uShockT;    // s since the front set out
uniform float uShockC;    // its colour's place in the fade
uniform float uBandN;     // the film's bands: how many from its top to its bottom
uniform float uBandA;     // how far each band swings along the fade
uniform float uBandB;     // how much brighter and darker its fringes are
uniform float uThick;     // how much thicker a drop's liquid lies in the film (the bands ring round it)
uniform float uGloss;     // how bright the soft box it mirrors is
uniform float uSwirl;     // how strongly its swirls wind up
uniform vec3 uSets;       // ... each of its three sets of vortices, big to small (the small ones draw thin threads)
uniform float uFoot;      // dots each dot's samples spread over: a touch soft, as the screen's own glass is

const float TAU = 6.2831853;
const float PI = 3.14159265;
const float LOOP = 7.2;              // s: the film comes back to itself (two of the rain's slots)
const float RIM = 0.975;             // where the film meets the wet rim

vec3 fadeLin(float t) {             // the beads' fade (looks.PALETTE), joined in Oklab
    vec3 a = rgb8(30.0, 255.0, 130.0), b = rgb8(0.0, 224.0, 255.0), c = rgb8(34.0, 51.0, 230.0),
         d = rgb8(138.0, 34.0, 224.0), e = rgb8(255.0, 20.0, 147.0);
    t = clamp(t, 0.0, 1.0);
    if (t < 0.10) return mixOklab(a, b, t / 0.10);
    if (t < 0.45) return mixOklab(b, c, (t - 0.10) / 0.35);
    if (t < 0.75) return mixOklab(c, d, (t - 0.45) / 0.30);
    return mixOklab(d, e, (t - 0.75) / 0.25);
}

// --- the film's own swirls ---------------------------------------------------------------------
vec2 vort(vec2 p, vec4 v) {         // a vortex with a soft core: centre, strength, core size
    vec2 d = p - v.xy;
    return v.z * vec2(-d.y, d.x) * exp(-dot(d, d) / (v.w * v.w)) / (v.w * v.w);
}
const vec4 VA[4] = vec4[4](vec4(-0.50, 0.40, 1.00, 0.40), vec4(0.52, -0.18, -0.60, 0.33),     // (the second and fourth moved by
                           vec4(-0.22, -0.46, -0.80, 0.40), vec4(0.55, -0.55, 0.62, 0.31));    // the counter: they stood a T up)
const vec4 VB[6] = vec4[6](vec4(0.16, 0.66, -0.50, 0.22), vec4(-0.74, -0.12, 0.52, 0.23),
                           vec4(0.77, 0.12, -0.46, 0.20), vec4(0.22, -0.10, -0.50, 0.26),
                           vec4(-0.36, 0.83, 0.33, 0.17), vec4(0.30, -0.80, -0.40, 0.20));
const vec4 VC[6] = vec4[6](vec4(-0.86, -0.42, 0.36, 0.15), vec4(-0.90, 0.22, -0.32, 0.14),
                           vec4(0.87, -0.28, -0.38, 0.15), vec4(0.84, 0.48, 0.32, 0.13),
                           vec4(-0.20, 0.30, -0.30, 0.16), vec4(0.25, -0.30, 0.30, 0.16));
vec2 flowA(vec2 p) { vec2 v = vec2(0.0); for (int i = 0; i < 4; i++) v += vort(p, VA[i]); return v; }
vec2 flowB(vec2 p) { vec2 v = vec2(0.0); for (int i = 0; i < 6; i++) v += vort(p, VB[i]); return v; }
vec2 flowC(vec2 p) { vec2 v = vec2(0.0); for (int i = 0; i < 6; i++) v += vort(p, VC[i]); return v; }
// where the film at p came from, carried s along a set's flow (each step a midpoint step)
vec2 traceA(vec2 p, float s) { float ds = s / 10.0; for (int i = 0; i < 10; i++) { vec2 m = p - flowA(p) * ds * 0.5; p -= flowA(m) * ds; } return p; }
vec2 traceB(vec2 p, float s) { float ds = s / 8.0; for (int i = 0; i < 8; i++) { vec2 m = p - flowB(p) * ds * 0.5; p -= flowB(m) * ds; } return p; }
vec2 traceC(vec2 p, float s) { float ds = s / 6.0; for (int i = 0; i < 6; i++) { vec2 m = p - flowC(p) * ds * 0.5; p -= flowC(m) * ds; } return p; }
// each set winds up and unwinds over LOOP, LOOP / 2 and LOOP / 3: the film at tau + LOOP is the film at tau
vec2 swirled(vec2 p, float tau) {
    float s1 = uSwirl * uSets.x * 0.50 * sin(TAU * tau / LOOP + 0.4);
    float s2 = uSwirl * uSets.y * 0.34 * sin(TAU * 2.0 * tau / LOOP + 2.1);
    float s3 = uSwirl * uSets.z * 0.30 * sin(TAU * 3.0 * tau / LOOP + 4.4);
    return traceC(traceB(traceA(p, s1), s2), s3);
}
float thick(vec2 q) {               // the film's thickness where it came from: thin at the top
    float h = clamp((1.0 - q.y) * 0.5, 0.0, 1.0);
    return 0.05 + 0.95 * h + 0.05 * (fbm(q * 1.6 + 4.0, 2, 0.5) - 0.5);
}
float filmPos(float h) { return 0.06 + 0.94 * clamp(h, 0.0, 1.0); }
// a soap film's bands: the phase of its interference at thickness h, sliding down one band a loop
float phaseOf(float h, float tau) { return uBandN * h - tau / LOOP; }
// its colour there: the beads' fade by thickness, swung by each band; and each band's fringe of light
float bandPos(float h, float ph) { return clamp(filmPos(h) + uBandA * sin(TAU * ph), 0.05, 1.0); }
float fringe(float ph) { return 1.0 + uBandB * cos(TAU * ph); }

// --- a drop's colour coming into the film ---------------------------------------------------
// the s into the drop at which the lights' rivulets pass the angle th (from the top) on the rim:
// they run from SPLASH_T for RUN_T, eased as beads.look.ride runs them
float passTime(float th) { return 0.18 + 0.75 * acos(clamp(1.0 - 2.0 * th / PI, -1.0, 1.0)) / PI; }
float headDepth(float a) { return (1.50 + 0.25 * (uBig - 1.0)) * (1.0 - exp(-max(a, 0.0) / (0.85 + 0.3 * (uBig - 1.0)))); }
float tongueWidth(float a) { return (0.24 + 0.30 * smoothstep(0.0, 1.3, a)) * uBig; }
// the drop of liquid falling through the film from where it struck: a round head with a short
// tail it draws after it, narrowing behind it (never a standing stream up to the rim)
float tongue(vec2 p, float a) {
    float depth = headDepth(a);
    float w = tongueWidth(a);
    float rh = min(0.55 * w, 0.06 + 0.5 * depth);              // the head's height
    vec2 hc = vec2(uSide * 0.06 * smoothstep(0.3, 1.5, a), RIM - depth + rh);
    vec2 d = (p - hc) / vec2(w, rh);
    float head = smoothstep(1.0, 0.35, length(d));
    float x = p.x - hc.x * smoothstep(RIM, hc.y, p.y) - 0.035 * sin(3.0 * p.y + 1.0);
    float reach = 0.10 + 0.60 * exp(-a / 0.30);                 // how far up behind the head its tail still reaches
    float along = clamp((p.y - hc.y) / reach, 0.0, 1.0);
    float wn = w * mix(0.50, 0.10, along);
    float tail = smoothstep(wn, wn * 0.40, abs(x)) * step(hc.y, p.y) * (1.0 - smoothstep(0.45, 1.0, along));
    return max(head, tail);
}
// the streams down both sides of the rim, and the colour gathering at the bottom: each
// part of the rim gets the colour as the lights' rivulets pass and lets it run down again
float rimStreams(vec2 p, float r, float a) {
    float th = acos(clamp(p.y / max(r, 1e-4), -1.0, 1.0));
    float since = a - passTime(th);
    float inward = 0.10 + 0.08 * smoothstep(0.0, 0.8, since) + 0.04 * (uBig - 1.0);   // a few dots wide even at 60 dots
    float band = smoothstep(RIM - inward - 0.05, RIM - 0.035, r) * smoothstep(-0.04, 0.06, since);
    band *= 1.0 - smoothstep(0.35, 1.25, since);             // passed first, the top lets it go first
    float pool = smoothstep(-0.50, -0.86, p.y) * smoothstep(0.9, 1.5, a) * smoothstep(0.80, 0.15, abs(p.x));
    return max(band, 0.8 * pool);
}
vec2 dropPush(vec2 p, float a) {    // the film pushed down by the drop as it falls
    float depth = headDepth(a);
    float front = RIM - depth;
    float w = tongueWidth(a);
    return vec2(0.0, 0.32 * depth * exp(-p.x * p.x / (w * w)) * smoothstep(front - 0.3, front + 0.2, p.y));
}

// --- the wet rim, and the bead it gathers at the bottom: a height over the film ---------------------
vec2 beadCentre(float rr) { return vec2(0.0, -RIM + rr * 0.80 - uBeadSlide); }
float liquid(vec2 p, out float which) {
    float r = length(p);
    float down = smoothstep(-0.45, -0.98, p.y / max(r, 1e-4));
    float w = 0.020 + 0.028 * down;
    float tube = w * w - (r - (RIM - w * 0.6)) * (r - (RIM - w * 0.6));
    float zr = tube > 0.0 ? sqrt(tube) : -sqrt(-tube);
    which = 0.0;
    if (uBeadGrow <= 0.0) return zr;
    float rr = uBeadR * pow(uBeadGrow, 0.6);        // a bead gathers from nothing
    float wob = uQuiver * sin(TAU * uQuivT);
    vec2 d = (p - beadCentre(rr)) / vec2(1.0 + wob, 1.0 - 0.8 * wob);
    float s = rr * rr - dot(d, d);
    float zb = s > 0.0 ? sqrt(s) : -sqrt(-s);
    float k = 0.03;
    float m = max(k - abs(zr - zb), 0.0) / k;
    which = smoothstep(-0.02, 0.02, zb - zr);
    return max(zr, zb) + m * m * k * 0.25;
}
vec3 shadeLiquid(vec2 p, float which) {
    vec2 e = vec2(0.002, 0.0);
    float w0;
    float zx = liquid(p + e.xy, w0) - liquid(p - e.xy, w0);
    float zy = liquid(p + e.yx, w0) - liquid(p - e.yx, w0);
    vec3 n = normalize(vec3(-zx / (2.0 * e.x), -zy / (2.0 * e.x), 1.0));
    vec3 L = normalize(vec3(-0.5, 0.6, 0.65));
    float diff = max(dot(n, L), 0.0);
    float spec = pow(max(dot(reflect(-L, n), vec3(0.0, 0.0, 1.0)), 0.0), 40.0);
    float fres = pow(1.0 - n.z, 2.0);
    // through the liquid the film shows upside down; the liquid's own colour over it
    float yInv = clamp(-0.85 - (p.y + 0.85) * 2.2 - n.y * 0.6, -1.0, 1.0);
    float seenPos = filmPos((1.0 - yInv) * 0.5);
    float ownPos = mix(filmPos((1.0 - p.y) * 0.5), uBeadC, which);
    vec3 body = fadeLin(mix(seenPos, ownPos, 0.72 + 0.2 * which)) * (0.45 + 0.65 * diff);
    body *= 1.0 + which * (0.15 + 0.45 * uBeadGlow);
    body += fadeLin(ownPos) * which * smoothstep(0.3, 1.0, -n.y) * (0.5 + 0.5 * uBeadGlow);   // light gathered low, as a lens does
    return body + vec3(1.0) * spec * 0.75 + mix(fadeLin(ownPos), vec3(1.0), 0.5) * fres * 0.30;
}
// the light a bead has taken, spilling onto the film round it
vec3 beadHalo(vec2 p) {
    if (uBeadGrow <= 0.0 || uBeadGlow <= 0.0) return vec3(0.0);
    float rr = uBeadR * pow(uBeadGrow, 0.6);        // a bead gathers from nothing
    float d = max(length(p - beadCentre(rr)) - rr, 0.0);
    return fadeLin(uBeadC) * uBeadGlow * 0.55 * exp(-d / (0.10 + 0.25 * rr));
}

// --- the shock: a fresh film drawn up behind a glowing ridge of liquid that beads along its edge -----
const float SWEEP = 0.9;            // s the front takes from under the screen to over it
float frontY(float x) { return uShockY + 0.12 * (1.0 - x * x) + 0.025 * sin(6.0 * x + 1.3); }

void main() {
    vec3 sum = vec3(0.0);
    const int SS = 3;
    for (int sy = 0; sy < SS; sy++) for (int sx = 0; sx < SS; sx++) {
        vec2 px = (gl_FragCoord.xy + ((vec2(sx, sy) + 0.5) / float(SS) - 0.5) * uFoot) / uRes;
        vec2 p = px * 2.0 - 1.0;                      // (read back top row first: y up is up)
        float r = length(p);
        float dye = 0.0, lump = 0.0, glint = 0.0;
        vec2 q;
        bool drop = uAge > -0.5 && uKeep > 0.0;
        if (drop && uAge > 0.0) {
            q = swirled(p + dropPush(p, uAge) * uKeep, uTau);
            vec2 m = mix(p, q, 0.22);
            lump = tongue(m, uAge) * uKeep;
            dye = max(lump, rimStreams(p, r, uAge) * uKeep);
            if (lump > 0.01) {                      // fresh liquid is glossy: the light it catches on its shoulder
                vec2 e = vec2(0.01, 0.0);
                vec2 g = vec2(tongue(m + e.xy, uAge) - tongue(m - e.xy, uAge), tongue(m + e.yx, uAge) - tongue(m - e.yx, uAge)) / (2.0 * e.x);
                vec3 n = normalize(vec3(-g * 0.06 * uKeep, 1.0));
                vec3 L = normalize(vec3(-0.5, 0.6, 0.65));
                glint = pow(max(dot(reflect(-L, n), vec3(0.0, 0.0, 1.0)), 0.0), 30.0) * smoothstep(0.05, 0.4, lump);
            }
        } else q = swirled(p, uTau);
        float h = thick(q);
        float shimmer = 1.0 + 0.05 * sin(TAU * (0.8 * p.x - 0.6 * p.y) + TAU * uTau / LOOP);   // light sliding over it
        // the drop's liquid lies thicker in the film: the bands ring round it
        float hl = h + uThick * lump;
        float ph = phaseOf(hl, uTau);
        // the drop's own colour, clean and bright: its bands kept to its own end of the fade
        float sink = smoothstep(0.0, 0.6, dye);
        float own = uDropC < 0.5 ? uDropC - 0.01 + 0.04 * (0.5 + 0.5 * sin(TAU * ph)) : uDropC - 0.12 * (0.5 + 0.5 * sin(TAU * ph));
        float c = mix(bandPos(hl, ph), own, sink);
        // dimming from the top as it thins (never to black), the light running down into the bead; what is
        // dimmed draws its colours in toward the fade's deep middle, royal and violet, as the lights' hush keeps theirs
        float lit = min(smoothstep(-0.04, 0.05, h + 0.05 - uDrain * 1.12), 1.0 - uFade);     // 1 everywhere until it begins
        c = mix(0.55 + (c - 0.55) * 0.5, c, lit);
        vec3 col = fadeLin(c) * mix(fringe(ph), 1.0, 0.5 * sink) * shimmer * (1.0 + (uDropC < 0.5 ? 0.15 : 0.42) * dye);    // fresh liquid, brighter (the teal is bright already)
        col += vec3(1.0) * glint * 0.8;
        col *= mix(uDim, uHush, lit);
        // the falling drop's light reaching the top of the film, and its splash there
        if (uAge > -0.5 && uAge < 0.6) {
            vec2 P0 = vec2(0.0, RIM - 0.02);
            float s = 0.08 + 0.32 * smoothstep(0.0, 0.35, uAge);
            float k = uAge < 0.0 ? 0.35 * smoothstep(-0.30, 0.0, uAge)
                                 : mix(0.35, 1.0, smoothstep(0.0, 0.05, uAge)) * (1.0 - smoothstep(0.05, 0.55, uAge));
            col += mix(fadeLin(uDropC), vec3(1.0), 0.35) * exp(-dot(p - P0, p - P0) / (s * s)) * k * 0.8 * uBig;
        }
        col += beadHalo(p);                             // the bead's light is its own: it does not hush
        // the shock rising: under it a fresh film at full light, at it a glowing ridge of liquid
        float below = 0.0;
        if (uShockY > -1.5) {
            // the fresh film, at the loop's own time
            float hf = thick(swirled(p, uTauFresh));
            float phf = phaseOf(hf, uTauFresh);
            vec3 fresh = fadeLin(bandPos(hf, phf)) * fringe(phf) * (1.0 + 0.05 * sin(TAU * (0.8 * p.x - 0.6 * p.y) + TAU * uTauFresh / LOOP));
            float fy = frontY(p.x);
            below = smoothstep(fy + 0.03, fy - 0.03, p.y);
            float boost = 0.30 * exp(-max(fy - p.y, 0.0) / 0.45) * (1.0 - smoothstep(0.05, 0.90, uShockT));
            col = mix(col, fresh * (1.0 + boost), below);
            float going = 1.0 - smoothstep(SWEEP * 0.7, SWEEP + 0.10, uShockT);
            // the light the shock carries, round its front
            float near = (p.y - fy) / 0.13;
            col += fadeLin(mix(filmPos((1.0 - fy) * 0.5), uShockC, 0.7)) * 0.22 * going * exp(-near * near);
            // its edge: a ridge of liquid surging up, beading along its length as a film's rim does
            float bead = pow(0.5 + 0.5 * cos(TAU * (4.5 * p.x + 0.3)), 2.0);
            float wR = (0.06 + 0.06 * bead) * going;
            float u = (p.y - fy + 0.015) / max(wR, 1e-3);
            if (wR > 0.002 && abs(u) < 1.0) {
                float slope = -0.06 * TAU * 4.5 * sin(TAU * (4.5 * p.x + 0.3)) * (0.5 + 0.5 * cos(TAU * (4.5 * p.x + 0.3))) / max(wR, 1e-3);
                vec3 n = normalize(vec3(-u * slope * 0.25, u, sqrt(max(1.0 - u * u, 0.0))));
                vec3 L = normalize(vec3(-0.5, 0.6, 0.65));
                float spec = pow(max(dot(reflect(-L, n), vec3(0.0, 0.0, 1.0)), 0.0), 22.0);
                float diff = max(dot(n, L), 0.0);
                vec3 edge = fadeLin(mix(filmPos((1.0 - fy) * 0.5), uShockC, 0.65)) * (0.65 + 0.75 * diff) + vec3(1.0) * spec * 0.9;
                col = mix(col, edge, smoothstep(1.0, 0.6, abs(u)));
            }
        }
        // the light the film mirrors: brighter up and to the left, and the soft box itself
        float shown = mix(mix(uDim, uHush, lit), 1.0, below);
        col *= 0.86 + 0.18 * smoothstep(1.5, 0.0, length(p - vec2(-0.5, 0.55)));
        vec2 wq = (p - vec2(-0.40, 0.55)) * mat2(0.86, 0.51, -0.51, 0.86);
        col += vec3(0.85, 0.92, 1.0) * smoothstep(0.10, -0.10, max(abs(wq.x) - 0.22, abs(wq.y) - 0.07)) * uGloss * shown;
        // the wet rim and the bead
        float which;
        float z = liquid(p, which);
        if (z > -0.004) col = mix(col, shadeLiquid(p, which) * mix(mix(uDim, uHush, lit), 1.0, max(which, below)), smoothstep(-0.004, 0.004, z));
        if (r > RIM + 0.012) col = mix(col, vec3(0.016, 0.012, 0.026), smoothstep(RIM + 0.012, RIM + 0.02, r) * (1.0 - smoothstep(-0.004, 0.004, z)));
        sum += col;
    }
    color = vec4(linearToSrgb(sum / float(SS * SS)), 1.0);
}
