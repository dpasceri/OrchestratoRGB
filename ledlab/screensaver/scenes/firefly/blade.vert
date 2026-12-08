// One plant of the meadow, drawn ONCE into its slab's picture when the scene is
// built: a grass blade, a short blade of the thatch, or a stalk with a seed head.
// Everything about it comes from its number, so the meadow is the same every night.
// Instances run from the far edge of the slab to the near one, so later ones cover
// earlier ones the way nearer grass covers farther grass.
#include "lib/noise.glsl"
#include "world.glsl"
uniform vec2 uRes;            // the whole picture, in pixels
uniform vec2 uBakeBand;       // the uv.y this slab's picture runs from and to
uniform vec2 uZ;              // the slab: nearest and farthest metres
uniform int uCount;
uniform int uSeed;
uniform vec3 uMix;            // share that is thatch, share that is seed stalks, share that is tall framing stalks
uniform float uClump;         // far slabs draw clumps, not blades: how many times wider
uniform float uCorner;        // 1: the slab at the lens. Its few tall stems and blades stand in the picture's bottom
                              // corners and lean in over it, soft with nearness: something for the eye to look past
out float vD;                 // pixels across from the midrib (signed)
out float vHw;                // the blade's true half width here, in pixels
out float vS;                 // 0 at the root .. 1 at the tip
out float vTh;                // how far it has bent over here (radians from upright)
out float vFace;              // 0 seen edge on .. 1 seen flat
out float vMoonSide;          // the sign of vD on the side the moon is
out vec4 vRnd;
flat out int vKind;           // 0 thatch, 1 blade, 2 seed stalk
flat out uint vId;

const int SEG = 14;           // 2 * (SEG + 1) vertices
const int STEPS = 28;
const vec2 MOON_DIR = vec2(0.55, 0.835);

void main() {
    uint id = uint(gl_InstanceID), tuft = id / 3u, seed = uint(uSeed);
    vec3 ht = hash3u(tuft * 2u + seed * 7919u + 1u);
    vec3 hb = hash3u(id * 3u + seed * 104729u + 5u);
    vec3 hc = hash3u(id * 5u + seed * 15485863u + 11u);
    vec3 hd = hash3u(id * 7u + seed * 32452843u + 17u);
    float tufts = float((uCount + 2) / 3);
    float t = (float(tuft) + ht.x) / tufts;                           // 0 far .. 1 near
    float z = sqrt(mix(uZ.y * uZ.y, uZ.x * uZ.x, t));
    float aspect = uRes.x / uRes.y;
    float halfw = 0.5 * aspect * (1.0 + 2.0 * MARGIN) * z / FOCAL;
    float az = 6.2832 * hb.x;                                         // which way it leans out of its tuft
    vec3 root = vec3((ht.y * 2.0 - 1.0) * halfw + cos(az) * 0.05 * hb.y, 0.0, z);
    float comb = 1.0;                                                 // which way the prevailing wind has combed it
    if (uCorner > 0.5) {
        float corner = hb.z < 0.5 ? -1.0 : 1.0;
        float inward = pow(ht.y, 1.6) * 0.33 + (hd.z - 0.5) * 0.07;   // thick at the picture's edge, thinning toward the middle
        root.x = corner * (1.09 - inward) * 0.5 * aspect * z / FOCAL;
        az = (corner > 0.0 ? 3.14159 : 0.0) + (hb.x - 0.5) * 1.6;      // it leans in over the picture
        comb = -corner;
    }
    root.y = ground(root.x, root.z);

    // taller and shorter patches, so the meadow's top is not a ruled line
    float lush = (0.62 + 0.76 * vnoise(root.xz * 0.42 + 31.0)) * (0.8 + 0.4 * vnoise(root.xz * 0.09 + 7.0));
    int kind = hc.x < uMix.y ? 2 : hc.x < uMix.y + uMix.x ? 0 : 1;
    bool framing = kind == 2 && hc.y < uMix.z;
    float H, w0, th0, th1;
    if (kind == 0) { H = mix(0.13, 0.36, hc.y) * lush; w0 = mix(0.0035, 0.007, hc.z); th0 = mix(0.08, 0.75, hd.x); th1 = mix(0.2, 1.3, hd.y); }
    else if (kind == 1) { H = mix(0.30, 0.74, hc.y * hc.y * 0.4 + hc.y * 0.6) * lush; w0 = mix(0.0035, 0.0075, hc.z);
                          th0 = mix(0.02, 0.42, hd.x * hd.x); th1 = mix(0.25, 2.3, hd.y * hd.y); }
    else { H = (framing ? mix(1.3, 2.0, hc.z) : mix(0.62, 1.12, hc.z) * (0.75 + 0.25 * lush)); w0 = 0.0026;
           th0 = mix(0.01, 0.16, hd.x); th1 = mix(0.08, 0.75, hd.y * hd.y); }
    if (uCorner > 0.5) {
        kind = hc.x < 0.55 ? 2 : 1;
        framing = kind == 2;
        if (kind == 2) { H = mix(1.22, 1.62, hc.z); th0 = mix(0.03, 0.16, hd.x); th1 = mix(0.12, 0.55, hd.y); }
        else { H = mix(1.0, 1.4, hc.y); w0 = mix(0.006, 0.011, hc.z); th0 = mix(0.04, 0.22, hd.x); th1 = mix(0.3, 1.1, hd.y); }
    }
    w0 *= uClump;

    int j = gl_VertexID >> 1;
    float side = float(gl_VertexID & 1) * 2.0 - 1.0;
    float s = float(j) / float(SEG);
    if (kind == 2) s = j <= 7 ? 0.80 * float(j) / 7.0 : 0.80 + 0.20 * float(j - 7) / float(SEG - 7);
    // the midrib: it starts off leaning th0 and bends over by th1 more toward the tip
    float r = 0.0, y = 0.0, ds = 1.0 / float(STEPS);
    for (int q = 0; q < STEPS; q++) {
        float a = float(q) * ds, b = min(a + ds, s);
        if (b <= a) break;
        float th = th0 + th1 * pow(0.5 * (a + b), 1.5);
        r += sin(th) * (b - a); y += cos(th) * (b - a);
    }
    float th = th0 + th1 * pow(s, 1.5);
    float ca = cos(az), sa = sin(az);
    vec3 world = root + vec3(ca * r * H + comb * 0.10 * H * s * s, y * H, sa * r * H);
    vec2 p = project(world);
    vec2 tangent = normalize(vec2(ca * sin(th) + comb * 0.2 * s, cos(th)) + vec2(0.0, 1e-4));
    vec2 normal = vec2(tangent.y, -tangent.x);

    // how wide: narrow at the sheath, widest a third up, a long taper to the point
    float profile = kind == 2 ? 1.0 : (0.55 + 0.45 * smoothstep(0.0, 0.3, s)) * pow(max(1.0 - s, 0.0), 0.65);
    float face = mix(0.22, 1.0, abs(sa));                             // a blade leaning sideways is seen edge on
    if (kind == 2) {                                                  // the seed head: a spindle at the top of its stalk
        float u = clamp((s - 0.80) / 0.20, 0.0, 1.0);
        profile = 1.0 + (framing ? 5.5 : 4.2) * pow(sin(3.14159 * pow(u, 0.8)), 0.7) * step(0.80, s);
        if (j == SEG) profile = 0.0;
        face = 1.0;
    }
    float hw = 0.5 * w0 * profile * face * FOCAL / world.z * uRes.y;       // pixels
    float geom = max(hw, 0.5) + 1.0;
    p += normal * side * geom / uRes.y;

    vD = side * geom; vHw = hw; vS = s; vTh = th; vFace = kind == 2 ? 0.3 : abs(sa);
    vMoonSide = dot(normal, MOON_DIR) >= 0.0 ? 1.0 : -1.0;
    vRnd = vec4(hd.z, hb.z, hc.z, ht.z);
    vKind = kind; vId = id;
    float u = (p.x / aspect + 0.5 + MARGIN) / (1.0 + 2.0 * MARGIN);
    float v = (p.y + 0.5 - uBakeBand.x) / (uBakeBand.y - uBakeBand.x);
    gl_Position = vec4(u * 2.0 - 1.0, v * 2.0 - 1.0, 0.0, 1.0);
}
