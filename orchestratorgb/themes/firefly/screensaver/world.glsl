// The meadow as the camera sees it. World units are metres: x across, y up, z away
// from the camera, which stands at (0, CAM_H, 0) looking along +z. The lens is
// shifted, not tilted, so everything upright stays upright: a point's place on the
// picture (in picture heights, centred) is `project()`.
// FOCAL, HORIZON, CAM_H, NL and MARGIN come from __init__.py as #defines.
#ifndef FIREFLY_WORLD
#define FIREFLY_WORLD

// The lie of the land: it eases away from the camera into a shallow hollow about
// 30 m out (where the mist pools), then climbs a bank to the wood. A knoll on the
// left carries the nearer stand of trees.  (The same function is in __init__.py.)
float ground(float x, float z) {
    float fall = -0.03 * clamp(z - 4.0, 0.0, 22.0);
    float hollow = -0.55 * exp(-pow((z - 30.0) / 9.0, 2.0)) * (0.8 + 0.2 * sin(x * 0.06 + 1.3));
    float rise = 10.0 * pow(smoothstep(30.0, 135.0, z), 1.1);
    float roll = 0.22 * sin(x * 0.075 + z * 0.05) * smoothstep(8.0, 30.0, z);
    float knoll = 1.8 * exp(-(pow((x + 36.0) / 20.0, 2.0) + pow((z - 58.0) / 20.0, 2.0)));
    return fall + hollow + rise + roll + knoll;
}

vec2 project(vec3 w) { return vec2(FOCAL * w.x / w.z, HORIZON + FOCAL * (w.y - CAM_H) / w.z); }

// the firefly's own light: chartreuse, written in the monitor's wider greens
const vec3 FLY_P3 = vec3(0.4287, 1.0, 0.0070);          // (175, 255, 20) as linear light
const vec3 HOT_P3 = vec3(0.6795, 1.0, 0.0212);          // (215, 255, 40): the very middle of a flash
const vec3 LEAF_P3 = vec3(0.2623, 0.9387, 0.0080);      // (140, 248, 22): its light come back off leaves
vec3 p3(vec3 c) { return mat3(1.2249, -0.0420, -0.0197, -0.2247, 1.0419, -0.0786, 0.0, 0.0, 1.0979) * c; }
#endif
