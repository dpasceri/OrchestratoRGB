// The live meadow: the grass between LIVE_Z0 and LIVE_Z1 metres is not a picture.
// Every plant there is kept as a few numbers (grow.comp, once) and drawn as it
// stands this frame, bent by the wind where it grows (live.vert).
// Two small maps lie over that ground, both made every frame: the wind (field.frag)
// and the fireflies' light where it falls (pool.*). A spot of ground has a place in
// them that follows the lens: across as the picture, away by the logarithm of the
// distance, so that they are finest where the grass is nearest.
// LIVE_Z0, LIVE_Z1, ZG0, ZG1, GW and ASPECT come from __init__.py as #defines.
#ifndef FIREFLY_LIVE
#define FIREFLY_LIVE
const float LOGZG = log(ZG1 / ZG0);
vec2 groundUV(float x, float z) { return vec2(0.5 + x * FOCAL / (z * ASPECT * GW), log(z / ZG0) / LOGZG); }
vec2 groundXZ(vec2 g) { float z = ZG0 * exp(g.y * LOGZG); return vec2((g.x - 0.5) * z * ASPECT * GW / FOCAL, z); }

// A plant as grow.comp leaves it.
struct Plant {
    vec4 root;     // xyz where it stands (y: the ground there); w: its length (m)
    vec4 form;     // x: how far it leans at the root (rad), y: how much more it has bent over by the tip,
                   // z: which way (rad, 0 = to the right), w: its width (m)
    vec4 own;      // x: how keenly it catches the moon 0..1, y: how it takes a firefly's light, z: its own
                   // moment in the wind 0..1, w: how limp it is (about 1)
    vec4 kind;     // x: 0 thatch, 1 blade, 2 seed stalk, 3 umbel, 4 clock, 5 bud, 6 plume, 7 reed, 8 broad leaf;
                   // y: its head's half width (m);
                   // z, w: two more numbers of its own
};
#endif
