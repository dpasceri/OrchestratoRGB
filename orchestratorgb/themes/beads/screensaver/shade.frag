// The picture: every pixel's light, followed ray by ray.
//
// The eye's ray meets liquid (who.frag has said which part of which drip), or the pool,
// or nothing (black, and almost free). From there:
//   - on a bead: one ray is mirrored off the front; one is bent in and goes from wall
//     to wall inside, and at each wall part of it leaves, bent (the room upside down
//     in the bead), and part is mirrored back in;
//   - on the pool (with its rings): one mirrored ray.
// Each of those rays is walked through the grid (geo.glsl) to the liquid it meets,
// where it is mirrored and bent once more and then looks its light up in the studio's
// picture. A ray that meets a sheet (the pool; or the clear film overhead, which the
// eye itself never sees: the drops come out of the dark) mostly passes through to the
// studio beyond, and its mirrored part goes on through the room (uBounces times).
// The colours are linear Display-P3 until the last line.
#define BEADS_TRACE
#include "lib/color.glsl"
#include "geo.glsl"
#include "studio.glsl"
#include "pool.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;
uniform vec4 uDrift;         // the sheets' slow breathing: four phases, each wrapped at a full turn
uniform sampler2D uWho;      // which drip and part the eye sees (who.frag)
uniform sampler2D uEnv;      // the studio (studio.frag)
uniform sampler2D uPool;     // the pool's slope
uniform sampler2D uGlow;     // ... and the light in it
uniform sampler2D uPal;      // the fade
uniform vec4 uLampA;         // two bare lamps: the way to each, its light
uniform vec4 uLampB;
uniform int uBounces;        // how many times a ray may be mirrored on a sheet and go on
uniform int uDeep;           // how many times a ray that has come through one ball is walked on to the next
uniform int uWalk;           // 0: no ray is walked through the room, each looks its light up in the studio at once (to measure)
uniform int uPoolOn;         // 0: the pool is not drawn (to measure)
uniform float uMirrorFrom;   // a bead's front sends its mirrored ray through the room from this much mirror up (below: the studio only)

const float F0 = 0.035;
float schlick(float c) { float m = clamp(1.0 - c, 0.0, 1.0), m2 = m * m; return F0 + (1.0 - F0) * m2 * m2 * m; }
vec3 fade(float c) { return textureLod(uPal, vec2(clamp(c, 0.0, 1.0) * (255.0 / 256.0) + 0.5 / 256.0, 0.5), 0.0).rgb; }
vec3 purest(vec3 P) { return P / max(max(P.r, P.g), max(P.b, 1e-4)); }

// A ray that has been mirrored or bent by something round no longer looks one way: over one pixel it
// fans out, by `spread` (radians a pixel). What it meets is then drawn only if it is big enough in that
// fan to be more than a spark (liquid()), and the lamps are taken as wide as the fan.
float lampWide(float wide, float spread) { return clamp(max(wide, 30.0 * spread), 1.0, 10.0); }
// The studio's light from the way d. wide: how many times wider (and so much dimmer, the same light in
// all) the two bare lamps are taken to be. A lamp mirrored on a small bead, or on the pool's ripples,
// would be a spark smaller than a pixel that is there in one frame and gone in the next; taken wider it
// is a soft dot a few pixels across that moves instead of blinking.
vec3 studio(vec3 d, float wide, float spread) {
    // (and the studio's picture is read as coarsely as the ray's fan is wide: a ray that sweeps half the
    // room in one pixel shows its soft boxes as a wash, not as stripes)
    vec3 c = textureLod(uEnv, toOcta(d), clamp(log2(max(spread, 1e-5) * ENV_PER_RADIAN), 0.0, 6.0)).rgb;
    wide = lampWide(wide, spread);
    float k = wide * wide, full = 1.0 - k * (1.0 - LAMP_FULL), edge = 1.0 - k * (1.0 - LAMP_EDGE);
    c += (uLampA.w * smoothstep(edge, full, dot(d, uLampA.xyz)) + uLampB.w * smoothstep(edge, full, dot(d, uLampB.xyz))) / k;
    return c;
}
// how wide the lamps are taken for a mirror as round as r, seen where a pixel is px across
float widen(float r, float px) { return clamp(GLINT_PX * px / max(r, 1e-6), 1.0, 10.0); }
// liquid thinner than about two and a half pixels is not drawn thin and dotted: it fades out by its width
float thick(float radius, float px) { return smoothstep(0.45, 1.25, radius / px); }
// A round mirror's rim is all mirror, but on most beads that rim is a line thinner than a pixel: a row
// of sparks. So a surface is never taken as flatter to the ray than keeps its bright rim about two and
// a half pixels wide (c: the cosine it meets the ray at; r: its roundness; px: a pixel's size there).
float rim(float c, float r, float px) { return max(c, sqrt(min(5.0 * px / r, 1.0))); }


// where on the fade the liquid at height y of a body is: the room runs teal at the ceiling to pink at
// the pool, and each body spreads a stretch of it over its own height
float hue(float own, float mid, float y, float r) {
    if (r < 0.0) return own + mix(C_TOP, C_BOT, clamp((Y_CEIL - y) / (Y_CEIL - Y_POOL), 0.0, 1.0));     // a thread: the room's own fade
    return own + mix(C_TOP, C_BOT, clamp((Y_CEIL - mid) / (Y_CEIL - Y_POOL), 0.0, 1.0)) - C_STRETCH * clamp((y - mid) / r, -1.5, 2.4);
}
// light that has crossed a depth L of liquid coloured P, in a body of radius r
vec3 through(vec3 P, float L, float r) {
    return mix(vec3(1.0), purest(P), TINT * (1.0 - exp(-L / (TINT_DEPTH * r)))) * exp(-L / (REACH * r));
}
// the liquid's own light: luminous where it is thin, deep where it is thick
vec3 own(vec3 P, float L, float r) { return P * (DEEP + OWN * exp(-L / (THIN * r))); }
// ... and dimmer up where a hanging drop runs into the ceiling: its root is deep, not a lamp
float root(float y, float mid, float r) {
    if (r < 0.0) return THREAD_OWN;
    return 1.0 - ROOT_DIM * max(smoothstep(0.8, 2.2, (y - mid) / r), smoothstep(ROOT_DEEP, 0.3 * ROOT_DEEP, Y_CEIL - y));
}

// Right under the ceiling it is dark: a drop comes out of the dark, and no one sees where it is joined
// on. And a thin shadow where liquid stands in the pool.
float dark(float y) {
    float a = smoothstep(0.02, ROOT_FADE, Y_CEIL - y);
    return a * a * a * smoothstep(0.0, 0.012, y - Y_POOL);
}

// ---- the rays still to follow ----------------------------------------------------------------
vec3 gSum;
float gDeep;                  // how deep into the room the eye's ray went
float gGain;
vec3 rayO[NRAY], rayD[NRAY], rayW[NRAY];
float rayT[NRAY], rayK[NRAY], rayS[NRAY];  // how far the light has come from the eye when the ray sets out; how wide it takes the lamps at least; its fan
int rayN[NRAY], nRay;
void follow(vec3 o, vec3 d, vec3 w, int bounced, float reach, float wide, float spread) {
    if (nRay < NRAY) {
        rayO[nRay] = o; rayD[nRay] = d; rayW[nRay] = w; rayN[nRay] = bounced; rayT[nRay] = reach; rayK[nRay] = wide; rayS[nRay] = spread;
        nRay++;
    } else gSum += w * studio(d, wide, spread);
}

// ---- a sheet --------------------------------------------------------------------------------------
// A ray worth w meets the pool, or the film overhead, at q. Both are clear sheets: most light goes
// straight through (to the studio beyond), the rest is mirrored, more the flatter the ray comes.
void sheet(vec3 q, vec3 d, vec3 w, bool pool, int bounced, bool eye, float reach, float wide, float spread) {
    vec3 n, glow = vec3(0.0);
    if (pool) {
        vec2 m = toMap(q.xz - uCam.xz);
        n = vec3(0.0, 1.0, 0.0);
        if (m.x > 0.0 && m.x < 1.0 && m.y > 0.0 && m.y < 1.0) {
            // (under the rings the whole pool breathes a little, so no mirror image in it is ever quite still)
            vec2 a = q.xz * 3.1;
            vec2 swell = POOL_SWELL * vec2(sin(a.x + uDrift.x + 1.3 * sin(a.y * 0.8 + uDrift.y)), cos(a.y * 1.4 + uDrift.z + 1.1 * sin(a.x * 0.6 + uDrift.w)));
            vec2 slope = textureLod(uPool, m, 0.0).xy;
            n = normalize(vec3(-slope - swell, 1.0).xzy);
            glow = textureLod(uGlow, m, 0.0).rgb;
            if (eye) {
                // how much the pool's tilt changes from this pixel to the next: on a steep ripple the mirror
                // image is squeezed to slivers thinner than a pixel, which cannot be drawn, only flickered
                vec2 texel = 1.0 / vec2(float(MAP_W), float(MAP_H));
                vec2 perPixel = vec2(float(MAP_W) / (2.0 * MAP_U), float(MAP_H) / ((uCam.y - Y_POOL) * (MAP_V1 - MAP_V0))) / (FOCAL * uRes.y);
                vec2 across = textureLod(uPool, m + vec2(texel.x, 0.0), 0.0).xy - slope, along = textureLod(uPool, m + vec2(0.0, texel.y), 0.0).xy - slope;
                spread += 2.0 * length(vec2(length(across) * perPixel.x, length(along) * perPixel.y));
            } else spread += 0.02;
        }
    } else {
        // the film under the ceiling is never quite still
        vec2 a = q.xz * 5.0;
        n = normalize(vec3(CEIL_WAVE * sin(a.x + uDrift.z + 1.7 * sin(a.y * 0.6 + uDrift.w)), -1.0,
                           CEIL_WAVE * cos(a.y * 1.3 + uDrift.x + 1.3 * sin(a.x * 0.7 + uDrift.y))));
    }
    float c = abs(dot(n, d));
    float f = SHEET_F0 + (1.0 - SHEET_F0) * pow(1.0 - c, SHEET_POW);
    if (!pool) f *= CEIL_MIRROR;
    vec3 r = reflect(d, n);
    r.y = pool ? max(r.y, 0.01) : min(r.y, -0.01);
    r = normalize(r);
    gSum += w * (1.0 - f) * glow;
    if (!eye) gSum += w * (1.0 - f) * studio(d, wide, spread);
    w *= f;
    wide = max(wide, POOL_WIDE);                               // (a sheet's ripples would shatter a lamp into sparks)
    if (eye) follow(q, r, w, 0, reach, wide, spread);
    else if (bounced < uBounces && max(w.r, max(w.g, w.b)) > FOLLOW_FROM) follow(q, r, w, bounced + 1, reach, wide, spread);
    else gSum += w * studio(r, wide, spread);
}

// ---- liquid met by a ray that has already been mirrored or bent ---------------------------------
// It is mirrored (the studio is looked up) and bent through once more. Through a plain ball the way
// out is exact, and the bent ray is walked on through the room (uDeep times): beads in beads in beads.
// Through any other shape it is taken as a ball of the surface's own roundness there, and looks the
// studio up.
void liquid(int site, int part, vec3 p, vec3 d, float px, float reach, float wide, vec3 w, int bounced, float spread) {
    vec4 hd = pose(site, 0), s0 = pose(site, HEAD + 2 * part), s1 = pose(site, HEAD + 2 * part + 1);
    vec3 pl = vec3(p.x - hd.x, p.y, p.z - hd.y), n = partNormal(pl, s0);
    float c = dot(n, -d);
    if (c < 0.0) { n = -n; c = -c; }
    float r = min(length(pl.xz) / max(length(n.xz), 0.05), 2.0 * abs(s1.w));
    float f = schlick(rim(c, r, px));
    // px: how wide the ray's fan is here. Something smaller than that is a spark: it fades, and the ray goes on as if past it
    float seen = thick(r, px);
    wide = max(wide, widen(r, px));
    float fan = px / (r * max(c, 0.15));
    gSum += w * (1.0 - seen) * studio(d, wide, spread);
    w *= seen * dark(p.y);
    gSum += w * f * studio(reflect(d, n), wide, spread + 2.0 * fan);
    vec3 t1 = refract(d, n, 1.0 / IOR), n2;
    int body = int(s1.y);
    float L = 1e9;
    bool exact = (body >> 4) - (body & 15) == 1 && bounced < uDeep && hitPart(pl, t1, s0, s1.x, 2e-5, L);
    if (exact) n2 = partNormal(pl + t1 * L, s0);
    else { L = 2.0 * r * max(dot(t1, -n), 0.0); n2 = normalize(n + t1 * (L / max(r, 1e-6))); }
    vec3 t2 = refract(t1, -n2, IOR);
    vec3 P = fade(hue(pose(site, 2).x, s1.z, p.y + 0.5 * L * t1.y, s1.w));
    w *= 1.0 - f;
    gSum += w * own(P, L, r) * (FAR_OWN * root(p.y, s1.z, s1.w));
    if (dot(t2, t2) < 0.5) return;
    w *= (1.0 - f) * through(P, L, r);
    if (exact && max(w.r, max(w.g, w.b)) > FOLLOW_FROM) follow(p + t1 * L, t2, w, bounced + 1, reach + L, wide, spread + 1.5 * fan);
    else gSum += w * studio(t2, wide, spread + 1.5 * fan);
}

// ---- liquid the eye sees itself ---------------------------------------------------------------------
void bead(int site, int part, float cover, vec3 o, vec3 d) {
    vec4 hd = pose(site, 0), s0 = pose(site, HEAD + 2 * part), s1 = pose(site, HEAD + 2 * part + 1);
    vec3 ol = vec3(o.x - hd.x, o.y, o.z - hd.y);
    float disc, t = eyePart(ol, d, s0, s1.x, disc);
    if (t > 1e8) return;
    vec3 pl = ol + d * t, p = o + d * t, n = partNormal(pl, s0);
    gDeep = t * d.z;
    float px = t / (FOCAL * uRes.y);                              // a pixel's size out there
    gGain = dark(p.y) * thick(length(pl.xz), px);
    float c = dot(n, -d);
    if (c < 0.0) { n = normalize(n + d * c); c = 0.0; }           // on the outline: never facing away
    float rr = max(min(length(pl.xz) / max(length(n.xz), 0.05), 2.0 * abs(s1.w)), 1e-5), wide = widen(rr, px);
    float f = schlick(rim(c, rr, px));
    float fan = px / (rr * max(c, 0.15)), pixel = 1.0 / (FOCAL * uRes.y);       // the round front fans a pixel's rays out: most at its rim
    // a pixel the outline only partly covers shows, for the rest, what is straight behind
    if (cover < 0.999) follow(p, d, vec3(1.0 - cover), 0, t, 1.0, pixel);
    float mirror = f * cover;
    vec3 r = reflect(d, n);
    if (mirror > uMirrorFrom) follow(p, r, vec3(mirror), 0, t, wide, pixel + 2.0 * fan);
    else gSum += mirror * studio(r, wide, pixel + 2.0 * fan);

    // In through the front, and on inside the body from wall to wall. At each wall some light leaves
    // (bent, into the room: followed) and some is mirrored back in. Liquid that stands in the pool is
    // open to it there: the pool's far face is flat, and a ray that comes to it too flat (most do) is
    // mirrored whole. A hanging drop is open to the dark above: what goes up there is gone.
    int body = int(s1.y), j0 = body & 15, j1 = body >> 4;
    float own_ = pose(site, 2).x, gone = 0.0;
    vec3 w = vec3(cover * (1.0 - f)), at = pl, dir = refract(d, n, 1.0 / IOR), P = vec3(0.0);
    for (int leg = 0; leg < LEGS; leg++) {
        float L = 1e9;
        int out_ = -1;
        vec4 sb;
        for (int j = j0; j < j1; j++) {
            vec4 a = pose(site, HEAD + 2 * j);
            if (hitPart(at, dir, a, pose(site, HEAD + 2 * j + 1).x, 2e-5, L)) { out_ = j; sb = a; }
        }
        vec3 wall;
        if (out_ < 0) {                                        // no wall ahead: up into the dark, or down to the pool's flat far face
            if (dir.y > -1e-4) break;
            L = (Y_POOL - at.y) / dir.y;
            if (L <= 0.0 || L > 4.0 * abs(s1.w) + 0.5) break;
            wall = vec3(0.0, -1.0, 0.0);
        } else wall = partNormal(at + dir * L, sb);
        if (leg == 0) {
            // the liquid's own light, and its colour: it hangs in the depth, so it is looked up a little
            // way and a long way down the bent line of sight
            vec3 Pa = fade(hue(own_, s1.z, at.y + 0.25 * L * dir.y, s1.w)), Pb = fade(hue(own_, s1.z, at.y + 0.75 * L * dir.y, s1.w));
            P = mix(Pa, Pb, 0.45);
            vec3 inside = own(P, L, rr) * root(p.y, s1.z, s1.w);
            // the light the key throws through it gathers low on its far side
            inside += mix(Pb, vec3(1.0), 0.3) * GATHER * pow(max(dot(n, GATHER_AT), 0.0), GATHER_TIGHT) * smoothstep(0.0, 0.35, c)
                      * (1.0 - exp(-L / (0.4 * rr)));
            gSum += w * inside;
        }
        gone += L;
        at += dir * L;
        vec3 leave = refract(dir, -wall, IOR);
        float back = dot(leave, leave) < 0.5 ? 1.0 : schlick(dot(leave, wall));
        vec3 dyed = w * through(P, gone, rr);
        if (back < 1.0) {
            vec3 lw = dyed * (1.0 - back);
            if (out_ >= 0 && (leg == 0 || max(lw.r, max(lw.g, lw.b)) > 0.25)) follow(vec3(at.x + hd.x, at.y, at.z + hd.y), leave, lw, 0, t + gone, wide, pixel + 1.5 * fan);
            else gSum += lw * studio(leave, wide, pixel + 1.5 * fan);
        }
        if (back < 0.03) break;
        w *= back;
        dir = reflect(dir, wall);
    }
}

void main() {
    vec2 p = (uv - 0.5) * vec2(uRes.x / uRes.y, 1.0);
    vec3 d = eyeRay(p), o = uCam;
    vec4 who = texelFetch(uWho, ivec2(gl_FragCoord.xy), 0);
    gSum = vec3(0.0); nRay = 0; gDeep = 0.0; gGain = 1.0;
    if (who.g > 0.0) {
        bead(int(who.r * 255.0 + 0.5), int(who.g * 255.0 + 0.5) - 1, who.b, o, d);
    } else if (d.y < -1e-4 && uPoolOn != 0) {
        // the pool. (Over the ceiling the eye sees nothing: the drops come out of the dark.)
        float t = (Y_POOL - o.y) / d.y, far = t * d.z;
        gDeep = far;
        if (far < SHEET_FAR) sheet(o + d * t, d, vec3(smoothstep(SHEET_FAR, SHEET_FAR - 1.2, far)), true, 0, true, t, 1.0, 1.0 / (FOCAL * uRes.y));
    }
    for (int i = 0; i < nRay; i++) {
        vec3 o2 = rayO[i], d2 = rayD[i];
        if (uWalk == 0) { gSum += rayW[i] * studio(d2, rayK[i], rayS[i]); continue; }
        float ahead = abs(d2.y) > 1e-5 ? ((d2.y < 0.0 ? Y_POOL : Y_CEIL) - o2.y) / d2.y : 1e9;
        float t = trace(o2, d2, 1e-4, ahead);
        if (gSite >= 0) liquid(gSite, gPart, o2 + d2 * t, d2, rayT[i] / (FOCAL * uRes.y) + t * rayS[i], rayT[i] + t, rayK[i], rayW[i], rayN[i], rayS[i]);
        else if (ahead < 1e8) sheet(o2 + d2 * ahead, d2, rayW[i], d2.y < 0.0, rayN[i], false, rayT[i] + ahead, rayK[i], rayS[i]);
        else gSum += rayW[i] * studio(d2, rayK[i], rayS[i]);
    }
    // the lamps are near: the far end of the room is dimmer, and the dark takes it
    vec3 c = gSum * (gGain * mix(1.0, FAR_DIM, smoothstep(2.0, 6.5, gDeep)));
    // The screen shows up to about 3. A glint may go past that (the glow round it is how it reads as
    // bright), but not without end: one pixel worth a hundred is a flash when it comes and goes.
    c *= min(1.0, PEAK / max(max(c.r, c.g), max(c.b, 1e-6)));
    color = vec4(fromP3(c), 1.0);
}
