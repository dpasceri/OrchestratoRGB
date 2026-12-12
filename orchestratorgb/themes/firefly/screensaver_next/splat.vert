// A firefly's light on what is round it, drawn into small pictures with one channel
// for each slab of grass (and one for the far wood), so that only what is at the
// firefly's own depth is lit by it. Used twice a frame:
//   the pool   the light of one firefly on the blades or leaves beside it
//   the front  the same spread metres wide and lying low, and weighed by how thickly
//              the meadow is sown there, so that it reads how much of the swarm is
//              alight at each spot (about 1 = all of it at once). Scattered blinking
//              stays low in it; a wave of flashes going by stands up out of it. It is
//              what the low air and the grass tops glow with as a wave passes.
#include "world.glsl"
#include "flies.glsl"
uniform vec2 uRes;               // the whole picture
uniform float uZ[NL + 1];
uniform vec2 uPool;              // the pool: metres at which the light has fallen to about a third: in the grass, up a tree's face
uniform vec4 uFront;             // the front: x metres across (0 = draw the pool), y how many fliers that holds 50 m off,
                                 // z the most it may span (picture heights), w how tall it is for its width
uniform float uReach;            // how many radii the quad runs out to
out vec2 vLocal;                 // in radii
flat out vec4 vW0;
flat out vec4 vW1;
flat out vec4 vW2;
void main() {
    Fly f = flies[gl_InstanceID];
    bool front = uFront.x > 0.0, tree = f.home.w > 0.1 && f.home.w < 0.5;
    float glow = f.lamp.w * (front ? 1.0 : f.more.w);
    if (glow < 0.003 || (front && f.home.w > 0.1)) { gl_Position = vec4(3.0, 3.0, 3.0, 1.0); return; }
    vec3 w = flyWorld(f);
    vec2 c = project(w);
    vec2 r;
    float deep;
    if (front) {
        float wide = min(uFront.x * FOCAL / w.z, uFront.z);
        float metres = wide * w.z / FOCAL;                             // (less than asked for close by, where it is capped)
        glow *= pow(w.z / 50.0, 0.85) / uFront.y * (uFront.x * uFront.x) / (metres * metres);
        r = vec2(wide, max(wide * uFront.w, 24.0 / uRes.y));
        deep = metres * metres;
    } else {
        r = vec2(max((tree ? uPool.y : uPool.x) * FOCAL / w.z, 6.0 / uRes.y));
        deep = 0.3;
    }
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
    vLocal = corner * uReach;
    float wk[12];
    for (int k = 0; k < NL; k++) {
        float dz = max(max(uZ[k] - w.z, w.z - uZ[k + 1]), 0.0);
        wk[k] = glow / (1.0 + dz * dz / deep);
    }
    for (int k = NL; k < 12; k++) wk[k] = 0.0;
    wk[11] = glow * smoothstep(92.0, 110.0, w.z);                      // the far wood takes the light of the ones under it
    vW0 = vec4(wk[0], wk[1], wk[2], wk[3]);
    vW1 = vec4(wk[4], wk[5], wk[6], wk[7]);
    vW2 = vec4(wk[8], wk[9], wk[10], wk[11]);
    vec2 p = c + corner * r * uReach;
    gl_Position = vec4(p / vec2(uRes.x / uRes.y, 1.0) * 2.0, 0.0, 1.0);
}
