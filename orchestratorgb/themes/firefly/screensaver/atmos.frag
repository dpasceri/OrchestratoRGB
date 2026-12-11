// The air, on small pictures (it is all soft): thin high cloud drifting over, and
// the mist and haze lying over the land, measured per slab of depth so that it
// thickens smoothly into the distance. The mist pools in the hollow.
#include "lib/noise.glsl"
#include "world.glsl"
in vec2 uv;
layout(location = 0) out vec4 air0;      // r high cloud; g b a: mist + haze within slabs 5, 6, 7
layout(location = 1) out vec4 air1;      // r g b: within slabs 8, 9, 10; a: from there to the far wood
uniform vec2 uRes;
uniform float uTime;
uniform vec4 uAir;               // x: how much cloud (0 clear .. 1), y: how much mist, zw: the cloud's drift so far
uniform float uZ[NL + 1];
uniform float uHaze;             // thin air haze: optical depth from the camera to the far wood

// mist on this line of sight where it crosses depth z: thickest near the ground, in wisps
float mist(vec2 p, float z, float deep, float seed) {
    float x = p.x * z / FOCAL;
    float up = (p.y - HORIZON) * z / FOCAL + CAM_H - ground(x, z);          // metres above the ground there
    float wisp = fbm(vec2(x * 0.05 + uTime * 0.012 + seed, up * 0.4 - uTime * 0.004 + seed * 3.1), 4, 0.55);
    float lift = fbm(vec2(x * 0.018 - uTime * 0.006 + seed * 7.0, seed), 2, 0.5);
    float top = deep * (0.35 + 1.5 * lift);
    float body = exp(-max(up, 0.0) / top) * smoothstep(top * 3.4, top * 1.2, up);
    return body * (0.10 + 1.9 * smoothstep(0.34, 0.80, wisp));
}
float within(vec2 p, int k, float much, float deep) {
    float span = uZ[k + 1] - uZ[k];
    return uHaze * span / (uZ[NL] - uZ[5]) + uAir.y * much * mist(p, 0.5 * (uZ[k] + uZ[k + 1]), deep, float(k));
}

void main() {
    float aspect = uRes.x / uRes.y;
    vec2 p = (uv - 0.5) * vec2(aspect, 1.0);
    // high cloud: long streaks, a little combed, coming and going
    vec2 q = vec2(p.x * 0.75 + p.y * 0.35, p.y * 2.3 - p.x * 0.25) + uAir.zw;
    float warp = fbm(q * 0.6 + 11.0, 3, 0.5);
    float c = fbm(vec3(q * 1.25 + warp * 1.1, uTime * 0.006), 5, 0.56);
    float lot = fbm(vec2(q.x * 0.22 + 3.0, uTime * 0.004), 2, 0.5);
    float edge = mix(0.74, 0.40, clamp(uAir.x * (0.35 + 1.3 * lot), 0.0, 1.0));
    float cloud = smoothstep(edge, edge + 0.30, c);
    cloud *= cloud * smoothstep(-0.02, 0.10, p.y - HORIZON);
    air0 = vec4(cloud, within(p, 5, 0.12, 0.45), within(p, 6, 0.55, 0.60), within(p, 7, 1.00, 0.80));
    air1 = vec4(within(p, 8, 0.90, 1.00), within(p, 9, 0.50, 1.2), within(p, 10, 0.30, 1.5),
                uAir.y * 0.15 * mist(p, 113.0, 2.0, 11.0));
}
