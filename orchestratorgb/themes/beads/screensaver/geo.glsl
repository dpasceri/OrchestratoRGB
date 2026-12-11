// What every pass knows about the liquid's shapes, and how a ray finds them.
//
// Every piece of liquid is a ROUND PART: a stretch of a body of revolution about its
// drip's upright axis, whose radius squared is a parabola in height,
//     S(y) = C + B (y - ya) + A (y - ya)^2     for ya <= y <= yb.
// A = -1 is a ball, other negative A a squashed or stretched one, A = 0 a round tip,
// A > 0 a waist, a thread, a flare. A ray meets one by solving one quadratic: exact,
// like a ball. Parts stacked so that S and its slope agree where they meet make a
// smooth drop of any outline (pose.comp builds them).
//
// uPose holds one column per drip:
//   row 0: axis x, axis z, the radius it never leaves, the hanging drop's lowest point
//   row 1: parts, of which hanging, the free bodies' lowest and highest point
//   row 2: its colour's place on the fade, its greatest bead, the bead that fell, the one gathering
//   rows HEAD + 2j, HEAD + 2j + 1: part j:  ya, yb, A, B   and   C, body, the body's middle height, its radius
//     (body = first part + 16 * one past its last part: the parts a ray inside it can leave through;
//      a negative radius marks a string's thread, which takes its colour from its own height)
// uCells lists, for each cell of a grid on the floor, the drips whose radius reaches into it.
#ifndef BEADS_GEO
#define BEADS_GEO
uniform sampler2D uPose;
uniform sampler2D uCells;
uniform vec3 uCam;            // where the eye is

vec4 pose(int site, int row) { return texelFetch(uPose, ivec2(site, row), 0); }

// A ray (o relative to the part's axis, o.y to the world) against one part. Finds the nearest
// meeting later than tmin and sooner than best.
bool hitPart(vec3 o, vec3 d, vec4 s0, float C, float tmin, inout float best) {
    // (the sum is done from the point of the ray nearest the part: far away the numbers would cancel)
    float ts = -(o.x * d.x + o.z * d.z + (o.y - 0.5 * (s0.x + s0.y)) * d.y);
    o += d * ts;
    float oy = o.y - s0.x, L = s0.y - s0.x;
    float qa = d.x * d.x + d.z * d.z - s0.z * d.y * d.y;
    float qb = o.x * d.x + o.z * d.z - s0.z * oy * d.y - 0.5 * s0.w * d.y;
    float qc = o.x * o.x + o.z * o.z - s0.z * oy * oy - s0.w * oy - C;
    float disc = qb * qb - qa * qc;
    if (disc < 0.0) return false;
    float sq = sqrt(disc), q = -(qb + (qb < 0.0 ? -sq : sq));
    float t1 = q / qa, t2 = qc / q;
    bool found = false;
    float y1 = oy + t1 * d.y, y2 = oy + t2 * d.y;
    t1 += ts; t2 += ts;
    if (t1 > tmin && t1 < best && y1 >= 0.0 && y1 <= L) { best = t1; found = true; }
    if (t2 > tmin && t2 < best && y2 >= 0.0 && y2 <= L) { best = t2; found = true; }
    return found;
}

// The eye's own ray against one part: the same, but it also says how much of the pixel the
// part covers at its outline (disc is the quadratic's discriminant: zero on the outline).
float eyePart(vec3 o, vec3 d, vec4 s0, float C, out float disc) {
    float ts = -(o.x * d.x + o.z * d.z + (o.y - 0.5 * (s0.x + s0.y)) * d.y);
    o += d * ts;
    float oy = o.y - s0.x, L = s0.y - s0.x;
    float qa = d.x * d.x + d.z * d.z - s0.z * d.y * d.y;
    float qb = o.x * d.x + o.z * d.z - s0.z * oy * d.y - 0.5 * s0.w * d.y;
    float qc = o.x * o.x + o.z * o.z - s0.z * oy * oy - s0.w * oy - C;
    disc = qb * qb - qa * qc;
    float sq = sqrt(max(disc, 0.0)), q = -(qb + (qb < 0.0 ? -sq : sq));
    float t1 = q / qa, t2 = qc / q, best = 1e9;
    float y1 = oy + t1 * d.y, y2 = oy + t2 * d.y;
    t1 += ts; t2 += ts;
    if (t1 > 0.0 && y1 >= 0.0 && y1 <= L) best = t1;
    if (t2 > 0.0 && t2 < best && y2 >= 0.0 && y2 <= L) best = t2;
    return best;
}

// the outward normal of a part at p (relative to the axis like o above)
vec3 partNormal(vec3 p, vec4 s0) {
    return normalize(vec3(2.0 * p.x, -(2.0 * s0.z * (p.y - s0.x) + s0.w), 2.0 * p.z) + vec3(0.0, 1e-12, 0.0));
}

// the eye looks a little down: PITCH_C, PITCH_S are the cosine and sine of how far
vec3 eyeRay(vec2 p) { return normalize(vec3(p.x, p.y * PITCH_C - FOCAL * PITCH_S, p.y * PITCH_S + FOCAL * PITCH_C)); }
// a point (from the eye) -> where it is on the picture, in picture heights; z > 0 is in front
vec3 toPicture(vec3 q) {
    float depth = q.z * PITCH_C - q.y * PITCH_S;
    return vec3(FOCAL * vec2(q.x, q.y * PITCH_C + q.z * PITCH_S) / max(depth, 0.05), depth);
}

#ifdef BEADS_TRACE
// ---- a ray through the room: which liquid does it meet first? --------------------------------
int gSite, gPart;             // what trace() met

void tryDrip(int site, vec3 o, vec3 d, float tmin, inout float best) {
    vec4 hd = pose(site, 0);
    vec2 oc = o.xz - hd.xy;
    float a = max(dot(d.xz, d.xz), 1e-9), b = dot(oc, d.xz), c = dot(oc, oc) - hd.z * hd.z;
    float disc = b * b - a * c;
    if (disc <= 0.0) return;
    float sq = sqrt(disc), ta = max((-b - sq) / a, tmin), tb = min((-b + sq) / a, best);
    if (ta >= tb) return;
    float y0 = o.y + d.y * ta, y1 = o.y + d.y * tb, ylo = min(y0, y1), yhi = max(y0, y1);
    vec4 h1 = pose(site, 1);
    int j0 = yhi >= hd.w ? 0 : int(h1.y);
    int j1 = (yhi >= h1.z && ylo <= h1.w) ? int(h1.x) : int(h1.y);
    vec3 ol = vec3(oc.x, o.y, oc.y);
    for (int j = j0; j < j1; j++) {
        vec4 s0 = pose(site, HEAD + 2 * j);
        if (yhi < s0.x || ylo > s0.y) continue;
        if (hitPart(ol, d, s0, pose(site, HEAD + 2 * j + 1).x, tmin, best)) { gSite = site; gPart = j; }
    }
}

// Walks the floor's grid cell by cell along the ray and asks only the drips listed there.
// Returns how far the ray got: to liquid (gSite >= 0), else to `far`.
float trace(vec3 o, vec3 d, float tmin, float far) {
    gSite = -1; gPart = -1;
    float best = far;
    vec2 dir = vec2(abs(d.x) < 1e-7 ? 1e-7 : d.x, abs(d.z) < 1e-7 ? 1e-7 : d.z), inv = 1.0 / dir;
    vec2 ta = (vec2(GX0, GZ0) - o.xz) * inv, tb = (vec2(GX0 + float(GX) * CELL, GZ0 + float(GZ) * CELL) - o.xz) * inv;
    vec2 tn = min(ta, tb), tf = max(ta, tb);
    float tin = max(max(tn.x, tn.y), tmin), tout = min(min(tf.x, tf.y), far);
    if (tin >= tout) return best;
    vec2 g = (o.xz + dir * (tin + 1e-4) - vec2(GX0, GZ0)) / CELL;
    ivec2 cell = clamp(ivec2(floor(g)), ivec2(0), ivec2(GX - 1, GZ - 1));
    ivec2 stride = ivec2(dir.x > 0.0 ? 1 : -1, dir.y > 0.0 ? 1 : -1);
    vec2 tstep = abs(CELL * inv);
    vec2 tnext = ((vec2(cell) + step(0.0, dir)) * CELL + vec2(GX0, GZ0) - o.xz) * inv;
    for (int i = 0; i < MAXWALK; i++) {
        vec4 list = texelFetch(uCells, ivec2(2 * cell.x, cell.y), 0);
        for (int k = 0; k < 4; k++) {
            if (list[k] < 0.0) break;
            tryDrip(int(list[k]), o, d, tmin, best);
        }
        if (list.w >= 0.0) {
            list = texelFetch(uCells, ivec2(2 * cell.x + 1, cell.y), 0);
            for (int k = 0; k < 4; k++) {
                if (list[k] < 0.0) break;
                tryDrip(int(list[k]), o, d, tmin, best);
            }
        }
        float tend = min(tnext.x, tnext.y);
        if (best <= tend || tend >= tout) break;
        if (tnext.x < tnext.y) { tnext.x += tstep.x; cell.x += stride.x; }
        else { tnext.y += tstep.y; cell.y += stride.y; }
        if (cell.x < 0 || cell.y < 0 || cell.x >= GX || cell.y >= GZ) break;
    }
    return best;
}
#endif
#endif
